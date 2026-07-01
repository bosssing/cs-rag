import sys, os
sys.path.insert(0, 'D:/trae_project/kefu2')
os.chdir('D:/trae_project/kefu2')
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'

from config import settings
from retriever.vector_store import VectorStore

vs = VectorStore()
print(f'loaded: {vs.load()}')
print(f'docs count: {len(vs.documents)}')
print(f'config KB path: {settings.KNOWLEDGE_BASE_PATH}')
print(f'config VS path: {settings.VECTOR_STORE_PATH}')
for d in vs.documents[:3]:
    print(f'  [{d["id"]}] {d["title"]}')
