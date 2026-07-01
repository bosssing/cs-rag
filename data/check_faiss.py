import faiss, os
os.chdir('D:/trae_project/kefu2')
index = faiss.read_index('data/vector_store/index.faiss')
print(f'FAISS index total: {index.ntotal}')
print(f'Dimension: {index.d}')
