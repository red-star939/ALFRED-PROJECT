import json
import os
from datetime import datetime
# 방금 만든 벡터 메모리 모듈을 가져옵니다
from modules.vector_memory import QuadHybridMemory

class MemoryManager:
    def __init__(self, base_dir):
        self.base_dir = base_dir
        
        # 1. 단기 기억 (JSON 로그) 설정
        self.log_dir = os.path.join(base_dir, "memory", "logs")
        os.makedirs(self.log_dir, exist_ok=True)
        self.current_log_file = os.path.join(
            self.log_dir, 
            f"{datetime.now().strftime('%Y-%m-%d')}_chat.json"
        )
        
        # 2. 장기 기억 (ChromaDB) 연결
        # 벡터 DB는 한 번 연결하면 계속 유지됩니다.
        try:
            self.vector_db = QuadHybridMemory()
            print("[메모리 매니저] 장기 기억(Vector DB) 시스템 가동됨.")
        except Exception as e:
            print(f"[메모리 오류] 벡터 DB 연결 실패: {e}")
            self.vector_db = None

    def save_turn(self, user_input, model_output):
        """ [저장] 단기 기억(JSON) + 장기 기억(Vector) 동시 저장 """
        
        # A. JSON 저장 (기존 로직)
        entry = {
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "user": user_input,
            "alfred": model_output
        }
        
        history = []
        if os.path.exists(self.current_log_file):
            with open(self.current_log_file, "r", encoding="utf-8") as f:
                try:
                    history = json.load(f)
                except:
                    pass
        
        history.append(entry)
        
        with open(self.current_log_file, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)

        # B. 장기 기억 저장 (Pro 기능)
        # 모든 대화를 저장하면 너무 많으므로, 알프레드의 답변까지 포함해서 문맥 단위로 저장
        if self.vector_db:
            memory_text = f"User: {user_input}\nAlfred: {model_output}"
            # 메타데이터에 날짜를 넣어 나중에 시간별 검색 가능하게 함
            metadata = {"date": datetime.now().strftime("%Y-%m-%d"), "type": "conversation"}
            self.vector_db.save_memory(memory_text, metadata)

    def get_recent_history(self, max_turns=6):
        """ [단기 로드] 최근 대화 흐름 가져오기 (Context Continuity) """
        context_string = ""
        if os.path.exists(self.current_log_file):
            with open(self.current_log_file, "r", encoding="utf-8") as f:
                try:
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
        
        # search_memory 대신 search_hybrid 호출
        results = self.vector_db.search_hybrid(query, k=k)
        
        if not results: return ""
            
        rag_context = "[RELEVANT MEMORIES (Hybrid RAG)]:\n"
        # QuadHybridMemory는 텍스트 리스트만 반환하므로 루프 수정
        for text in results:
            rag_context += f"- {text}\n"
        rag_context += "\n"
        return rag_context