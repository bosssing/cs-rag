"""基于 Qdrant 的向量存储，替代原有 FAISS"""
import asyncio
import uuid
from typing import List, Dict, Optional, Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qdrant_models
from sentence_transformers import SentenceTransformer

from config import settings


class QdrantVectorStore:
    """基于 Qdrant 的向量存储"""

    def __init__(self, collection_name: str = None):
        self.collection_name = collection_name or settings.QDRANT_COLLECTION_NAME
        self.client = QdrantClient(
            url=settings.QDRANT_URL,
            api_key=settings.QDRANT_API_KEY,
        )
        self.embedder = SentenceTransformer(
            settings.EMBEDDING_MODEL_NAME,
            device=settings.EMBEDDING_DEVICE,
        )
        self._vector_size = settings.VECTOR_DIMENSION or 768

    async def ensure_collection(self) -> None:
        """确保集合存在，不存在则创建"""
        collections = self.client.get_collections()
        names = [c.name for c in collections.collections]
        if self.collection_name not in names:
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=qdrant_models.VectorParams(
                    size=self._vector_size,
                    distance=qdrant_models.Distance.COSINE,
                ),
            )

    async def add_documents(self, documents: List[Dict[str, Any]]) -> int:
        """批量添加文档向量，返回成功添加数"""
        await self.ensure_collection()

        texts = [doc.get("content", "") for doc in documents]
        if not texts:
            return 0

        # 编码器放到线程池执行，避免阻塞事件循环
        loop = asyncio.get_running_loop()
        vectors = await loop.run_in_executor(
            None,
            lambda: self.embedder.encode(texts, normalize_embeddings=True),
        )

        points = []
        for i, doc in enumerate(documents):
            doc_id = doc.get("id", str(uuid.uuid4()))
            payload = {
                "title": doc.get("title", ""),
                "content": doc.get("content", ""),
                "category": doc.get("category", ""),
                "source": doc.get("source", ""),
                "tenant_id": doc.get("tenant_id", "default"),
            }
            points.append(
                qdrant_models.PointStruct(
                    id=doc_id,
                    vector=vectors[i].tolist(),
                    payload=payload,
                )
            )

        self.client.upsert(
            collection_name=self.collection_name,
            points=points,
            wait=True,
        )
        return len(points)

    async def search(
        self,
        query: str,
        top_k: int = 10,
        filter: Optional[Dict] = None,
    ) -> List[Dict[str, Any]]:
        """语义搜索，返回 [{id, score, payload}, ...]"""
        await self.ensure_collection()

        loop = asyncio.get_running_loop()
        query_vector = await loop.run_in_executor(
            None,
            lambda: self.embedder.encode([query], normalize_embeddings=True)[0],
        )

        qdrant_filter = None
        if filter:
            conditions = []
            for key, value in filter.items():
                conditions.append(
                    qdrant_models.FieldCondition(
                        key=key,
                        match=qdrant_models.MatchValue(value=value),
                    )
                )
            if conditions:
                qdrant_filter = qdrant_models.Filter(must=conditions)

        results = self.client.search(
            collection_name=self.collection_name,
            query_vector=query_vector.tolist(),
            limit=top_k,
            query_filter=qdrant_filter,
        )

        return [
            {
                "id": hit.id,
                "score": hit.score,
                "payload": hit.payload,
            }
            for hit in results
        ]

    async def delete_by_filter(self, filter: Dict[str, Any]) -> int:
        """按过滤条件删除，返回删除数"""
        conditions = []
        for key, value in filter.items():
            conditions.append(
                qdrant_models.FieldCondition(
                    key=key,
                    match=qdrant_models.MatchValue(value=value),
                )
            )
        if not conditions:
            return 0

        qdrant_filter = qdrant_models.Filter(must=conditions)
        # 先计数量再删除
        count_result = self.client.count(
            collection_name=self.collection_name,
            count_filter=qdrant_filter,
        )
        count = count_result.count if count_result else 0

        if count > 0:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=qdrant_models.FilterSelector(filter=qdrant_filter),
            )
        return count

    async def get_collection_info(self) -> Dict:
        """获取集合信息"""
        info = self.client.get_collection(self.collection_name)
        return {
            "name": self.collection_name,
            "vectors_count": info.vectors_count if info else 0,
            "points_count": info.points_count if info else 0,
            "status": info.status if info else "unknown",
        }
