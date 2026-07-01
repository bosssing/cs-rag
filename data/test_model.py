import os, sys, time
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'
os.chdir('D:/trae_project/kefu2')
sys.path.insert(0, 'D:/trae_project/kefu2')

print("step1: import sentence_transformers")
start = time.time()
from sentence_transformers import SentenceTransformer
print(f"step1 done: {time.time()-start:.1f}s")

print("step2: load model")
start = time.time()
model = SentenceTransformer('BAAI/bge-large-zh-v1.5')
print(f"step2 done: {time.time()-start:.1f}s")

print("step3: encode")
start = time.time()
emb = model.encode('测试')
print(f"step3 done: {time.time()-start:.1f}s, dim={emb.shape}")
