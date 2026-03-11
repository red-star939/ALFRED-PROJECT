import os
import sys
import glob
from langchain_community.document_loaders import TextLoader, PyPDFLoader, UnstructuredMarkdownLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma

# === [설정] ===
# ingest_ultimate3.py가 데이터를 저장하는 경로
KNOWLEDGE_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "batcomputer_knowledge")
# 알프레드의 뇌(DB) 경로 (상위 폴더의 DB를 참조하도록 설정)
# 구조: ALFRED/knowledge/train_memory.py -> ALFRED/DB
DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "DB")

def get_all_files(root_dir):
    """지정된 디렉토리 하위의 모든 지원 가능한 파일을 찾습니다."""
    target_files = []
    extensions = ['*.txt', '*.pdf', '*.md']
    
    if not os.path.exists(root_dir):
        print(f"[SYSTEM] Knowledge base not found: {root_dir}")
        print("Run 'ingest_ultimate3.py' first to gather data.")
        return []

    for ext in extensions:
        # **/*.txt 처럼 하위 폴더까지 재귀적으로 검색
        target_files.extend(glob.glob(os.path.join(root_dir, "**", ext), recursive=True))
    
    return target_files

def train_brain():
    print("================================================================")
    print("          BATCOMPUTER NEURAL TRAINER (VECTORIZING)              ")
    print("================================================================")
    print(f" [SOURCE] Reading from: {KNOWLEDGE_ROOT}")
    print(f" [TARGET] Saving to   : {DB_DIR}")

    # 1. 파일 수집
    files = get_all_files(KNOWLEDGE_ROOT)
    if not files:
        print("[WARNING] No files found. Run the gatherer script first.")
        return

    print(f" [SYSTEM] Found {len(files)} documents to ingest.")

    documents = []
    for file_path in files:
        try:
            ext = file_path.split('.')[-1].lower()
            if ext == 'txt':
                loader = TextLoader(file_path, encoding='utf-8')
            elif ext == 'pdf':
                loader = PyPDFLoader(file_path)
            elif ext == 'md':
                loader = UnstructuredMarkdownLoader(file_path)
            else:
                continue
                
            documents.extend(loader.load())
            print(f"   -> Loaded: {os.path.basename(file_path)}")
        except Exception as e:
            print(f"   [!] Failed to load {os.path.basename(file_path)}: {e}")

    if not documents:
        print("[SYSTEM] No valid content extracted.")
        return

    # 2. 청킹 (Chunking)
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=200
    )
    docs = text_splitter.split_documents(documents)
    print(f" [PROCESS] Split into {len(docs)} neural chunks.")

    # 3. 임베딩 (Embedding)
    print(" [SYSTEM] Loading Embedding Model (BGE-M3)...")
    embedding_model = HuggingFaceEmbeddings(
        model_name="BAAI/bge-m3",
        model_kwargs={'device': 'cpu'}, # GPU 있으면 'cuda'
        encode_kwargs={'normalize_embeddings': True}
    )

    # 4. 벡터 DB 저장
    print(" [SYSTEM] Injecting data into ChromaDB...")
    vectordb = Chroma.from_documents(
        documents=docs,
        embedding=embedding_model,
        persist_directory=DB_DIR,
        collection_name="alfred_memory"
    )
    
    print(f" [SUCCESS] Brain Updated. Alfred is now smarter.")

if __name__ == "__main__":
    train_brain()