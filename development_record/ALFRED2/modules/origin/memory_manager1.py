import json
import os
from datetime import datetime

class MemoryManager:
    def __init__(self, base_dir):
        # logs 폴더 생성
        self.log_dir = os.path.join(base_dir, "memory", "logs")
        os.makedirs(self.log_dir, exist_ok=True)
        
        # 오늘 날짜 파일명 (예: 2025-12-11_chat.json)
        self.current_log_file = os.path.join(
            self.log_dir, 
            f"{datetime.now().strftime('%Y-%m-%d')}_chat.json"
        )
        
        # 장기 기억(요약본) 저장소
        self.summary_file = os.path.join(base_dir, "memory", "summary_context.txt")

    def save_turn(self, user_input, model_output):
        """ 대화 한 턴을 JSON 파일에 추가 (디스크 저장용) """
        entry = {
            "timestamp": datetime.now().strftime("%H:%M:%S"),
            "user": user_input,
            "alfred": model_output
        }
        
        # 기존 기록 읽기
        history = []
        if os.path.exists(self.current_log_file):
            with open(self.current_log_file, "r", encoding="utf-8") as f:
                try:
                    history = json.load(f)
                except:
                    pass # 파일 깨짐 방지
        
        history.append(entry)
        
        # 다시 쓰기
        with open(self.current_log_file, "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)

    def load_context(self, max_turns=10):
        """ 
        [핵심 압축 로직]
        프롬프트에 넣을 Context를 구성합니다.
        1. 요약된 과거 정보 (Long-term)
        2. 최근 N개의 대화 (Short-term)
        """
        context_string = ""
        
        # 1. 장기 기억(요약) 불러오기
        if os.path.exists(self.summary_file):
            with open(self.summary_file, "r", encoding="utf-8") as f:
                summary = f.read().strip()
                if summary:
                    context_string += f"[PREVIOUS SUMMARY]: {summary}\n\n"

        # 2. 단기 기억(최근 대화) 불러오기
        if os.path.exists(self.current_log_file):
            with open(self.current_log_file, "r", encoding="utf-8") as f:
                try:
                    full_history = json.load(f)
                    # 슬라이딩 윈도우: 최근 max_turns 개수만 자름
                    recent_history = full_history[-max_turns:]
                    
                    for turn in recent_history:
                        context_string += f"User: {turn['user']}\n"
                        context_string += f"Alfred: {turn['alfred']}\n"
                except:
                    pass
                    
        return context_string

    def update_summary(self, new_summary):
        """ 알프레드가 스스로 요약한 내용을 업데이트 """
        with open(self.summary_file, "w", encoding="utf-8") as f:
            f.write(new_summary)