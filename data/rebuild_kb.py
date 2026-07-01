import os, json, time, sys, pickle, numpy as np, faiss

os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'

sys.path.insert(0, 'D:/trae_project/kefu2')
os.chdir('D:/trae_project/kefu2')

# Load model
print("Loading model...", flush=True)
start = time.time()
from sentence_transformers import SentenceTransformer
model = SentenceTransformer('BAAI/bge-large-zh-v1.5')
print(f"Model loaded: {time.time()-start:.1f}s", flush=True)

# Load knowledge base
kb_path = 'data/knowledge_base'
docs = []
for fn in sorted(os.listdir(kb_path)):
    if fn.endswith('.json'):
        with open(os.path.join(kb_path, fn), 'r', encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, list):
                docs.extend(data)

print(f"Documents: {len(docs)}", flush=True)
for d in docs:
    print(f"  [{d['id']}] {d['title']} [{d['category']}]", flush=True)

# Encode
print("Encoding...", flush=True)
start = time.time()
texts = [d['content'] for d in docs]
embeddings = model.encode(texts, normalize_embeddings=True, batch_size=32, show_progress_bar=False)
embeddings = embeddings.astype('float32')
print(f"Encoded: {time.time()-start:.1f}s, shape={embeddings.shape}", flush=True)

# Build index
dim = embeddings.shape[1]
index = faiss.IndexFlatIP(dim)
index.add(embeddings)
print(f"FAISS index built, total={index.ntotal}", flush=True)

# Save
save_path = 'data/vector_store'
os.makedirs(save_path, exist_ok=True)
faiss_path = os.path.join(save_path, 'index.faiss')
faiss.write_index(index, faiss_path)
print(f"Saved {faiss_path} ({os.path.getsize(faiss_path)} bytes)", flush=True)

metadata = {
    'documents': docs,
    'version': '1.0',
    'created_at': time.strftime('%Y-%m-%dT%H:%M:%S'),
    'embedding_model': 'BAAI/bge-large-zh-v1.5',
    'dimension': dim
}
meta_path = os.path.join(save_path, 'metadata.pkl')
with open(meta_path, 'wb') as f:
    pickle.dump(metadata, f)

print(f"DONE! {len(docs)} docs indexed.", flush=True)
