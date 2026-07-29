"""
全局应用状态。
与 main_fastapi.py 分离，避免 routers 导入时的循环依赖。
"""


class AppState:
    llm_client = None
    milvus_client = None
    MCP_client = None
    tools = []
    openai_tools = []
    tool_map = {}
    str_tools = ""


state = AppState()
