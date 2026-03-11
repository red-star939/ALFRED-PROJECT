import os
import sys
import json
import re
import platform

# === [1. 설정 및 경로] ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPT_DIR = os.path.join(BASE_DIR, "PROMPT")

class AlfredEngine:
    def __init__(self, prompt_dir):
        self.prompt_dir = prompt_dir
        self.templates = {}
        self.identity = ""
        self._load_prompts()
        print(f"[SYSTEM] ALFRED V3.7 Engine Integrated. Strategy: JSON Force-Start.")

    def _load_prompts(self):
        """디스크에서 모든 프롬프트 파일을 읽어 메모리에 로드합니다."""
        self.identity = self._read_file("00_SYSTEM_CORE/identity.txt")
        self.templates['router'] = self._read_file("01_GATEKEEPER/router.txt")
        self.templates['expert_coder'] = self._read_file("02_EXPERTS/expert_coder.txt")
        self.templates['expert_analyst'] = self._read_file("02_EXPERTS/expert_analyst.txt")
        self.templates['expert_writer'] = self._read_file("02_EXPERTS/expert_writer.txt")
        self.templates['expert_shell'] = self._read_file("02_EXPERTS/expert_shell.txt")
        self.templates['auditor'] = self._read_file("03_AUDIT/auditor.txt")

    def _read_file(self, relative_path):
        full_path = os.path.join(self.prompt_dir, relative_path)
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            print(f"[WARNING] Prompt file missing: {relative_path}")
            return ""

    # === [2. 감지 로직] ===
    def detect_os_info(self):
        system = platform.system()
        if system == "Windows": return "Windows 11/10", "powershell"
        elif system == "Linux": return "Linux (Bash)", "bash"
        elif system == "Darwin": return "macOS (Zsh)", "zsh"
        else: return "Unknown OS", "bash"

    def detect_language(self, user_input):
        langs = {'python': 'python', 'c++': 'cpp', 'java': 'java', 'html': 'html', 'javascript': 'javascript', 'css': 'css', 'sql': 'sql', 'bash': 'bash', 'sh': 'bash'}
        for k, v in langs.items():
            if k in user_input.lower(): return v
        return "python"

    def detect_tone(self, user_input):
        if 'polite' in user_input.lower(): return "Polite & Respectful"
        return "Professional & Clear"

    # === [3. 라우팅 로직 (LLM 기반 2-Pass)] ===
    def compile_router_prompt(self, user_input):
        base_template = self.templates.get('router', "")
        if not base_template: return None
        return base_template.replace("{{user_input}}", user_input) + "\nOutput: {"

    def parse_router_response(self, llm_output):
        """
        LLM 응답을 해석합니다.
        1순위: Valid JSON 파싱
        2순위: 키워드 검색 (Fail-Safe)
        """
        text = llm_output.strip()

        # [DEBUG] 라우터가 실제로 뱉은 말을 확인 (매우 중요)
        print(f" [DEBUG] Raw Router Continuation: {llm_output[:100].strip()}...")
        restored_text = "{" + llm_output.strip()

        # 2. 파싱 및 하이브리드 검색
        try:
            # 혹시 모델이 스스로 '{'를 또 썼을 수도 있으니 중복 방지
            if restored_text.startswith("{{"): restored_text = restored_text[1:]
            
            # JSON 파싱 시도
            # 뒷부분에 잡다한 텍스트가 있을 수 있으므로 '}' 까지만 추출
            if "}" in restored_text:
                restored_text = restored_text[:restored_text.rfind("}")+1]

            data = json.loads(restored_text)
            return data.get("category", "GENERAL_CHAT")

        except Exception as e:
            # JSON 파싱 실패 시 키워드 검색 (Fail-Safe)
            if "CODE_DEV" in llm_output: return "CODE_DEV"
            if "SYS_OPS" in llm_output: return "SYS_OPS"
            if "LOGIC_ANALYSIS" in llm_output: return "LOGIC_ANALYSIS"
            if "WRITING_TASK" in llm_output: return "WRITING_TASK"
            
            print(f" [SYSTEM WARNING] Classification Failed: {e}")
            return "GENERAL_CHAT"

    # === [4. 전문가 컴파일 로직] ===
    def compile_expert_prompt(self, user_input, category="GENERAL_CHAT"):
        """2단계: 확정된 카테고리를 기반으로 전문가 프롬프트를 생성합니다."""
        target_lang = None
        target_tone = None
        target_os, shell_type = self.detect_os_info()
        base_template = ""

        # 카테고리별 템플릿 매핑
        if category == "CODE_DEV":
            base_template = self.templates.get('expert_coder', "")
            target_lang = self.detect_language(user_input)
        elif category == "LOGIC_ANALYSIS":
            base_template = self.templates.get('expert_analyst', "")
        elif category == "WRITING_TASK":
            base_template = self.templates.get('expert_writer', "")
            target_tone = self.detect_tone(user_input)
        elif category == "SYS_OPS":
            base_template = self.templates.get('expert_shell', "")
        else: # GENERAL_CHAT
            base_template = self.templates.get('expert_writer', "")
            target_tone = "Conversational & Helpful"

        if not base_template: return None

        # 변수 주입
        compiled = base_template.replace("{{IDENTITY_BLOCK}}", self.identity)
        compiled = compiled.replace("{{user_input}}", user_input)
        
        # 문맥 변수 치환
        if target_lang: compiled = compiled.replace("{{target_lang}}", target_lang)
        if target_tone: compiled = compiled.replace("{{target_tone}}", target_tone)
        if category == "SYS_OPS":
            compiled = compiled.replace("{{target_os}}", target_os)
            compiled = compiled.replace("{{shell_type}}", shell_type)

        # 강제 발화 트리거 (Thinking 유도)
        return compiled + "\n\n<output_template>\n<thinking>"