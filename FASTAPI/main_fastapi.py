"""
FastAPI 应用入口 — Novel RAG Agent

复用现有 FASTAPI/ 模块：
  - MCP_SERVER/MCP_utils → get_mcp_client
  - LLM/llm_adapters → create_llm_adapter
  - RAG.RAG_Milvus_utils → create_Milvus_client (仅 list_books 用)

所有 RAG 操作通过 MCP 子进程执行，不走直接调用。

启动：uvicorn main_fastapi:app --host 0.0.0.0 --port 8000
"""

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langchain_core.utils.function_calling import convert_to_openai_tool

from LLM.llm_adapters import create_llm_adapter
from RAG.RAG_Milvus_utils import create_Milvus_client, ensure_collection_ready
from MCP_SERVER.MCP_utils import get_mcp_client

from config import COLLECTION_REGISTRY, EXPECTED_SCHEMA_TXT, INDEX_CONFIG_TXT

from routers import chat_router, ingest_router, crawler_router
from app_state import state

load_dotenv(Path(__file__).resolve().parent / ".env")

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


# ========== 全局状态（定义见 app_state.py） ==========


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("🚀 正在初始化服务依赖...")

    # 1. MCP 客户端（全局单例，子进程长期存活）
    _MCP_JSON_PATH = Path(__file__).parent / "MCP_SERVER/mcp.json"
    state.MCP_client = await get_mcp_client(_MCP_JSON_PATH)
    tools = await state.MCP_client.get_tools()
    state.tools = tools
    state.openai_tools = [convert_to_openai_tool(t) for t in tools]
    state.tool_map = {t.name: t for t in tools}
    state.str_tools = f"已获取 {len(tools)} 个 MCP 工具: {[t.name for t in tools]}"
    logger.info(state.str_tools)

    # 2. Milvus 客户端 + 集合自愈
    state.milvus_client = create_Milvus_client()
    for key, reg in COLLECTION_REGISTRY.items():
        ensure_collection_ready(
            client=state.milvus_client,
            collection_name=reg["collection_name"],
            force_rebuild=False,
            coll_desc=reg["description"],
            expected_schema=EXPECTED_SCHEMA_TXT,
            index_config=INDEX_CONFIG_TXT,
        )
        logger.info("集合 %s 已就绪", reg["collection_name"])

    # 3. LLM 客户端
    state.llm_client = create_llm_adapter(
        interface_format="deepseek",
        model_provider="openai",
        base_url=os.getenv("DeepSeek_API_URL"),
        model_name="deepseek-v4-flash",
        api_key=os.getenv("DeepSeek_API_KEY"),
        temperature=0.7,
        max_tokens=4096,
        timeout=600,
    )

    logger.info("✅ 服务依赖初始化完成")
    yield

    if state.milvus_client:
        state.milvus_client.close()
    logger.info("🛑 服务资源已释放")


app = FastAPI(title="Novel RAG Agent API", version="1.0.0", lifespan=lifespan)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
app.include_router(chat_router, prefix="/api/chat")
app.include_router(ingest_router, prefix="/api/ingest")
app.include_router(crawler_router, prefix="/api/crawler")


@app.get("/api/health")
async def health():
    return {"status": "ok"}
