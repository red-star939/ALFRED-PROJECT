import os
import chromadb
from chromadb.utils import embedding_functions
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

# ==========================================
# [설정] 경로 및 모델 (주인님 환경)
# ==========================================
CUSTOM_DB_PATH = r"C:\Users\USER\Desktop\ALF\DB"
os.environ['HF_HOME'] = CUSTOM_DB_PATH  # 모델 로드 전 경로 강제

# 라이브러리 로드
from FlagEmbedding import BGEM3FlagModel

class LocalBGEEmbeddingFunction(EmbeddingFunction):
    """
    [Pro 기술] ChromaDB의 기본 모델을 대체하는 커스텀 임베딩 함수
    우리가 다운로드한 'bge-m3'를 사용하여 텍스트를 숫자로 변환합니다.
    """
    def __init__(self):
        print("[메모리] BGE-M3 모델을 메모리에 로드 중... (초기화)")
        # use_fp16=True로 설정하여 속도와 메모리 최적화
        self.model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=True)

    def __call__(self, input: Documents) -> Embeddings:
        # 문장 리스트를 받아서 벡터 리스트로 반환
        embeddings = self.model.encode(input, batch_size=12, max_length=8192)['dense_vecs']
        return embeddings.tolist()

class VectorMemory:
    def __init__(self):
        # 1. DB 저장소 경로 설정 (ALF/DB/chroma_storage)
        self.persist_path = os.path.join(CUSTOM_DB_PATH, "chroma_storage")
        
        # 2. 임베딩 함수 연결
        self.embedding_fn = LocalBGEEmbeddingFunction()
        
        # 3. ChromaDB 클라이언트 연결
        self.client = chromadb.PersistentClient(path=self.persist_path)
        
        # 4. 컬렉션(테이블) 생성 또는 가져오기
        self.collection = self.client.get_or_create_collection(
            name="alfred_memory",
            embedding_function=self.embedding_fn,
            metadata={"hnsw:space": "cosine"} # 코사인 유사도 사용
        )
        print(f"[메모리] ChromaDB 연결 완료: {self.persist_path}")

    def save_memory(self, text: str, metadata: dict):
        """ 기억 저장 (Save) """
        # ID 생성 (타임스탬프 기반)
        import time
        doc_id = f"mem_{int(time.time()*1000)}"
        
        self.collection.add(
            documents=[text],
            metadatas=[metadata],
            ids=[doc_id]
        )
        # print(f"   -> 기억 저장됨: {doc_id}")

    def search_memory(self, query: str, n_results=3):
        """ 기억 검색 (Retrieve) """
        results = self.collection.query(
            query_texts=[query],
            n_results=n_results
        )
        
        # 검색 결과 정제하여 반환
        found_texts = results['documents'][0]
        found_metas = results['metadatas'][0]
        return list(zip(found_texts, found_metas))

# 테스트 실행용
if __name__ == "__main__":
    vm = VectorMemory()
    
    # 1. 기억 주입 테스트
    vm.save_memory("홍 주인님은 파이썬 코딩을 좋아하신다.", {"role": "user", "type": "profile"})
    vm.save_memory("알프레드는 배트 컴퓨터 기반의 AI 비서다.", {"role": "assistant", "type": "profile"})
    
    # 2. 기억 검색 테스트
    print("\n[검색 테스트] 질문: '주인님의 취미가 뭐야?'")
    retrieved = vm.search_memory("주인님의 취미가 뭐야?")
    
    for text, meta in retrieved:
        print(f"   -> 검색된 기억: {text} (메타: {meta})")