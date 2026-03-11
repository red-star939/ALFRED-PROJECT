import os
import sys
import json
import re
import platform # [NEW] OS 감지를 위한 라이브러리

# === [1. 설정 및 경로] ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPT_DIR = os.path.join(BASE_DIR, "PROMPT")

class AlfredEngine:
    def __init__(self, prompt_dir):
        self.prompt_dir = prompt_dir
        self.templates = {}
        self.identity = ""
        self._load_prompts()
        print(f"[SYSTEM] ALFRED V3.2 Engine Initialized. All Modules Loaded.")

    def _load_prompts(self):
        """디스크에서 모든 프롬프트 파일을 읽어 메모리에 로드합니다."""
        self.identity = self._read_file("00_SYSTEM_CORE/identity.txt")

        # Experts 로드
        self.templates['router'] = self._read_file("01_GATEKEEPER/router.txt")
        self.templates['expert_coder'] = self._read_file("02_EXPERTS/expert_coder.txt")
        self.templates['expert_analyst'] = self._read_file("02_EXPERTS/expert_analyst.txt")
        self.templates['expert_writer'] = self._read_file("02_EXPERTS/expert_writer.txt")
        
        # [NEW] Shell 모듈 로드
        self.templates['expert_shell'] = self._read_file("02_EXPERTS/expert_shell.txt")

    def _read_file(self, relative_path):
        full_path = os.path.join(self.prompt_dir, relative_path)
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            print(f"[WARNING] Prompt file missing: {relative_path}")
            return ""

    def route_intent(self, user_input):
        """사용자 의도 분류"""
        print("\n[ROUTER] Analyzing Intent...")
        user_input_lower = user_input.lower()
        
        # 1. 시스템 관리/터미널 명령어 [NEW]
        if any(keyword in user_input_lower for keyword in ['delete', 'remove', 'install', 'update', 'cmd', 'terminal', 'shell', 'command', 'folder', 'file', 'desktop']):
            return {"category": "SYS_OPS"}
        
        # 2. 코딩
        elif any(keyword in user_input_lower for keyword in ['code', 'python', 'script', 'c++', 'java', 'html', 'css', 'function']):
            return {"category": "CODE_DEV"}
        
        # 3. 논리/분석
        elif any(keyword in user_input_lower for keyword in ['why', 'how', 'explain', 'logic', 'solve', 'analyze']):
            return {"category": "LOGIC_ANALYSIS"}
        
        # 4. 작문
        elif any(keyword in user_input_lower for keyword in ['write', 'draft', 'email', 'blog', 'tweet', 'translate', 'summary']):
            return {"category": "WRITING_TASK"}
            
        else:
            return {"category": "GENERAL_CHAT"}

    def detect_os_info(self):
        """[NEW] 현재 실행 중인 운영체제와 쉘 종류를 감지합니다."""
        system = platform.system()
        if system == "Windows":
            return "Windows 11/10", "powershell"
        elif system == "Linux":
            return "Linux (Bash)", "bash"
        elif system == "Darwin":
            return "macOS (Zsh)", "zsh"
        else:
            return "Unknown OS", "bash"

    def detect_language(self, user_input):
        langs = {'python': 'python', 'c++': 'cpp', 'java': 'java', 'html': 'html'}
        for k, v in langs.items():
            if k in user_input.lower(): return v
        return "python"

    def detect_tone(self, user_input):
        if 'polite' in user_input.lower(): return "Polite & Respectful"
        return "Professional & Clear"

    def compile_prompt(self, user_input):
        intent = self.route_intent(user_input)
        category = intent['category']
        print(f"[ROUTER] Target System: {category}")

        base_template = ""
        target_lang = None
        target_tone = None
        target_os, shell_type = self.detect_os_info() # [NEW] OS 정보 획득

        # 전문가 배정
        if category == "CODE_DEV":
            base_template = self.templates.get('expert_coder', "")
            target_lang = self.detect_language(user_input)
            
        elif category == "LOGIC_ANALYSIS":
            base_template = self.templates.get('expert_analyst', "")
            
        elif category == "WRITING_TASK":
            base_template = self.templates.get('expert_writer', "")
            target_tone = self.detect_tone(user_input)

        elif category == "SYS_OPS": # [NEW] 쉘 전문가 배정
            base_template = self.templates.get('expert_shell', "")
            # Shell 전문가는 target_os와 shell_type이 필요함
            
        else:
            base_template = self.templates.get('expert_writer', "")
            target_tone = "Conversational"

        if not base_template: return "Error: Template missing."

        # 변수 주입 (Injection)
        compiled = base_template.replace("{{IDENTITY_BLOCK}}", self.identity)
        compiled = compiled.replace("{{user_input}}", user_input)

        if target_lang: compiled = compiled.replace("{{target_lang}}", target_lang)
        if target_tone: compiled = compiled.replace("{{target_tone}}", target_tone)
        
        # [NEW] OS 변수 주입
        if category == "SYS_OPS":
            compiled = compiled.replace("{{target_os}}", target_os)
            compiled = compiled.replace("{{shell_type}}", shell_type)

        return compiled

if __name__ == "__main__":
    engine = AlfredEngine(prompt_dir=PROMPT_DIR)

    # TEST CASE 4: 시스템 명령 (파일 삭제)
    input4 = "Delete hi.txt on my Desktop."
    print(f"\n--- TEST CASE 4: {input4} ---")
    
    final_prompt4 = engine.compile_prompt(input4)
    
    # 검증: OS 감지와 경고 태그 확인
    if "powershell" in final_prompt4 or "bash" in final_prompt4:
        print("[PASS] Shell Template Loaded & OS Detected.")
        if "<warning>" in final_prompt4:
             print("[PASS] Safety Protocol Active (Warning tag found).")
             
             # 미리보기 출력
             start_idx = final_prompt4.find("<thinking_protocol>")
             print("\n[PREVIEW]:\n" + final_prompt4[start_idx:start_idx+400] + "...")
             
             # 변수 주입 확인
             print("\n[VARS CHECK]:")
             if "Windows" in final_prompt4: print("- OS: Windows Detected")
             if "powershell" in final_prompt4: print("- Shell: PowerShell Selected")
    else:
        print("[FAIL] Shell Template Malformed.")