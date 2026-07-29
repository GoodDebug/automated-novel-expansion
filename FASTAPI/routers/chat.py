"""
SSE 流式对话路由

GET /api/chat/stream?message=用户问题&session_id=default
→ text/event-stream
   data: {"type": "thinking", "content": "..."}
   data: {"type": "tool", "content": "🔧 正在检索..."}
   data: {"type": "separator"}
   data: {"type": "answer", "content": "..."}
   data: {"type": "done"}

全部 RAG 操作经过 MCP 子进程，不走直接调用。
"""

import asyncio
import json
import logging

from typing import AsyncGenerator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage,AIMessage

from app_state import state
from LLM.memory_adapters import create_memory_adapter

router = APIRouter(tags=["chat"])
logger = logging.getLogger(__name__)


def _event(data: dict) -> str:
    """格式化 SSE 事件"""
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _sse_stream_and_collect(
    llm, msgs, kwargs,
) -> AsyncGenerator[str, str]:
    """
    SSE 版流式输出 + 累计 chunk 检测 tool_calls。
    对应 MainServer.py 的 _stream_print_and_collect，但 print() 替换为 yield SSE event。
    最后 yield 一个 _acc 事件携带累计结果给调用方。
    """
    chunk_iter = await asyncio.to_thread(llm.stream, messages=msgs, **kwargs)
    acc = None
    phase = "thinking"

    for chunk in chunk_iter:
        acc = chunk if acc is None else acc + chunk

        reasoning = chunk.additional_kwargs.get("reasoning_content", "")
        if reasoning:
            if phase == "thinking":
                yield _event({"type": "thinking", "content": reasoning})
        elif chunk.content:
            if phase == "thinking":
                phase = "answer"
                yield _event({"type": "separator"})
            yield _event({"type": "answer", "content": chunk.content})

    # 暂存累计结果供调用方解析
    yield "__ACC__" + json.dumps({"acc": None if acc is None else {
        "content": acc.content if hasattr(acc, 'content') else "",
        "tool_calls": [
            {"name": t["name"], "args": t["args"], "id": t["id"]}
            for t in (acc.tool_calls if acc and acc.tool_calls else [])
        ],
    }})


async def _stream_chat(message: str, session_id: str = "default") -> AsyncGenerator[str, None]:
    """SSE 事件生成器。通过 FileMemoryAdapter 持久化对话历史到 temp/sessions/。"""
    chat_log = logger.info

    chat_log("💬 对话开始 | session=%s | message=%.80s", session_id, message)

    mem_adapter = create_memory_adapter("file", root_dir="temp/sessions")
    history = mem_adapter.get_session_history(session_id)
    messages = list(history.messages)
    chat_log("📚 加载历史 %d 条消息 | session=%s", len(messages), session_id)

    if not messages:
        tool_count = len(state.openai_tools) if state.openai_tools else 0
        chat_log("🆕 首轮对话，注入 SystemMessage（%d 个工具可用）", tool_count)
        messages.append(SystemMessage(content=(
            "你是一个小说知识库助手。你有以下工具可用：\n"
            f"{state.str_tools}\n"
            "注意事项：\n"
            "- 检索结果中每条内容标注了所属小说名称\n"
            "- 回答时只使用与问题相关的小说内容，忽略其他小说的检索结果\n"
            "- 如果检索结果与问题无关，直接告知未找到相关信息，禁止编造\n"
        )))

    history.add_user_message(message)
    messages.append(HumanMessage(content=message))
    chat_log("➕ 用户消息已追加，当前消息栈 %d 条", len(messages))

    acc_data = None
    chat_log("🤖 LLM 首轮推理开始 | tools=%s", bool(state.openai_tools))
    async for event in _sse_stream_and_collect(
        state.llm_client, messages,
        {"tools": state.openai_tools, "thinking_enabled": True,
         "reasoning_effort": "high", "temperature": 0.7},
    ):
        if event.startswith("__ACC__"):
            acc_data = json.loads(event[7:])["acc"]
        else:
            yield event
    chat_log("⏹️  LLM 首轮推理结束")

    has_tools = bool(acc_data and acc_data.get("tool_calls"))
    chat_log("🔧 工具调用检测: has_tools=%s, tool_calls_count=%s",
             has_tools, len(acc_data["tool_calls"]) if has_tools else 0)

    if has_tools and acc_data:
        yield _event({"type": "tool", "content": "\U0001f527 正在检索知识库..."})
        ai_msg = AIMessage(content=acc_data["content"], tool_calls=acc_data["tool_calls"])
        messages.append(ai_msg)

        for tc in acc_data["tool_calls"]:
            target_tool = state.tool_map.get(tc["name"])
            chat_log("🔧 执行工具: %s | args=%.120s", tc["name"], str(tc["args"])[:120])
            if target_tool:
                result = await target_tool.ainvoke(tc["args"])
                chat_log("✅ 工具执行完成: %s | result_len=%d", tc["name"], len(str(result)))
            else:
                result = f"错误：不存在工具 {tc['name']}"
                logger.warning("⚠️ 工具未注册: %s", tc["name"])
            messages.append(ToolMessage(content=str(result), tool_call_id=tc["id"]))

        chat_log("🤖 LLM 第二轮推理开始（携带工具结果）")
        async for event in _sse_stream_and_collect(
            state.llm_client, messages,
            {"thinking_enabled": True, "reasoning_effort": "high"},
        ):
            if event.startswith("__ACC__"):
                acc_data = json.loads(event[7:])["acc"]
            else:
                yield event
        chat_log("⏹️  LLM 第二轮推理结束")

    if acc_data and acc_data.get("content"):
        history.add_message(AIMessage(content=acc_data["content"]))
        chat_log("💾 AI 回复已持久化到历史 | content_len=%d", len(acc_data["content"]))

    chat_log("🏁 对话流结束 | session=%s", session_id)
    yield _event({"type": "done"})
    
    
@router.get("/stream")
async def chat_stream(message: str, session_id: str = "default"):
    """SSE 流式对话"""
    logger.info("🌐 SSE 请求 | session=%s | message=%.80s", session_id, message)
    return StreamingResponse(
        _stream_chat(message, session_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/history")
async def chat_history(session_id: str = "default"):
    """返回指定 session 的对话历史（供前端恢复聊天记录）"""
    logger.info("📋 获取历史 | session=%s", session_id)
    mem_adapter = create_memory_adapter("file", root_dir="temp/sessions")
    history = mem_adapter.get_session_history(session_id)
    msgs = []
    for m in history.messages:
        if isinstance(m, SystemMessage):
            continue
        msgs.append({
            "role": "user" if isinstance(m, HumanMessage) else "ai",
            "content": m.content,
        })
    logger.info("📋 返回历史 %d 条 | session=%s", len(msgs), session_id)
    return msgs
