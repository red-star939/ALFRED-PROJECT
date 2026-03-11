import os
import numpy as np
import faiss
import chromadb
from rank_bm25 import BM25Okapi
from chromadb.utils import embedding_functions

# 1. 현재 파일(vector_memory.py)의 위치를 구합니다. (예: .../ALFRED/modules)
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

# 2. 상위 폴더(프로젝트 루트)로 이동합니다. (예: .../ALFRED)
PROJECT_ROOT = os.path.dirname(CURRENT_DIR)

# 3. DB 폴더 경로를 생성합니다. (예: .../ALFRED/DB)
CUSTOM_DB_PATH = os.path.join(PROJECT_ROOT, "DB")

# 4. 폴더가 없으면 자동으로 생성합니다.
if not os.path.exists(CUSTOM_DB_PATH):
    os.makedirs(CUSTOM_DB_PATH)
    print(f"[시스템] DB 폴더를 새로 생성했습니다: {CUSTOM_DB_PATH}")

# HuggingFace 캐시 경로도 이곳으로 설정하여 관리를 용이하게 합니다.
os.environ['HF_HOME'] = os.path.join(CUSTOM_DB_PATH, "hf_cache")

# 임포트 (경로 설정 후 실행)
from FlagEmbedding import BGEM3FlagModel

class QuadHybridMemory:
    def __init__(self):
        print(f"[시스템] 메모리 경로 설정 완료: {CUSTOM_DB_PATH}")
        print("[시스템] 하이브리드 메모리 아키텍처(Chroma+FAISS+BM25+BGE) 초기화 중...")
        
        # 1. BGE-M3 모델 로드 (공통 두뇌)
        # use_fp16=True로 설정하여 VRAM 절약 및 속도 향상
        self.model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=True)
        
        # 2. ChromaDB 연결 (영구 저장소)
        self.chroma_path = os.path.join(CUSTOM_DB_PATH, "chroma_storage")
        self.chroma_client = chromadb.PersistentClient(path=self.chroma_path)
        self.collection = self.chroma_client.get_or_create_collection(name="alfred_full_memory")
        
        # 3. FAISS 인덱스 초기화 (L1 캐시 - RAM)
        # 1024차원 (BGE-M3 dense vector size)
        self.dimension = 1024 
        self.faiss_index = faiss.IndexFlatL2(self.dimension)
        self.faiss_docs = [] # FAISS 인덱스와 매칭되는 텍스트 저장소
        
        # 4. BM25 엔진 초기화 (키워드 검색)
        self.bm25 = None
        self.bm25_corpus = []
        
        # [중요] 시작 시 ChromaDB에 있는 과거 기억을 FAISS와 BM25로 로드 (동기화)
        self._sync_memory_structures()

    def _sync_memory_structures(self):
        """ 디스크(Chroma)에 있는 기억을 RAM(FAISS/BM25)으로 올려서 준비시킴 """
        try:
            existing_data = self.collection.get()
            if existing_data['documents']:
                print(f"[동기화] 과거 기억 {len(existing_data['documents'])}개를 RAM으로 로드합니다.")
                
                # FAISS 동기화
                embeddings = self.model.encode(existing_data['documents'], batch_size=12, max_length=8192)['dense_vecs']
                self.faiss_index.add(embeddings)
                self.faiss_docs = existing_data['documents']
                
                # BM25 동기화
                tokenized_corpus = [doc.split(" ") for doc in existing_data['documents']]
                self.bm25 = BM25Okapi(tokenized_corpus)
                self.bm25_corpus = existing_data['documents']
            else:
                print("[초기화] 저장된 기억이 없습니다. 새로운 기억 저장소를 시작합니다.")
        except Exception as e:
            print(f"[경고] 메모리 동기화 중 오류 발생 (초기화 진행): {e}")

    def save_memory(self, text: str, metadata: dict):
        """ [저장] 3곳(Chroma, FAISS, BM25)에 동시 저장 """
        import time
        doc_id = f"mem_{int(time.time()*1000)}"
        
        # 1. 벡터 생성
        vec = self.model.encode([text])['dense_vecs']
        
        # 2. ChromaDB 저장 (Disk)
        self.collection.add(
            documents=[text],
            embeddings=vec.tolist(),
            metadatas=[metadata],
            ids=[doc_id]
        )
        
        # 3. FAISS 추가 (RAM)
        self.faiss_index.add(vec)
        self.faiss_docs.append(text)
        
        # 4. BM25 업데이트 (RAM)
        # BM25는 실시간 추가가 어려우므로 리스트에만 넣고 검색 시 재구성하거나
        # 성능을 위해 주기적으로 리빌딩. 여기서는 리스트에만 추가하고 다음 재기동시 반영.
        # (실시간성을 위해 여기서는 약식으로 처리합니다)
        self.bm25_corpus.append(text)
        # 실시간 BM25 리빌딩은 비용이 크므로, 
        # 간단하게는 검색 직전에 현재 세션 데이터를 포함하거나 합니다.
        # 여기서는 완벽을 위해 매번 리빌딩 (데이터가 적을 땐 괜찮음)
        tokenized_corpus = [doc.split(" ") for doc in self.bm25_corpus]
        self.bm25 = BM25Okapi(tokenized_corpus)

    def search_hybrid(self, query: str, k=3):
        """ [검색] RRF 알고리즘을 사용한 하이브리드 검색 """
        if not self.bm25_corpus: return []

        # A. 벡터 검색 (Chroma + FAISS) -> 여기선 속도를 위해 FAISS 우선 사용
        query_vec = self.model.encode([query])['dense_vecs']
        # D: 거리, I: 인덱스
        D, I = self.faiss_index.search(query_vec, k)
        
        vector_results = []
        for idx in I[0]:
            if idx < len(self.faiss_docs) and idx >= 0:
                vector_results.append(self.faiss_docs[idx])

        # B. 키워드 검색 (BM25)
        keyword_results = self.bm25.get_top_n(query.split(" "), self.bm25_corpus, n=k)
        
        # C. RRF (Reciprocal Rank Fusion) - 순위 합산
        # 두 결과의 순위를 섞어서 최종 순위를 매김
        final_results = self._rrf_fusion(vector_results, keyword_results)
        
        return final_results[:k]

    def _rrf_fusion(self, list_a, list_b):
        """ 순위 기반 융합 알고리즘 """
        scores = {}
        
        # 벡터 결과 점수 매기기 (순위가 높을수록 점수 높음)
        for rank, doc in enumerate(list_a):
            if doc not in scores: scores[doc] = 0
            scores[doc] += 1 / (rank + 60)
            
        # 키워드 결과 점수 매기기
        for rank, doc in enumerate(list_b):
            if doc not in scores: scores[doc] = 0
            scores[doc] += 1 / (rank + 60)
            
        # 점수순 정렬
        sorted_docs = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        return [doc for doc, score in sorted_docs]

# 테스트용
if __name__ == "__main__":
    mem = QuadHybridMemory()
    mem.save_memory("홍 주인님은 RTX 4050 노트북을 사용한다.", {"tag": "hardware"})
    mem.save_memory("알프레드는 하이브리드 메모리 시스템이다.", {"tag": "info"})
    
    print("\n[하이브리드 검색 테스트]")
    print(f"질문: '주인님 그래픽카드가 뭐야?'")
    # '그래픽카드'라는 단어는 없지만 벡터가 찾고, '주인님'은 BM25가 찾아서 합침
    results = mem.search_hybrid("주인님 그래픽카드가 뭐야?")
    for r in results:
        print(f" -> {r}")