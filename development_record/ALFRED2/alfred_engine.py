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
        print(f"[SYSTEM] ALFRED V4.0 Engine Integrated. Architecture: Router -> Expert -> Auditor.")

    def _load_prompts(self):
        """디스크에서 V4.0 프롬프트 파일들을 메모리에 로드합니다."""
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
            # 파일이 없을 경우 경고를 띄우고 빈 문자열 반환
            print(f"[WARNING] Prompt file missing: {relative_path}")
            return ""

    # === [2. 환경 감지 로직] ===
    def detect_os_info(self):
        system = platform.system()
        if system == "Windows": return "Windows 11/10", "powershell"
        elif system == "Linux": return "Linux (Bash)", "bash"
        elif system == "Darwin": return "macOS (Zsh)", "zsh"
        else: return "Unknown OS", "bash"

    def detect_language(self, user_input):
        # 감지 언어 리스트 확장 (Go, Rust, TS 등 추가)
        langs = {
            'python': 'python', 'c++': 'cpp', 'cpp': 'cpp', 'java': 'java', 
            'html': 'html', 'javascript': 'javascript', 'js': 'javascript', 
            'typescript': 'typescript', 'ts': 'typescript',
            'css': 'css', 'sql': 'sql', 'bash': 'bash', 'sh': 'bash',
            'go': 'go', 'rust': 'rust', 'json': 'json'
        }
        user_lower = user_input.lower()
        for k, v in langs.items():
            if k in user_lower: return v
        return "python" # 기본값

    def detect_tone(self, user_input):
        lower_input = user_input.lower()
        if 'polite' in lower_input or 'boss' in lower_input: return "Polite & Formal"
        if 'witty' in lower_input or 'joke' in lower_input: return "Witty & Casual"
        if 'academic' in lower_input: return "Academic & Dry"
        return "Professional & Concise" # 기본값

    # === [3. 1단계: 라우터 로직 (JSON Force-Start)] ===
    def compile_router_prompt(self, user_input):
        base_template = self.templates.get('router', "")
        if not base_template: return None
        # V4.0 Router는 "Output: {" 트리거를 사용해 강제로 JSON 시작
        return base_template.replace("{{user_input}}", user_input) + "\nOutput: {"

    def parse_router_response(self, llm_output):
        """
        LLM 응답을 파싱하여 카테고리와 이유를 담은 딕셔너리를 반환합니다.
        반환 형식: {'category': '...', 'reason': '...'}
        """
        # 1. Force-Start 복구 ('{' 추가)
        raw_text = "{" + llm_output.strip()
        
        # 2. JSON 파싱 시도
        try:
            # 중복 중괄호 방지 (가끔 모델이 {{...}} 할 때가 있음)
            if raw_text.startswith("{{"): raw_text = raw_text[1:]
            
            # 뒷부분 잡음 제거 (마지막 '}' 까지만 취함)
            if "}" in raw_text:
                raw_text = raw_text[:raw_text.rfind("}")+1]

            data = json.loads(raw_text)
            return {
                "category": data.get("category", "GENERAL_CHAT"),
                "reason": data.get("reason", "Logic Executed")
            }

        except Exception:
            # 3. 파싱 실패 시 하이브리드 키워드 검색 (Fail-Safe)
            fallback_category = "GENERAL_CHAT"
            if "CODE_DEV" in llm_output: fallback_category = "CODE_DEV"
            elif "SYS_OPS" in llm_output: fallback_category = "SYS_OPS"
            elif "LOGIC_ANALYSIS" in llm_output: fallback_category = "LOGIC_ANALYSIS"
            elif "WRITING_TASK" in llm_output: fallback_category = "WRITING_TASK"
            
            return {
                "category": fallback_category,
                "reason": "Hybrid Keyword Fallback (JSON Parsing Failed)"
            }

    # === [4. 2단계: 전문가 컴파일 로직] ===
    def compile_expert_prompt(self, user_input, category="GENERAL_CHAT"):
        target_lang = None
        target_tone = None
        target_os, shell_type = self.detect_os_info()
        base_template = ""

        # 카테고리 매핑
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
        else: 
            # GENERAL_CHAT은 작가 모듈을 사용하되 대화형 톤으로 설정
            base_template = self.templates.get('expert_writer', "")
            target_tone = "Conversational, Helpful, yet Professional"

        if not base_template: return None

        # 변수 주입 (V4.0 태그 호환)
        compiled = base_template.replace("{{IDENTITY_BLOCK}}", self.identity)
        compiled = compiled.replace("{{user_input}}", user_input)
        
        if target_lang: compiled = compiled.replace("{{target_lang}}", target_lang)
        if target_tone: compiled = compiled.replace("{{target_tone}}", target_tone)
        if category == "SYS_OPS":
            compiled = compiled.replace("{{target_os}}", target_os)
            compiled = compiled.replace("{{shell_type}}", shell_type)

        # 강제 발화 트리거: 전문가는 <thinking>으로 시작해야 함
        return compiled + "\n\n<output_template>\n<thinking>"

    # === [5. 3단계: 감사관(Auditor) 컴파일 로직 (NEW)] ===
    def compile_auditor_prompt(self, user_input, generated_output):
        """전문가의 산출물을 검증하기 위한 감사관 프롬프트를 생성합니다."""
        base_template = self.templates.get('auditor', "")
        if not base_template: return None

        # Identity 주입
        compiled = base_template.replace("{{IDENTITY_BLOCK}}", self.identity)
        
        # 문맥 주입 (사용자 질문 + 전문가 답변)
        compiled = compiled.replace("{{user_input}}", user_input)
        compiled = compiled.replace("{{generated_output}}", generated_output)

        # 언어 감지 (수정 코드 작성을 위해)
        target_lang = self.detect_language(user_input)
        compiled = compiled.replace("{{target_lang}}", target_lang)

        # 강제 발화 트리거
        return compiled + "\n\n<thinking>"