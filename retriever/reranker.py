import numpy as np
from typing import List, Dict, Any, Tuple
from FlagEmbedding import FlagReranker
import jieba
from datetime import datetime
import asyncio

from config import settings


class Reranker:
    def __init__(self):
        import os
        local_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "models", "BAAI", "bge-reranker-base")
        if os.path.exists(local_path):
            self.reranker = FlagReranker(local_path, use_fp16=False)
        else:
            self.reranker = FlagReranker(settings.RERANK_MODEL, use_fp16=False)
        self.stop_words = set(['的', '了', '在', '是', '我', '有', '和', '就', '不', '人', '都', '一', '一个', '上', '也', '很', '到', '说', '要', '去', '你', '会', '着', '没有', '看', '好', '自己', '这'])

    def compute_rerank_score(self, query: str, documents: List[Dict[str, Any]]) -> List[Tuple[Dict[str, Any], float]]:
        if not documents:
            return []
        
        pairs = [(query, doc['content']) for doc in documents]
        scores = self.reranker.compute_score(pairs)
        
        if isinstance(scores, float):
            scores = [scores]
        
        results = list(zip(documents, scores))
        results.sort(key=lambda x: x[1], reverse=True)
        return results

    def compute_keyword_match(self, query: str, text: str) -> float:
        query_words = set([w for w in jieba.lcut(query) if w not in self.stop_words and len(w) > 1])
        text_words = set(jieba.lcut(text))
        
        if not query_words:
            return 0.0
        
        matches = query_words & text_words
        return len(matches) / len(query_words)

    def compute_timeliness_score(self, doc: Dict[str, Any]) -> float:
        if 'created_at' in doc:
            try:
                doc_time = datetime.fromisoformat(doc['created_at'])
                now = datetime.now()
                days_diff = (now - doc_time).days
                return max(0.0, 1.0 - days_diff / 365.0)
            except:
                pass
        return 0.5

    def hybrid_rerank(
        self,
        query: str,
        semantic_results: List[Tuple[Dict[str, Any], float]],
        keyword_results: List[Tuple[Dict[str, Any], float]],
        top_k: int = 5,
        user_preferences: Dict[str, Any] = None
    ) -> List[Dict[str, Any]]:
        doc_scores = {}
        
        for doc, score in semantic_results:
            doc_id = doc.get('id', id(doc))
            if doc_id not in doc_scores:
                doc_scores[doc_id] = {'doc': doc, 'semantic': 0.0, 'keyword': 0.0}
            doc_scores[doc_id]['semantic'] = max(doc_scores[doc_id]['semantic'], score)
        
        for doc, score in keyword_results:
            doc_id = doc.get('id', id(doc))
            if doc_id not in doc_scores:
                doc_scores[doc_id] = {'doc': doc, 'semantic': 0.0, 'keyword': 0.0}
            doc_scores[doc_id]['keyword'] = max(doc_scores[doc_id]['keyword'], score)
        
        candidates = []
        for data in doc_scores.values():
            doc = data['doc']
            semantic_score = data['semantic']
            keyword_score = data['keyword']
            
            keyword_match = self.compute_keyword_match(query, doc['content'])
            timeliness = self.compute_timeliness_score(doc)
            
            preference_factor = 1.0
            if user_preferences and 'preferred_categories' in user_preferences:
                if doc.get('category') in user_preferences['preferred_categories']:
                    preference_factor = 1.2
            
            hybrid_score = (
                settings.SEMANTIC_WEIGHT * semantic_score +
                settings.KEYWORD_WEIGHT * keyword_score
            ) * preference_factor
            
            final_score = 0.7 * hybrid_score + 0.2 * keyword_match + 0.1 * timeliness
            
            candidates.append((doc, final_score))
        
        candidates.sort(key=lambda x: x[1], reverse=True)
        top_candidates = candidates[:top_k * 2]
        
        if top_candidates:
            docs_for_rerank = [doc for doc, _ in top_candidates]
            reranked = self.compute_rerank_score(query, docs_for_rerank)
            # 相似度阈值过滤
            threshold = getattr(settings, 'RETRIEVAL_SCORE_THRESHOLD', -100.0)
            reranked = [(doc, s) for doc, s in reranked if s >= threshold]
            reranked = reranked[:top_k]
            return [doc for doc, _ in reranked]
        
        return []

    async def compute_rerank_score_async(
        self, query: str, documents: List[Dict[str, Any]]
    ) -> List[Tuple[Dict[str, Any], float]]:
        """异步版本的 rerank：将模型推理放入 loop.run_in_executor"""
        if not documents:
            return []

        loop = asyncio.get_running_loop()
        pairs = [(query, doc["content"]) for doc in documents]
        scores = await loop.run_in_executor(
            None,
            lambda: self.reranker.compute_score(pairs),
        )

        if isinstance(scores, float):
            scores = [scores]

        results = list(zip(documents, scores))
        results.sort(key=lambda x: x[1], reverse=True)
        return results

    async def hybrid_rerank_async(
        self,
        query: str,
        semantic_results: List[Tuple[Dict[str, Any], float]],
        keyword_results: List[Tuple[Dict[str, Any], float]],
        top_k: int = 5,
        user_preferences: Dict[str, Any] = None,
    ) -> List[Dict[str, Any]]:
        """异步版本的多因子混合重排序"""
        doc_scores = {}

        for doc, score in semantic_results:
            doc_id = doc.get("id", id(doc))
            if doc_id not in doc_scores:
                doc_scores[doc_id] = {"doc": doc, "semantic": 0.0, "keyword": 0.0}
            doc_scores[doc_id]["semantic"] = max(doc_scores[doc_id]["semantic"], score)

        for doc, score in keyword_results:
            doc_id = doc.get("id", id(doc))
            if doc_id not in doc_scores:
                doc_scores[doc_id] = {"doc": doc, "semantic": 0.0, "keyword": 0.0}
            doc_scores[doc_id]["keyword"] = max(doc_scores[doc_id]["keyword"], score)

        candidates = []
        for data in doc_scores.values():
            doc = data["doc"]
            semantic_score = data["semantic"]
            keyword_score = data["keyword"]

            keyword_match = self.compute_keyword_match(query, doc["content"])
            timeliness = self.compute_timeliness_score(doc)

            preference_factor = 1.0
            if user_preferences and "preferred_categories" in user_preferences:
                if doc.get("category") in user_preferences["preferred_categories"]:
                    preference_factor = 1.2

            hybrid_score = (
                settings.SEMANTIC_WEIGHT * semantic_score
                + settings.KEYWORD_WEIGHT * keyword_score
            ) * preference_factor

            final_score = 0.7 * hybrid_score + 0.2 * keyword_match + 0.1 * timeliness
            candidates.append((doc, final_score))

        candidates.sort(key=lambda x: x[1], reverse=True)
        top_candidates = candidates[: top_k * 2]

        if top_candidates:
            docs_for_rerank = [doc for doc, _ in top_candidates]
            reranked = await self.compute_rerank_score_async(query, docs_for_rerank)
            # 相似度阈值过滤
            threshold = getattr(settings, 'RETRIEVAL_SCORE_THRESHOLD', -100.0)
            reranked = [(doc, s) for doc, s in reranked if s >= threshold]
            reranked = reranked[:top_k]
            return [doc for doc, _ in reranked]

        return []
