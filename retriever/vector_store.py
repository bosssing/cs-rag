import os
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.environ['HF_HUB_DISABLE_PROGRESS_BARS'] = '1'
os.environ['HF_HUB_DISABLE_TELEMETRY'] = '1'

import pickle
import numpy as np
import faiss
from typing import List, Dict, Any, Tuple
from sentence_transformers import SentenceTransformer
from datetime import datetime
import json

from config import settings


class VectorStore:
    def __init__(self):
        self.embedding_model = SentenceTransformer(settings.EMBEDDING_MODEL_NAME)
        self.dimension = settings.VECTOR_DIMENSION
        self.index = None
        self.documents = []
        self.version = "1.0"
        self.created_at = datetime.now().isoformat()
        self._ensure_dirs()

    def _ensure_dirs(self):
        os.makedirs(settings.VECTOR_STORE_PATH, exist_ok=True)
        os.makedirs(settings.KNOWLEDGE_BASE_PATH, exist_ok=True)

    def encode_text(self, text: str) -> np.ndarray:
        embedding = self.embedding_model.encode(text, normalize_embeddings=True)
        return embedding.astype('float32')

    def encode_batch(self, texts: List[str]) -> np.ndarray:
        embeddings = self.embedding_model.encode(texts, normalize_embeddings=True, batch_size=32)
        return embeddings.astype('float32')

    def build_index(self, documents: List[Dict[str, Any]]):
        self.documents = documents
        texts = [doc['content'] for doc in documents]
        
        embeddings = self.encode_batch(texts)
        
        self.index = faiss.IndexFlatIP(self.dimension)
        self.index.add(embeddings)
        
        self.created_at = datetime.now().isoformat()
        return len(documents)

    def add_documents(self, documents: List[Dict[str, Any]]):
        if self.index is None:
            return self.build_index(documents)
        
        texts = [doc['content'] for doc in documents]
        embeddings = self.encode_batch(texts)
        
        self.index.add(embeddings)
        self.documents.extend(documents)
        return len(documents)

    def search(self, query: str, top_k: int = 10) -> List[Tuple[Dict[str, Any], float]]:
        if self.index is None or len(self.documents) == 0:
            return []
        
        query_embedding = self.encode_text(query).reshape(1, -1)
        
        distances, indices = self.index.search(query_embedding, min(top_k, len(self.documents)))
        
        results = []
        for idx, distance in zip(indices[0], distances[0]):
            if idx < len(self.documents):
                results.append((self.documents[idx], float(distance)))
        
        return results

    def save(self, path: str = None):
        save_path = path or settings.VECTOR_STORE_PATH
        os.makedirs(save_path, exist_ok=True)
        
        if self.index:
            faiss.write_index(self.index, os.path.join(save_path, "index.faiss"))
        
        metadata = {
            "documents": self.documents,
            "version": self.version,
            "created_at": self.created_at,
            "embedding_model": settings.EMBEDDING_MODEL_NAME,
            "dimension": self.dimension
        }
        
        with open(os.path.join(save_path, "metadata.pkl"), "wb") as f:
            pickle.dump(metadata, f)

    def load(self, path: str = None):
        load_path = path or settings.VECTOR_STORE_PATH
        
        index_path = os.path.join(load_path, "index.faiss")
        metadata_path = os.path.join(load_path, "metadata.pkl")
        
        if os.path.exists(index_path) and os.path.exists(metadata_path):
            self.index = faiss.read_index(index_path)
            
            with open(metadata_path, "rb") as f:
                metadata = pickle.load(f)
            
            self.documents = metadata["documents"]
            self.version = metadata["version"]
            self.created_at = metadata["created_at"]
            return True
        return False

    def load_knowledge_base(self, directory: str = None):
        kb_path = directory or settings.KNOWLEDGE_BASE_PATH
        documents = []
        
        if os.path.exists(kb_path):
            for filename in os.listdir(kb_path):
                if filename.endswith(".json"):
                    file_path = os.path.join(kb_path, filename)
                    try:
                        with open(file_path, "r", encoding="utf-8") as f:
                            data = json.load(f)
                            if isinstance(data, list):
                                documents.extend(data)
                            elif isinstance(data, dict):
                                documents.append(data)
                    except Exception as e:
                        print(f"Error loading {filename}: {e}")
        
        if documents:
            self.build_index(documents)
        return len(documents)
