import os, sys
os.environ['HF_HUB_OFFLINE'] = '1'  
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.chdir('D:/trae_project/kefu2')
sys.path.insert(0, 'D:/trae_project/kefu2')

from config import settings
print(f"Threshold: {settings.RETRIEVAL_SCORE_THRESHOLD}")

from retriever.vector_store import VectorStore
from retriever.reranker import Reranker
from retriever.hybrid_retriever import HybridRetrieverV2

vs = VectorStore()
vs.load()
print(f"Loaded: {len(vs.documents)} docs")

reranker = Reranker()
hr = HybridRetrieverV2(vs, reranker)

queries = ["你们有哪些产品", "怎么联系你们"]
for q in queries:
    # semantic search
    sem = vs.search(q, top_k=10)
    print(f"\n[{q}] semantic top3:")
    for doc, score in sem[:3]:
        print(f"  score={score:.4f} [{doc['id']}] {doc['title']}")
    
    # hybrid rerank
    docs = hr.keyword_search(q, top_k=10)
    print(f"keyword top3:")
    for doc, score in docs[:3]:
        print(f"  score={score:.4f} [{doc['id']}] {doc['title']}")
