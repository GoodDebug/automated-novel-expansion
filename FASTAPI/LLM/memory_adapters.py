# memory_adapters.py
# -*- coding: utf-8 -*-
import json
import logging
import os

from typing import Dict, List, Optional, Callable

from langchain_core.messages import (
    BaseMessage,
    message_to_dict,
    messages_from_dict,
)
from langchain_core.chat_history import (
    BaseChatMessageHistory,
    InMemoryChatMessageHistory,
)


def guard_unloaded(func):
    """装饰器：校验实例是否已卸载，提前抛出清晰异常"""
    def wrapper(self, *args, **kwargs):
        if self._unloaded:
            raise RuntimeError(
                f"当前 MemoryAdapter 实例已调用 unload() 进入僵尸态，"
                f"不可再执行 {func.__name__}，请新建实例"
            )
        return func(self, *args, **kwargs)
    return wrapper


# ====================== 抽象基类 ======================

class BaseMemoryAdapter:
    """
    对话记忆底层驱动抽象基类。
    与 EmbeddingAdapter / RerankAdapter 设计范式统一。

    - get_session_history(session_id) -> BaseChatMessageHistory
      返回值即为 RunnableWithMessageHistory 所需的
      Callable[[str], BaseChatMessageHistory]，零适配成本。
    - clear_session / list_sessions 提供额外会话管理能力。
    - 支持 with 语句自动清理资源。
    """

    def __init__(self):
        self._unloaded = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.unload()

    @guard_unloaded
    def get_session_history(self, session_id: str) -> BaseChatMessageHistory:
        """获取 LangChain 标准消息历史存储实例"""
        raise NotImplementedError

    @guard_unloaded
    def clear_session(self, session_id: str) -> None:
        """清空单个会话全部历史"""
        raise NotImplementedError

    @guard_unloaded
    def list_sessions(self) -> List[str]:
        """列出全部存在的 session_id"""
        raise NotImplementedError

    @guard_unloaded
    def trim_messages(
        self,
        messages: List[BaseMessage],
        max_token: int = 2000,
        token_counter: Optional[Callable] = None,
    ) -> List[BaseMessage]:
        """通用消息截断，超出 max_token 时按"保留最近"策略截断"""
        if not token_counter:
            return messages
        from langchain_core.messages import trim_messages as _trim
        return _trim(
            messages,
            max_tokens=max_token,
            strategy="last",
            token_counter=token_counter,
            include_system=True,
        )

    @guard_unloaded
    def unload(self):
        """安全释放资源，幂等"""
        if self._unloaded:
            logging.warning("MemoryAdapter 已执行 unload，无需重复释放")
            return
        self._unloaded = True
        logging.info("MemoryAdapter 资源释放完成")


# ====================== 自定义 BaseChatMessageHistory 实现 ======================
# 用于支持 JSON 文件持久化的消息历史存储

class JsonFileChatMessageHistory(BaseChatMessageHistory):
    """
    将消息历史以 JSON 格式持久化到单个文件。
    每次 add_message 会立即写盘，确保进程异常退出时数据不丢。

    消息序列化使用 LangChain 标准的 message_to_dict / messages_from_dict，
    保证与 InMemoryChatMessageHistory 的格式兼容。
    """

    def __init__(self, file_path: str):
        super().__init__()
        self.file_path = file_path
        self._messages: List[BaseMessage] = []
        self._load()

    def _load(self):
        """从 JSON 文件恢复消息"""
        if not os.path.exists(self.file_path):
            self._messages = []
            return
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                raw = json.load(f)
            self._messages = messages_from_dict(raw)
        except (json.JSONDecodeError, KeyError, TypeError) as e:
            logging.warning("读取历史文件失败 %s，将重新创建: %s", self.file_path, e)
            self._messages = []

    def _save(self):
        """将消息写入 JSON 文件"""
        raw = [message_to_dict(m) for m in self._messages]
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(raw, f, ensure_ascii=False, indent=2)

    @property
    def messages(self) -> List[BaseMessage]:
        return self._messages

    def add_message(self, message: BaseMessage) -> None:
        self._messages.append(message)
        self._save()

    def clear(self) -> None:
        self._messages = []
        if os.path.exists(self.file_path):
            os.remove(self.file_path)


# ====================== 内存实现 ======================

class InMemoryAdapter(BaseMemoryAdapter):
    """
    内存级对话记忆。
    所有 session 存储在进程内存 Dict 中，重启后丢失。
    适合开发调试或对持久化无要求的场景。
    """
    def __init__(self):
        super().__init__()
        self._store: Dict[str, InMemoryChatMessageHistory] = {}

    @guard_unloaded
    def get_session_history(self, session_id: str) -> InMemoryChatMessageHistory:
        if session_id not in self._store:
            self._store[session_id] = InMemoryChatMessageHistory()
        return self._store[session_id]

    @guard_unloaded
    def clear_session(self, session_id: str) -> None:
        if session_id in self._store:
            self._store[session_id].clear()
            del self._store[session_id]

    def list_sessions(self) -> List[str]:
        return list(self._store.keys())


# ====================== JSON 文件持久化实现 ======================

class FileMemoryAdapter(BaseMemoryAdapter):
    """
    JSON 文件持久化对话记忆。
    每个 session_id 对应一个 .json 文件，存放在 root_dir 目录下。
    每次写入立即刷盘，进程异常退出不丢数据。
    进程重启后历史仍在，适合需要持久记忆的场景。

    :param root_dir: 会话历史文件存放根目录，默认为 ./chat_sessions
    """
    def __init__(self, root_dir: str = "./chat_sessions"):
        super().__init__()
        self.root_dir = root_dir
        os.makedirs(self.root_dir, exist_ok=True)

    def _get_file_path(self, session_id: str) -> str:
        return os.path.join(self.root_dir, f"{session_id}.json")

    @guard_unloaded
    def get_session_history(self, session_id: str) -> JsonFileChatMessageHistory:
        return JsonFileChatMessageHistory(self._get_file_path(session_id))

    @guard_unloaded
    def clear_session(self, session_id: str) -> None:
        file_path = self._get_file_path(session_id)
        if os.path.exists(file_path):
            os.remove(file_path)

    @guard_unloaded
    def list_sessions(self) -> List[str]:
        sessions = []
        if not os.path.isdir(self.root_dir):
            return sessions
        for fname in os.listdir(self.root_dir):
            if fname.endswith(".json"):
                sid = fname[:-5]
                sessions.append(sid)
        return sessions


# ====================== 工厂函数 ======================

def create_memory_adapter(
    interface_format: str,
    **kwargs,
) -> BaseMemoryAdapter:
    """
    工厂函数：根据 interface_format 创建对应的记忆适配器实例。

    :param interface_format: "memory" → 内存模式 | "file" → JSON 文件持久化模式
    :param kwargs: 传递给具体实现类的参数（如 file 模式的 root_dir）
    :return: BaseMemoryAdapter 实例
    """
    fmt = interface_format.strip().lower()
    if fmt == "memory":
        return InMemoryAdapter()
    elif fmt == "file":
        return FileMemoryAdapter(**kwargs)
    else:
        raise ValueError(f"不支持的记忆适配器类型：{interface_format}")
