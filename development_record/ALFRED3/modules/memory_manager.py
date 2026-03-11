import json
import os
import sys
from datetime import datetime

# 상위 폴더를 path에 추가하여 모듈 간 import 오류 방지
current_dir = os.path.dirname(os.path.abspath(__file__))
parent_dir = os.path.dirname(current_dir)
sys.path.append(parent_dir)

try:
    from modules.vector_memory import QuadHybridMemory
except ImportError:
    # 만약 위 방식으로 안 되면 상대 경로 시도
    try:
        from vector_memory import QuadHybridMemory
    except:
        print("[메모리 매니저] 경고: vector_memory 모듈을 찾을 수 없습니다.")
        QuadHybridMemory = None

class MemoryManager:
    def __init__(self, base_dir=None):
        # base_dir이 없으면 현재 파일 기준으로 상위 폴더(프로젝트 루트)를 설정
        if base_dir is None:
            self.base_dir = parent_dir
        else:
            self.base_dir = base_dir
        
        # 1. 단기 기억 (JSON 로그) 설정
        self.log_dir = os.path.join(self.base_dir, "memory", "logs")
        os.makedirs(self.log_dir, exist_ok=True)
        self.current_log_file = os.path.join(
            self.log_dir, 
            f"{datetime.now().strftime('%Y-%m-%d')}_chat.json"
        )
        
        # 2. 장기 기억 (ChromaDB) 연결
        self.vector_db = None
        if QuadHybridMemory:
            try:
                self.vector_db = QuadHybridMemory()
                print("[메모리 매니저] 장기 기억(Vector DB) 시스템 연결 성공.")
            except Exception as e:
                print(f"[메모리 오류] 벡터 DB 초기화 실패: {e}")

    def save_turn(self, user_input, model_output):
        """ [저장] 단기 기억(JSON) + 장기 기억(Vector) 동시 저장 """
        
        # A. JSON 저장
        entry = {
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "user": user_input,
            "alfred": model_output
        }
        
        history = []
        if os.path.exists(self.current_log_file):
            try:
                with open(self.current_log_file, "r", encoding="utf-8") as f:
                    history = json.load(f)
            except:
                pass
        
        history.append(entry)
        
        with open(self.current_log_file, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)

        # B. 장기 기억 저장 (RAG)
        if self.vector_db:
            # 검색 품질을 위해 "질문 + 답변" 쌍으로 저장
            memory_text = f"User: {user_input}\nAlfred: {model_output}"
            metadata = {
                "date": datetime.now().strftime("%Y-%m-%d"), 
                "type": "conversation"
            }
            self.vector_db.save_memory(memory_text, metadata)

    def get_recent_history(self, max_turns=6):
        """ [단기 로드] 최근 대화 흐름 가져오기 """
        context_string = ""
        if os.path.exists(self.current_log_file):
            try:
                with open(self.current_log_file, "r", encoding="utf-8") as f:
                    full_history = json.load(f)
                    recent_history = full_history[-max_turns:]
                    for turn in recent_history:
                        context_string += f"User: {turn['user']}\nAlfred: {turn['alfred']}\n"
            except:
                pass
        return context_string

    def search_long_term_memory(self, query, k=3):
        """ [장기 로드] 질문과 관련된 과거 기억 검색 (RAG) """
        if not self.vector_db: return ""
        
        try:
            results = self.vector_db.search_hybrid(query, k=k)
            if not results: return ""
                
            # 프롬프트 주입용 포맷팅
            rag_context = "\n[RELEVANT MEMORY LOGS]:\n"
            for i, text in enumerate(results):
                rag_context += f"({i+1}) {text}\n"
            rag_context += "------------------------------------------------\n"
            return rag_context
        except Exception as e:
            print(f"[검색 오류] RAG 검색 중 에러: {e}")
            return ""

if __name__ == "__main__":
    # 테스트
    manager = MemoryManager()
    print("메모리 매니저 초기화 테스트 완료.")