# Novel RAG Agent — 基于大模型的智能小说检索与问答系统

[![Python](https://img.shields.io/badge/Python-3.11-blue)](https://www.python.org/)
[![LangChain](https://img.shields.io/badge/LangChain-1.3-green)](https://python.langchain.com/)
[![Milvus](https://img.shields.io/badge/Milvus-2.6-orange)](https://milvus.io/)
[![FastMCP](https://img.shields.io/badge/FastMCP-3.4.4-purple)](https://gofastmcp.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

一个从零构建的完整 **RAG（检索增强生成）+ Agent** 系统，支持小说文档的智能语义检索与多轮对话问答。采用两阶段检索架构（向量检索 + Cross-Encoder 重排序），集成 MCP 协议实现工具化 Agent 调用，并具备流式输出、对话记忆、多集合管理等生产级能力。

---

## 📑 目录

- [项目背景](#-项目背景)
- [核心特性](#-核心特性)
- [系统架构](#-系统架构)
- [模块说明](#-模块说明)
- [快速开始](#-快速开始)
- [运行示例](#-运行示例)
- [技术栈](#-技术栈)
- [设计模式](#-设计模式)
- [未来规划](#-未来规划)
- [项目结构](#-项目结构)

---

## 🎯 项目背景

### 动机

在阅读长篇小说时，读者经常需要回顾分散在数百章中的人物外貌、性格、事件等信息。传统的关键词搜索无法理解语义（如「那位炎帝」指代「萧炎」），而通用的 AI 聊天机器人缺乏对特定小说内容的深度理解。

本系统通过 RAG 技术将小说文档向量化存储，支持自然语言语义检索，并结合 LLM Agent 实现多轮上下文感知的知识问答。

### 学习目标

该项目作为 **AI 工程化实践项目**，覆盖了 RAG 全链路（文档加载 → 文本分块 → Embedding → 向量检索 → 重排序 → LLM 生成）、MCP 协议集成、适配器模式、异常体系设计、流式输出、对话记忆管理等工程实践。

---

## ✨ 核心特性

- **完整 RAG 数据流水线** — 多编码文档加载 → 章节感知文本分块 → 批量向量化 → Milvus 向量库写入（指数退避重试）
- **两阶段检索架构** — Bi-Encoder 向量召回 top-N（快）→ Cross-Encoder 精排 top-K（准），兼顾检索速度与精度
- **流式输出** — 逐 token 推送用户，区分模型思考链（reasoning_content）与正式回答
- **MCP 协议工具化 Agent** — 基于 MCP（Model Context Protocol）stdio 传输，LLM 可动态发现并调用 RAG 搜索、文档入库、天气查询等工具
- **多集合管理** — 集合注册表统一管理逻辑名与真实集合名映射，支持正文/实体/剧情等多知识库扩展
- **适配器三层模型抽象** — LLM（DeepSeek/Grok）、Embedding（BGE/Ollama/OpenAI）、Reranker（bge-reranker） 独立抽象，通过工厂函数切换
- **生产级异常体系** — `DocumentLoadError` / `EmbeddingError` / `MilvusDataError` 分级异常类
- **对话记忆** — 支持进程内内存模式（开发调试）与 JSON 文件持久化模式（生产级会话历史保存）
- **集合 Schema 自愈** — 启动时校验、自动重建、索引修复
- **WSL2 环境适配** — 自动获取 Windows 宿主机 IP + 代理白名单
- **文件上传入库** — Vue 前端 FormData 上传 → FastAPI 接收 → MCP 子进程处理的完整全链路
- **对话历史持久化** — `FileMemoryAdapter` 将对话保存到磁盘，切换页面后自动恢复
- **入库去重** — `content_hash` 精确去重 + 批量向量语义去重（可选），避免重复数据
- **Docker Compose 部署** — 前端 + 后端 + Nginx + Milvus 一键编排
- **小说爬虫模块** — 支持单页/批量网页抓取 + 小说章节自动发现与批量下载（Playwright 动态渲染 + API 拦截双模式）

---

## 🏗 系统架构

```
┌─────────────────────────────────────────────────────────────┐
│                      入口层（双模式）                         │
│  CLI: cli_Main_Server.py / API: main_fastapi.py（SSE）   │
│              + MCP Tool Calling + Conversation Memory        │
├─────────────────────────────────────────────────────────────┤
│            MCP 服务端 (FASTAPI/MCP_SERVER/)                   │
│ ┌─────────────┐ ┌──────────────┐ ┌──────────────┐           │
│ │ RAG 搜索     │ │ 文件入库      │ │ 天气查询      │           │
│ │ 工具         │ │ 工具          │ │ 工具(MCP)     │           │
│ └─────────────┘ └──────────────┘ └──────────────┘           │
├─────────────────────────────────────────────────────────────┤
│              RAG 引擎层 (FASTAPI/RAG/)                       │
│ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐    │
│ │Document  │→│TextSplit │→│Embedding │→│Two-Stage     │    │
│ │Loader    │ │(章节/块)  │ │(BGE)     │ │Retrieval     │    │
│ └──────────┘ └──────────┘ └──────────┘ │Bi-Encoder    │    │
│                                        │ → Cross-Enc  │    │
│ ┌──────────┐ ┌────────────────────────┐ └──────────────┘    │
│ │Custom    │ │Milvus Operations        │                    │
│ │Exception │ │(自愈/重试/流式写入)      │                     │
│ └──────────┘ └─────────────────────────┘                      │
├──────────────────────────────────────────────────────────────┤
│           LLM + 记忆适配层 (FASTAPI/LLM/)                     │
│ ┌───────────────────────┐ ┌───────────────────────┐          │
│ │ LLM Adapter           │ │ Memory Adapter        │          │
│ │ (DeepSeek/Grok)       │ │ (InMemory/File)       │          │
│ │ factory + stream      │ │ guard_unloaded + with │          │
│ │ invoke/stream/batch   │ │ trim_messages         │          │
│ └───────────────────────┘ └───────────────────────┘          │
├──────────────────────────────────────────────────────────────┤
│             数据层 / 工具层                                   │
│ ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐    │
│ │Milvus    │ │Sentence  │ │Cross     │ │WSL Utils     │    │
│ │向量库     │ │Transform │ │Encoder   │ │(IP/代理)      │    │
│ └──────────┘ └──────────┘ └──────────┘ └──────────────┘    │
└─────────────────────────────────────────────────────────────┘
```

### 数据流向

```
.txt 文件
  → DocumentLoader (多编码检测)
  → TextSplitter (章节感知分块, chunk_size=500)
  → Embedding (BGE-small-zh, 512维)
  → Milvus 向量库 (IVF_FLAT, COSINE)
  → 用户提问 → Bi-Encoder 召回 top-20
  → Cross-Encoder 精排 top-5 (bge-reranker-v2-m3)
  → LLM + 上下文生成回答 (DeepSeek-V4, 深度思考模式)
```

---

## 📦 模块说明

### LLM 适配器 (`LLM/llm_adapters.py`)

| 类/函数                  | 作用                                                             |
| ------------------------ | ---------------------------------------------------------------- |
| `BaseLLMAdapter`       | 抽象基类，定义`invoke` / `stream` / `batch` + 异步封装     |
| `DeepSeekAdapter`      | LangChain`init_chat_model`，支持 `thinking_enabled` 深度思考 |
| `GrokAdapter`          | 原生 OpenAI SDK                                                  |
| `create_llm_adapter()` | 工厂函数，`"deepseek"` / `"grok"` 切换                       |

`stream()` 返回 `Iterator[AIMessageChunk]`，可在迭代中即时输出 token 并检测 `tool_calls`。

### 记忆适配器 (`LLM/memory_adapters.py`)

| 类/函数                     | 作用                                                           |
| --------------------------- | -------------------------------------------------------------- |
| `BaseMemoryAdapter`       | 抽象基类 +`guard_unloaded` + `with` 语句支持               |
| `InMemoryAdapter`         | 进程内存存储（开发调试用）                                     |
| `FileMemoryAdapter`       | JSON 文件持久化（`JsonFileChatMessageHistory` 每次写入刷盘） |
| `create_memory_adapter()` | 工厂函数，`"memory"` / `"file"` 切换                       |

返回值 `BaseChatMessageHistory` 可直接接入 `RunnableWithMessageHistory`，零适配成本。

### RAG 引擎 (`RAG/`)

| 模块                      | 功能                                                                              |
| ------------------------- | --------------------------------------------------------------------------------- |
| `DocumentLoader.py`     | 模板方法模式，支持`.txt` / `.pdf` / `.md`，多编码兜底                       |
| `TextSplitter.py`       | 章节感知分块（`chunk_size=500`, `overlap=120`）                               |
| `embedding_adapters.py` | `LoadEmbeddingAdapter`（BGE, GPU FP16/8-bit）/ `OpenAI` / `Ollama` 三种后端 |
| `load_utils.py`         | `load_and_split_novels()` 加载+分块流水线                                       |
| `RAG_Milvus_utils.py`   | 集合管理 + 入库流水线 + 两阶段检索 + 异常体系（771 行核心模块）                   |
| `rerank_adapter.py`     | `LoadRerankAdapter`（CrossEncoder, bge-reranker-v2-m3, FP16/8-bit）             |

#### 入库流水线（`RAG_Milvus_utils.py`）

```
load_documents(file_paths) → List[Document]
    ↓
prepare_embeddings(docs, embed_model, batch_size=64) → Generator[yield batch]
    ↓
dedup_pre_insert(records, enable_vector_dedup=False) → (filtered, dropped)
    → content_hash 精确去重（可选向量语义去重）
    ↓
upsert_to_milvus(client, records_iter, batch_size=128, auto_flush=False)
    → 指数退避重试(max_attempts=3) → (success_count, fail_count)
    ↓
init_Milvus_Collection() — 薄编排层
```

#### 检索流水线

```
search_Milvus(query, collection, embed, client, reranker=None, top_k_retrieve=20, top_k_rerank=5)
    → Stage 1: Bi-Encoder 向量召回 (Milvus search)
    → Stage 2: Cross-Encoder 精排 (bge-reranker-v2-m3, optional)
    → List[SearchResult] { content, chunk_id, vector_score, rerank_score, metadata }
```

### MCP 服务端 (`MCP_SERVER/McpServerByFastMCP.py`)

| 工具                    | 功能                                 | 使用场景          |
| ----------------------- | ------------------------------------ | ----------------- |
| `RAG_search_by_query` | 语义搜索，逻辑名→真实集合名自动映射 | 查询小说内容      |
| `RAG_init_collection` | 文档文件入库                         | 导入新小说        |
| `get_weather`         | 和风天气 API 查询                    | 演示外部 API 工具 |

### 集合注册表 (`config.py`)

```python
COLLECTION_REGISTRY = {
    "txt": {
        "collection_name": "txt_knowledge",   # 真实 Milvus 集合名
        "description": "小说正文知识库",      # LLM 可发现的业务描述
        "schema": EXPECTED_SCHEMA_TXT,
        "index_config": INDEX_CONFIG_TXT,
    },
    # 扩展点：实体集合、剧情集合、时间线集合 ...
}
COLLECTION_NAMES = list(COLLECTION_REGISTRY.keys())  # ["txt", ...]
```

新增集合只需在注册表中加一项，LLM 自动发现，无需改其他代码。

### 爬虫模块 (`routers/crawler.py` + `UTILS/crawler_utils.py`)

| 接口                                 | 功能                        | 前端页面        |
| ------------------------------------ | --------------------------- | --------------- |
| `POST /api/crawler/fetch`          | 单页抓取（动态/拦截双模式） | CrawlerView.vue |
| `POST /api/crawler/batch`          | 批量 URL 抓取               | CrawlerView.vue |
| `POST /api/crawler/novel/chapters` | 从小说首页发现全部章节      | CrawlerView.vue |
| `POST /api/crawler/novel/crawl`    | 批量下载选定章节内容        | CrawlerView.vue |

- 浏览器管理：Playwright 单例复用 + `atexit` 自动清理
- 内容解析：内置 `extract_chapter_list()` / `extract_chapter_content()` / `clean_text()` 等 HTML 清洗工具
- 用户确认：前端章节列表可勾选，分批下载（20 章/批）

---

## 🌐 API 接口

| 方法 | 路径                            | 说明                                                      |
| ---- | ------------------------------- | --------------------------------------------------------- |
| GET  | `/api/chat/stream`            | SSE 流式对话（`?message=xxx&session_id=default`）       |
| GET  | `/api/chat/history`           | 获取对话历史（`?session_id=default`）                   |
| POST | `/api/ingest/upload`          | 上传 TXT 文件入库（FormData:`book_name` + `files[]`） |
| GET  | `/api/ingest/books`           | 已入库书籍列表                                            |
| GET  | `/api/health`                 | 健康检查                                                  |
| POST | `/api/crawler/fetch`          | 单页网页抓取（`?url=xxx&mode=dynamic\|intercept`）       |
| POST | `/api/crawler/batch`          | 批量网页抓取                                              |
| POST | `/api/crawler/novel/chapters` | 小说章节发现                                              |
| POST | `/api/crawler/novel/crawl`    | 小说章节批量下载                                          |

---

## 🚀 快速开始

### 环境要求

- Python 3.11+
- Node.js 20+（运行 Vue 前端时需要）
- Milvus 向量数据库（Windows 宿主机 或 Docker）
- DeepSeek API Key（或其他 OpenAI 兼容 LLM）
- GPU 推荐（Embedding + Reranker 推理）

### 1. 克隆项目

```bash
git clone <your-repo-url>
cd novel-rag-agent
```

### 2. 安装依赖

```bash
# 方式一：Conda（推荐，自动处理系统依赖）
conda env create -f environment.yml
conda activate novel-rag-agent

# 方式二：pip（已有 Python 3.11 环境）
pip install -r requirements.txt
```

### 3. 配置环境变量

复制 `.env.example` 为 `.env` 并填写：

```bash
# DeepSeek API
DeepSeek_API_KEY=your_api_key
DeepSeek_API_URL=https://api.deepseek.com

# Embedding 模型
EMBEDDING_MODEL_NAME=BAAI/bge-small-zh-v1.5
VEC_DIM=512

# Milvus 连接
MILVUS_PORT=19530
# 剩余配置见 .env 文件

# 可选：HuggingFace 离线模式（模型已缓存时跳过联网检查）
HF_HUB_OFFLINE=1
```

### 4. 启动 Milvus

如果 Windows 宿主机已安装，确保 Milvus 服务运行在 `19530` 端口。 或使用 Docker：

```bash
docker run -d --name milvus -p 19530:19530 -p 9091:9091 milvusdb/milvus:latest
```

### 5. 运行（双模式）

**模式一：CLI 命令行（快速测试）**

```bash
python cli_Main_Server.py
```

**模式二：FastAPI + Vue 前端（推荐）**

```bash
# 终端 1：启动后端
cd FASTAPI && uvicorn main_fastapi:app --port 8000

# 终端 2：启动前端
cd VUE && npm run dev
```

前端访问 `http://localhost:5173`，支持对话 + 文件入库 + 爬虫三页面。

**模式三：Docker 部署**

```bash
cd DEPLOY && docker compose up --build -d
# 访问 http://localhost
```

**模式四：Docker Compose 编排（完整服务栈，推荐用于生产/测试）**

```bash
# 1. 首次部署注释 HF_HUB_OFFLINE=1，让模型能下载（编辑 FASTAPI/.env）
# HF_HUB_OFFLINE=1

# 2. 构建并启动（有 GPU 时加 -f docker-compose.gpu.yml）
cd Study-Test/05Prompt-Message-Template
docker compose -f DEPLOY/docker-compose.yml -f DEPLOY/docker-compose.gpu.yml up -d

# 3. 确认所有服务健康
docker compose -f DEPLOY/docker-compose.yml ps

# 4. 访问 http://localhost
```

### 6. 首次使用需要做数据入库

当前需要本地启动向量数据库服务。后如果使用终端测试的话，先将小说 `.txt` 文件放入 `story/` 目录，然后在对话中输入「请将小说入库」，Agent 将调用 `RAG_init_collection` 工具自动完成；或在入库页面选择文件上传。

> 使用爬虫功能需要安装 Playwright 浏览器内核：`playwright install chromium`

---

## 📖 运行示例

```
你: 有哪些可用的 RAG 集合？
🤖 AI: 目前系统中有一个名为「txt」的RAG集合，对应的是**小说正文知识库**。
      如需查询该集合，使用 RAG_search_by_query 工具并设置 collection_name 为 "txt"。

你: 这部小说里有哪些主要人物？
[Agent 自动调用 RAG_search_by_query]
🔧 模型触发工具调用: ['RAG_search_by_query']
[检索结果...]
--- 回答 ---
根据检索到的内容，主要人物包括：a、b...

你: 介绍一下萧炎的性格特点
[Agent 自动使用历史上下文 + RAG 检索]
--- 回答 ---
萧炎性格火热...（结合历史上下文 + 新检索结果）
```

---

## 🛠 技术栈

| 类别                    | 技术                             | 版本        |
| ----------------------- | -------------------------------- | ----------- |
| **LLM**           | DeepSeek-V4 (API)                | —          |
| **Embedding**     | BAAI/bge-small-zh-v1.5           | 本地部署    |
| **Reranker**      | BAAI/bge-reranker-v2-m3          | 本地部署    |
| **向量数据库**    | Milvus                           | 2.6+        |
| **RAG 框架**      | LangChain Core                   | 1.4+        |
| **MCP 协议**      | FastMCP / langchain-mcp-adapters | 3.4.4 / 0.3 |
| **深度学习**      | PyTorch, Sentence-Transformers   | 2.12 / 5.6  |
| **前端框架**      | Vue 3 + Vite                     | —          |
| **前端路由**      | vue-router                       | 4.5         |
| **Markdown 渲染** | marked                           | 15          |
| **代码高亮**      | highlight.js                     | 11          |
| **前端语言**      | JavaScript                       | —          |
| **样式**          | Tailwind CSS                     | 4           |
| **网页抓取**      | Playwright                       | —          |
| **HTML 解析**     | BeautifulSoup 4                  | 4           |
| **Python**        | 3.11+                            | —          |

---

## 🎨 设计模式

项目广泛使用软件设计模式，体现了生产级工程实践：

| 模式                   | 应用位置                                                                                                              | 说明                           |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------- | ------------------------------ |
| **适配器模式**   | LLM/Embedding/Reranker/Memory 四大适配器体系                                                                          | 统一接口、多后端互换           |
| **工厂模式**     | `create_llm_adapter()` / `create_embedding_adapter()` / `create_rerank_adapter()` / `create_memory_adapter()` | 一行代码切换实现               |
| **模板方法模式** | `BaseDocumentLoader.load()`                                                                                         | 固定流程，子类只需实现具体步骤 |
| **注册表模式**   | `COLLECTION_REGISTRY`                                                                                               | 集中管理多集合元数据           |
| **策略模式**     | `retry_on_failure()` 指数退避 vs 直接失败                                                                           | 运行时选择容错策略             |

---

## 🔮 未来规划

### 近期

- [ ] 前端增强：多会话管理 / 管理员界面 / 主题切换
- [ ] 多集合搜索路由（根据问题类型自动选集合）
- [ ] Prompt Manager：系统提示词模板化 + 版本管理

### 中期

- [ ] 多格式文档支持（PDF / EPUB）
- [ ] 单元测试 + 集成测试（pytest）
- [ ] 对话历史管理（查看 / 清理历史会话）
- [ ] 多模型路由（主模型失败→自动切换备用模型）

### 远期

- [ ] LoRA 微调（领域模型定制）
- [ ] 多模态检索（文本 + 图片）
- [ ] 向量记忆（将对话历史存入 Milvus 实现语义检索）

---

## 📂 项目结构

```
├── .dockerignore                 # Docker 构建忽略规则
├── 开发流水线步骤.md              # 开发流水线流程说明
│
FASTAPI/
├── main_fastapi.py            # 🎯 FastAPI 入口（SSE 流式接口）
├── cli_Main_Server.py         # 🎯 CLI 入口（命令行 Agent）
├── config.py                  # 集合注册表 + Schema/索引定义
├── app_state.py               # 全局应用状态（隔离循环依赖）
├── GetEnvInfo.py              # 🔍 环境诊断工具
├── .env.example               # 📄 环境变量模板
│
├── routers/                   # 📡 FastAPI 路由
│   ├── __init__.py
│   ├── chat.py                #   SSE 流式对话 + 历史
│   ├── ingest.py              #   文件上传 + 书籍列表
│   └── crawler.py             #   网页/小说爬虫
│
├── LLM/                       # 🧠 LLM + 记忆适配器
│   ├── __init__.py
│   ├── llm_adapters.py        #   LLM 适配器 (383 行)
│   └── memory_adapters.py     #   记忆适配器 (238 行)
│
├── MCP_SERVER/                # 🔌 MCP 协议集成
│   ├── __init__.py
│   ├── MCP_utils.py           #   客户端：配置加载 + 路径解析
│   ├── McpServerByFastMCP.py  #   服务端：工具定义 + RAG/天气 (238 行)
│   └── mcp.json               #   连接配置（相对路径，可移植）
│
├── RAG/                       # 📚 RAG 引擎
│   ├── __init__.py
│   ├── DocumentLoader.py      #   文档加载框架（模板方法模式）
│   ├── TextSplitter.py        #   章节感知文本分块器
│   ├── embedding_adapters.py  #   Embedding 适配器（本地/OAI/Ollama, 374 行）
│   ├── load_utils.py          #   加载+分块流水线
│   ├── RAG_Milvus_utils.py    #   向量库操作 + 两阶段检索 + 异常体系 (771 行)
│   └── rerank_adapter.py      #   Cross-Encoder 重排序适配器 (183 行)
│
├── UTILS/                     # 🔧 工具模块
│   ├── __init__.py
│   ├── WSL_utils.py           #   WSL2 宿主机 IP/代理白名单
│   ├── File_utils.py          #   通用文件读取
│   ├── crawler_utils.py       #   爬虫引擎（Playwright + 解析）
│   └── snowflake.py           #   雪花 ID 生成器
│
├── temp/                      # 📁 运行时数据
│   ├── uploads/               #   上传文件暂存（入库后清理）
│   └── sessions/              #   对话历史持久化
│
└── old_Main_AGENT_Server/     # 📦 归档旧版（仅供参考）
    └── ...                    #   旧版实验代码


VUE/                       # 🖥 Vue 3 + Vite 前端
├── .env.example               # 📄 前端环境变量模板
├── index.html                 #   HTML 入口
├── vite.config.js             #   Vite 配置（/api 代理）
├── package.json               #   前端依赖
├── src/
│   ├── main.js                #   应用入口 + 路由配置
│   ├── App.vue                #   导航外壳
│   ├── views/
│   │   ├── ChatView.vue       #   对话页面（SSE 流式）
│   │   ├── IngestView.vue     #   入库页面（文件上传）
│   │   └── CrawlerView.vue    #   爬虫页面（双模式）
│   ├── components/
│   │   ├── MessageList.vue    #   消息列表组件
│   │   ├── ChatInput.vue      #   输入框组件
│   │   └── FileSelector.vue   #   文件选择器（拖拽 + 点击）
│   └── api/index.js              #   API 封装
 
DEPLOY/                    # 🐳 Docker 部署
├── docker-compose.yml              #   主编排文件（全服务）
├── docker-compose.gpu.yml          #   GPU 覆盖配置
├── docker-compose.milvus-only.yml  #   调试专用（仅向量库三组件）
├── Dockerfile.backend              #   后端镜像（Python + PyTorch）
├── Dockerfile.frontend             #   前端镜像（Vue → Nginx）
├── nginx.conf                      #   反向代理 + SSE 支持
└── 打包运行执行说明.md              #   部署文档
```

代码量统计（排除归档旧版）：**27 个 Python 文件 + 7 个 Vue 组件 + 2 个 JS 文件，~5,000 行代码**。

---

## 📄 License

### Apache License 2.0

---

## 🙏 致谢

- [Milvus](https://milvus.io/) — 高性能向量数据库
- [LangChain](https://python.langchain.com/) — LLM 应用开发框架
- [FastMCP](https://gofastmcp.com/) — 极简 MCP 服务端框架
- [BAAI](https://huggingface.co/BAAI) — 高质量中文 Embedding/Reranker 模型
- [didilili](https://didilili.github.io/) — 高质量学习资源
