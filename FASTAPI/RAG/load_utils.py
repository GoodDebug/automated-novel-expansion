import logging

from typing import  List, Tuple
from langchain_core.documents import Document

from .DocumentLoader import  DocumentLoadConfig , RAG_Document_Loader
from .TextSplitter import NovelTextSplitter




logger = logging.getLogger(__name__)


def load_and_split_novels(
    file_paths: List[str],
    config: DocumentLoadConfig = None
) -> Tuple[bool, List[Document]]:
    """
    小说文档完整流水线：加载 → 清洗 → 分块
    """
    # 1. 复用你已有的批量加载能力
    
    success, docs = RAG_Document_Loader(file_paths, config)
    if not success:
        logger.error("❌ 文档加载失败")
        return False, []
    
    logger.info(f"文档加载完成，原始文档{len(docs)}个")

    # 2. 初始化小说专属分块器
    try:
        splitter = NovelTextSplitter(
            chunk_size=500,
            chunk_overlap=120,
            enable_chapter_split=True
        )

        # 3. 执行分块
        chunked_docs = splitter.split_documents(docs)
        logger.info(f"分块完成，共 {len(chunked_docs)} 个文本块")
    except Exception as e:
        logger.error(f"分块失败：{e}", exc_info=True)
        return False, []

    logger.info(f"文档加载完成，原始文档{len(docs)}个，分块后共{len(chunked_docs)}个文本块")        
    

    return True, chunked_docs
