import re
from typing import List

from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter


class NovelTextSplitter:
    """
    长篇小说专属文本分块器
    支持两种模式：
    1. 章节感知两阶段分块（默认推荐）：先按章节切，再章节内细分
    2. 纯递归字符分块：无规范章节标题时使用
    """

    # 中文小说章节标题正则，覆盖绝大多数命名格式
    CHAPTER_PATTERN = re.compile(
        r"^\s*(第[一二三四五六七八九十百千万零〇0-9]+[章回节卷集部]\s*.*?)\s*$",
        re.MULTILINE
    )
    
    def __init__(
        self,
        chunk_size: int = 500,
        chunk_overlap: int = 120,
        enable_chapter_split: bool = False
    ):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.enable_chapter_split = enable_chapter_split

        # 针对中文小说优化的递归分块器
        self._char_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            # 中文叙事文本专属分隔符优先级：段落 → 句末 → 句中 → 强制切分
            separators=["\n\n", "\n", "。", "！", "？", "，", "；", " ", ""]
        )

    def _split_by_chapter(self, doc: Document) -> List[Document]:
        """第一阶段：按章节标题粗切分"""
        text = doc.page_content
        matches = list(self.CHAPTER_PATTERN.finditer(text))

        # 没匹配到章节，直接返回原文档走二次细分
        if not matches:
            return [doc]

        chapter_docs = []
        for i, match in enumerate(matches):
            chapter_title = match.group(1).strip()
            start = match.start()
            # 下一章开头作为当前章结束位置
            end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
            chapter_content = text[start:end].strip()

            # 继承原文档元数据，新增章节信息
            chapter_meta = doc.metadata.copy()
            chapter_meta["chapter_title"] = chapter_title
            chapter_meta["chapter_index"] = i

            chapter_docs.append(Document(
                page_content=chapter_content,
                metadata=chapter_meta
            ))

        return chapter_docs

    def split_documents(self, documents: List[Document]) -> List[Document]:
        """
        主入口：对Document列表做小说专属分块
        :param documents: 加载器产出的原始文档列表
        :return: 分块后的文档列表，完整继承元数据+分块信息
        """
        all_chunks = []

        for doc in documents:
            # 1. 先按章节粗分（开启时）
            if self.enable_chapter_split:
                chapter_docs = self._split_by_chapter(doc)
            else:
                chapter_docs = [doc]

            # 2. 对每个章节做递归字符细分
            for chapter_doc in chapter_docs:
                chunks = self._char_splitter.split_documents([chapter_doc])

                # 3. 补充分块序号元数据
                for idx, chunk in enumerate(chunks):
                    chunk.metadata["chunk_index"] = idx
                    chunk.metadata["chunk_total"] = len(chunks)
                    chunk.metadata["chunk_size"] = len(chunk.page_content)
                    chunk.metadata["content_length"] = len(chunk.page_content)
                    all_chunks.append(chunk)

        return all_chunks