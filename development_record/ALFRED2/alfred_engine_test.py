import os
import sys
import json
import re

# llama_cpp는 실제 구동 파일(alfred_main.py)에서 필요하지만, 
# 테스트 단계에서는 없어도 되므로 에러 방지를 위해 주석 처리하거나 
# 실제 환경이면 그대로 두셔도 됩니다.
# from llama_cpp import Llama 

# === [1. 설정 및 경로] ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "model", "gemma-2-9b-it-Q4_K_M.gguf")
PROMPT_DIR = os.path.join(BASE_DIR, "PROMPT")

class AlfredEngine:
    def __init__(self, prompt_dir):
        self.prompt_dir = prompt_dir
        self.templates = {}
        self.identity = ""
        self._load_prompts()
        print(f"[SYSTEM] ALFRED V3.1 Engine Initialized. Writer Module Loaded.")

    def _load_prompts(self):
        """
        디스크에서 모든 프롬프트 파일을 읽어 메모리에 로드합니다.
        """
        # 1. Identity (System Core) 로드
        self.identity = self._read_file("00_SYSTEM_CORE/identity.txt")

        # 2. Router & Experts 로드
        self.templates['router'] = self._read_file("01_GATEKEEPER/router.txt")
        self.templates['expert_coder'] = self._read_file("02_EXPERTS/expert_coder.txt")
        self.templates['expert_analyst'] = self._read_file("02_EXPERTS/expert_analyst.txt")
        
        # [FIX] Writer 모듈 로드 추가 (이게 없으면 에러 납니다)
        self.templates['expert_writer'] = self._read_file("02_EXPERTS/expert_writer.txt")

    def _read_file(self, relative_path):
        full_path = os.path.join(self.prompt_dir, relative_path)
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            print(f"[WARNING] Prompt file missing: {relative_path}")
            return ""

    def route_intent(self, user_input):
        print("\n[ROUTER] Analyzing Intent...")
        user_input_lower = user_input.lower()
        
        # [라우팅 로직 확장]
        if any(keyword in user_input_lower for keyword in ['code', 'python', 'script', 'c++', 'java', 'html', 'css']):
            return {"category": "CODE_DEV", "reason": "Coding keyword detected", "complexity": "MEDIUM"}
        
        elif any(keyword in user_input_lower for keyword in ['why', 'how', 'explain', 'logic', 'solve', 'analyze']):
            return {"category": "LOGIC_ANALYSIS", "reason": "Logic keyword detected", "complexity": "HIGH"}
        
        # [FIX] 작문 관련 키워드 추가
        elif any(keyword in user_input_lower for keyword in ['write', 'draft', 'email', 'blog', 'tweet', 'translate', 'summary', 'compose']):
            return {"category": "WRITING_TASK", "reason": "Writing keyword detected", "complexity": "LOW"}
            
        else:
            return {"category": "GENERAL_CHAT", "reason": "Default fallback", "complexity": "LOW"}

    def detect_language(self, user_input):
        langs = {'python': 'python', 'c++': 'cpp', 'cpp': 'cpp', 'java': 'java', 'javascript': 'javascript', 'html': 'html'}
        for k, v in langs.items():
            if k in user_input.lower():
                return v
        return "python" # 기본값

    def detect_tone(self, user_input):
        """사용자 입력에서 톤앤매너를 감지합니다."""
        tones = {
            'funny': 'Humorous & Witty',
            'witty': 'Humorous & Witty',
            'polite': 'Polite & Respectful',
            'formal': 'Formal & Professional',
            'aggressive': 'Critical & Direct',
            'academic': 'Academic & Scholarly'
        }
        for k, v in tones.items():
            if k in user_input.lower():
                return v
        return "Professional & Clear" # 기본값

    def compile_prompt(self, user_input):
        intent = self.route_intent(user_input)
        category = intent['category']
        print(f"[ROUTER] Target System: {category}")

        base_template = ""
        target_lang = None
        target_tone = None

        # 전문가 배정 로직
        if category == "CODE_DEV":
            base_template = self.templates.get('expert_coder', "")
            target_lang = self.detect_language(user_input)
            
        elif category == "LOGIC_ANALYSIS":
            base_template = self.templates.get('expert_analyst', "")
            
        elif category == "WRITING_TASK": # 작문 전문가 배정
            base_template = self.templates.get('expert_writer', "")
            target_tone = self.detect_tone(user_input)
            
        else:
            print("[SYSTEM] Fallback to Writer for General Chat.")
            # 일반 대화도 Writer 템플릿을 빌려 쓰되 톤을 대화체로 설정
            base_template = self.templates.get('expert_writer', "")
            target_tone = "Conversational & Helpful"

        # 변수 주입 (Injection)
        if not base_template: 
            return "[CRITICAL ERROR] Template not found for category."

        compiled = base_template.replace("{{IDENTITY_BLOCK}}", self.identity)
        compiled = compiled.replace("{{user_input}}", user_input)

        if target_lang:
            compiled = compiled.replace("{{target_lang}}", target_lang)
        if target_tone:
            compiled = compiled.replace("{{target_tone}}", target_tone)

        return compiled

# [TEST RUNNER]
if __name__ == "__main__":
    # 엔진 시동
    engine = AlfredEngine(prompt_dir=PROMPT_DIR)

    # 테스트 케이스 1: 코딩 요청
    input1 = "Create a Python script to parse PDF files."
    print(f"\n--- TEST CASE 1: {input1} ---")
    final_prompt1 = engine.compile_prompt(input1)
    if "python" in final_prompt1 and "<thinking>" in final_prompt1:
         print("[PASS] Coder Template Loaded correctly.")
    else:
         print("[FAIL] Coder Template Malformed.")

    # 테스트 케이스 2: 논리 요청
    input2 = "Explain the logic of Fermi Paradox using probability."
    print(f"\n--- TEST CASE 2: {input2} ---")
    final_prompt2 = engine.compile_prompt(input2)
    if "Hypothesis" in final_prompt2:
        print("[PASS] Analyst Template Loaded correctly.")
    else:
        print("[FAIL] Analyst Template Malformed.")

    # TEST CASE 3: 작문 테스트
    input3 = "Write a polite email to my professor asking for a deadline extension."
    print(f"\n--- TEST CASE 3: {input3} ---")
    
    final_prompt3 = engine.compile_prompt(input3)
    
    # 결과 검증
    if "Polite & Respectful" in final_prompt3:
         print("[PASS] Writer Template Loaded & Tone Injected correctly.")
         # 실제 내용 미리보기
         start_idx = final_prompt3.find("<thinking_protocol>")
         print("\n[PREVIEW]:\n" + final_prompt3[start_idx:start_idx+300] + "...")
    else:
         print("[FAIL] Writer Template or Tone Injection Failed.")