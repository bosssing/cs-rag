import jieba
import re
from typing import List, Dict, Any, Tuple, Optional
from collections import defaultdict

from config import settings
from .vector_store import VectorStore
from .reranker import Reranker


class HybridRetriever:
    def __init__(self, vector_store: VectorStore, reranker: Reranker):
        self.vector_store = vector_store
        self.reranker = reranker
        self.inverted_index = defaultdict(list)
        self._build_inverted_index()

    def _build_inverted_index(self):
        self.inverted_index.clear()
        for idx, doc in enumerate(self.vector_store.documents):
            words = jieba.lcut(doc['content'])
            for word in set(words):
                if len(word) > 1:
                    self.inverted_index[word].append((idx, words.count(word)))

    def keyword_search(self, query: str, top_k: int = 10) -> List[Tuple[Dict[str, Any], float]]:
        query_words = jieba.lcut(query)
        doc_scores = defaultdict(float)
        
        for word in query_words:
            if word in self.inverted_index:
                for doc_idx, freq in self.inverted_index[word]:
                    doc_scores[doc_idx] += freq / (1.0 + len(self.vector_store.documents[doc_idx]['content']))
        
        results = []
        for doc_idx, score in sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]:
            results.append((self.vector_store.documents[doc_idx], score))
        
        return results

    def retrieve(
        self,
        query: str,
        top_k: int = 5,
        user_preferences: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        semantic_results = self.vector_store.search(query, top_k=settings.TOP_K_RETRIEVE)
        keyword_results = self.keyword_search(query, top_k=settings.TOP_K_RETRIEVE)
        
        final_results = self.reranker.hybrid_rerank(
            query=query,
            semantic_results=semantic_results,
            keyword_results=keyword_results,
            top_k=top_k,
            user_preferences=user_preferences
        )
        
        return final_results

    def add_documents(self, documents: List[Dict[str, Any]]):
        count = self.vector_store.add_documents(documents)
        self._build_inverted_index()
        return count


class HybridRetrieverV2:
    """基于 FAISS VectorStore + 倒排索引的混合检索器 V2（异步兼容）"""

    def __init__(self, vector_store: VectorStore, reranker: Reranker):
        self.vector_store = vector_store
        self.reranker = reranker
        self.inverted_index: Dict[str, List[Tuple[int, int]]] = {}

    def _build_inverted_index(self) -> None:
        self.inverted_index.clear()
        for idx, doc in enumerate(self.vector_store.documents):
            words = jieba.lcut(doc.get("content", ""))
            for word in set(words):
                if len(word) > 1:
                    if word not in self.inverted_index:
                        self.inverted_index[word] = []
                    self.inverted_index[word].append((idx, words.count(word)))

    def keyword_search(
        self, query: str, top_k: int = 10
    ) -> List[Tuple[Dict[str, Any], float]]:
        if not self.inverted_index:
            self._build_inverted_index()

        query_words = jieba.lcut(query)
        doc_scores: Dict[int, float] = defaultdict(float)

        for word in query_words:
            if word in self.inverted_index:
                for doc_idx, freq in self.inverted_index[word]:
                    if doc_idx < len(self.vector_store.documents):
                        doc_scores[doc_idx] += freq / (
                            1.0 + len(self.vector_store.documents[doc_idx].get("content", ""))
                        )

        results = []
        for doc_idx, score in sorted(doc_scores.items(), key=lambda x: x[1], reverse=True)[:top_k]:
            results.append((self.vector_store.documents[doc_idx], score))

        return results

    async def retrieve(
        self,
        query: str,
        top_k: int = 5,
        user_preferences: Optional[Dict[str, Any]] = None,
        tenant_filter: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        # FAISS 语义搜索
        import asyncio
        loop = asyncio.get_running_loop()
        semantic_results = await loop.run_in_executor(
            None,
            lambda: self.vector_store.search(query, top_k=settings.TOP_K_RETRIEVE),
        )

        # 关键词搜索
        keyword_results = self.keyword_search(query, top_k=settings.TOP_K_RETRIEVE)

        # 重排序
        final_results = self.reranker.hybrid_rerank(
            query=query,
            semantic_results=semantic_results,
            keyword_results=keyword_results,
            top_k=top_k,
            user_preferences=user_preferences,
        )

        return final_results

    async def add_documents(self, documents: List[Dict[str, Any]]) -> int:
        count = self.vector_store.add_documents(documents)
        self._build_inverted_index()
        return count
