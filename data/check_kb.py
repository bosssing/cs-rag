import pickle, os, sys
sys.path.insert(0, 'D:/trae_project/kefu2')
os.chdir('D:/trae_project/kefu2')
os.environ['HF_HUB_OFFLINE'] = '1'
os.environ['TRANSFORMERS_OFFLINE'] = '1'

with open('data/vector_store/metadata.pkl', 'rb') as f:
    meta = pickle.load(f)
print(f'Documents in metadata: {len(meta["documents"])}')
for d in meta['documents'][:3]:
    print(f'  [{d["id"]}] {d["title"]}')
for d in meta['documents'][-3:]:
    print(f'  [{d["id"]}] {d["title"]}')
print(f'Version: {meta.get("version")}')
print(f'Created: {meta.get("created_at")}')
