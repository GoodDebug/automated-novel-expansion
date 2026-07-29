import json
import logging
from pathlib import Path
from langchain_mcp_adapters.client import MultiServerMCPClient

# 默认 mcp.json 路径（与本文件同目录）
_MCP_JSON_PATH = Path(__file__).resolve().parent / "mcp.json"

logger = logging.getLogger(__name__)

# ==========================工具函数=========================

# 加载 MCP 服务器配置
async def mcp_load_servers(file_path: str | Path | None = None) -> dict:
    """
    加载 MCP 服务器配置。
    :param file_path: 配置文件路径，默认使用同目录下的 mcp.json
    :return: 完整配置字典，如 {"mcpServers": {"weather": {...}, "fetch": {...}}}

    这里读取的是“客户端如何连接服务”的约定配置，而不是协议本体。
    """
    path = Path(file_path) if file_path else _MCP_JSON_PATH
    if not path.exists():
        logger.warning(f"未找到 mcp 配置文件: {path}")
        return {"mcpServers": {}}
    config_dir = path.resolve().parent
    with open(path, "r", encoding="utf-8") as f:
        config = json.load(f)

    # 解析相对路径：将 args 中以 ./ 开头的路径解析为 mcp.json 所在目录的相对路径
    servers = config.get("mcpServers", {})
    for name, server in servers.items():
        if server.get("transport") == "stdio" and "args" in server:
            resolved_args = []
            for arg in server["args"]:
                if arg.startswith("./") or arg.startswith(".\\"):
                    resolved = config_dir / arg
                    resolved_args.append(str(resolved))
                else:
                    resolved_args.append(arg)
            server["args"] = resolved_args

    logger.info(
        f"已加载 mcp 配置: {path}，共 {len(servers)} 个服务"
    )
    return config

# 获取 MCP 客户端
async def get_mcp_client(config_path: str | Path | None = None) -> MultiServerMCPClient:
    """
    获取 MCP 客户端。
    :param config_path: 配置文件路径，默认使用同目录下的 mcp.json
    :return: MCP 客户端实例
    """
    config = await mcp_load_servers(config_path)
    servers = config.get("mcpServers", {})
    if not servers:
        logging.warning("mcp.json 中未配置任何服务，无法获取 MCP 工具")
        return None
    logger.info(f"已加载 MCP 服务器配置: {servers}")
    # 初始化 MCP 客户端：connections 就是 mcp.json 中的 mcpServers 字典
    # 每个条目描述一台 MCP 服务该如何连接，例如 stdio 子进程或 HTTP/SSE 地址
    MCP_client = MultiServerMCPClient(connections=servers)    
    return MCP_client