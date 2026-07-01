import os, sys
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.chdir('D:/trae_project/kefu2')
sys.path.insert(0, 'D:/trae_project/kefu2')

print("Starting...")
from config import settings
from retriever.vector_store import VectorStore

vs = VectorStore()
print("Loading...")
ok = vs.load()
print(f"Load OK: {ok}, docs: {len(vs.documents)}")
print(f"First doc: [{vs.documents[0]['id']}] {vs.documents[0]['title']}")
print(f"Last doc: [{vs.documents[-1]['id']}] {vs.documents[-1]['title']}")
print(f"Config KB: {settings.KNOWLEDGE_BASE_PATH}")
print(f"Config VS: {settings.VECTOR_STORE_PATH}")
print(f"Current dir: {os.getcwd()}")
