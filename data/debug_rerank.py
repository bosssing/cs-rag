import os, sys
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.chdir('D:/trae_project/kefu2')
sys.path.insert(0, 'D:/trae_project/kefu2')

from retriever.vector_store import VectorStore
from retriever.reranker import Reranker
from config import settings

print(f"Threshold: {settings.RETRIEVAL_SCORE_THRESHOLD}")

vs = VectorStore()
vs.load()
reranker = Reranker()

queries = ["你们有哪些产品", "怎么联系你们"]
for q in queries:
    sem = vs.search(q, top_k=10)
    kw = []  # skip keyword for simplicity
    docs = reranker.hybrid_rerank(q, sem, kw, top_k=5)
    print(f"\n[{q}] final docs: {len(docs)}")
    for d in docs:
        print(f"  [{d['id']}] {d['title']}")

    # Also get raw reranker scores
    sem_docs = [d for d, _ in sem[:10]]
    pairs = [(q, d['content']) for d in sem_docs]
    raw_scores = reranker.reranker.compute_score(pairs)
    if isinstance(raw_scores, float):
        raw_scores = [raw_scores]
    print(f"  Raw reranker scores: {[round(s,2) for s in raw_scores]}")
