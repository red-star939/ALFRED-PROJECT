import os
import sys
import json
import re
import platform

# 상위 폴더(프로젝트 루트)를 경로에 추가하여 modules 패키지 인식
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

try:
    from modules.memory_manager import MemoryManager
except ImportError:
    print("[SYSTEM WARNING] MemoryManager module not found. RAG disabled.")
    MemoryManager = None

# === [1. 설정 및 경로] ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPT_DIR = os.path.join(BASE_DIR, "PROMPT")

class AlfredEngine:
    def __init__(self, prompt_dir):
        self.prompt_dir = prompt_dir
        self.templates = {}
        self.identity = ""
        self._load_prompts()
        
        self.memory = None
        if MemoryManager:
            self.memory = MemoryManager(base_dir=BASE_DIR)
            print(f"[SYSTEM] ALFRED V4.3 Engine (RAW MODE). Core: Router -> Expert(RAG) -> Auditor.")
        else:
            print(f"[SYSTEM] ALFRED V4.3 Engine (RAW MODE - No Memory).")

    def _load_prompts(self):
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

    # === [2. 환경 감지 로직] ===
    def detect_os_info(self):
        system = platform.system()
        if system == "Windows": return "Windows 11/10", "powershell"
        elif system == "Linux": return "Linux (Bash)", "bash"
        elif system == "Darwin": return "macOS (Zsh)", "zsh"
        else: return "Unknown OS", "bash"

    def detect_language(self, user_input):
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
        return "python"

    def detect_tone(self, user_input):
        lower_input = user_input.lower()
        if 'polite' in lower_input or 'boss' in lower_input: return "Polite & Formal"
        if 'witty' in lower_input or 'joke' in lower_input: return "Witty & Casual"
        if 'academic' in lower_input: return "Academic & Dry"
        return "Professional & Concise"

    # === [3. 1단계: 라우터 로직] ===
    def compile_router_prompt(self, user_input):
        base_template = self.templates.get('router', "")
        if not base_template: return None
        return base_template.replace("{{user_input}}", user_input) + "\nOutput: {"

    def parse_router_response(self, llm_output):
        raw_text = "{" + llm_output.strip()
        try:
            if raw_text.startswith("{{"): raw_text = raw_text[1:]
            if "}" in raw_text:
                raw_text = raw_text[:raw_text.rfind("}")+1]
            data = json.loads(raw_text)
            return {
                "category": data.get("category", "GENERAL_CHAT"),
                "reason": data.get("reason", "Logic Executed")
            }
        except Exception:
            fallback_category = "GENERAL_CHAT"
            if "CODE_DEV" in llm_output: fallback_category = "CODE_DEV"
            elif "SYS_OPS" in llm_output: fallback_category = "SYS_OPS"
            elif "LOGIC_ANALYSIS" in llm_output: fallback_category = "LOGIC_ANALYSIS"
            elif "WRITING_TASK" in llm_output: fallback_category = "WRITING_TASK"
            return {
                "category": fallback_category,
                "reason": "Hybrid Keyword Fallback"
            }

    # === [4. 2단계: 전문가 컴파일 로직] ===
    def compile_expert_prompt(self, user_input, category="GENERAL_CHAT"):
        target_lang = None
        target_tone = None
        target_os, shell_type = self.detect_os_info()
        base_template = ""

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
            base_template = self.templates.get('expert_writer', "")
            target_tone = "Conversational, Helpful, yet Professional"

        if not base_template: return None

        # [RAG CORE]
        rag_context = ""
        if self.memory:
            rag_context = self.memory.search_long_term_memory(user_input, k=3)
            if rag_context:
                # 회색으로 RAG 정보 출력 (디버깅용)
                print(f" [SYSTEM] RAG Memory Retrieved:\n\033[90m{rag_context.strip()}\033[0m")

        full_context_input = user_input
        if rag_context:
            full_context_input = f"{rag_context}\n\n[USER REQUEST]:\n{user_input}"

        compiled = base_template.replace("{{IDENTITY_BLOCK}}", self.identity)
        compiled = compiled.replace("{{user_input}}", full_context_input)
        
        if target_lang: compiled = compiled.replace("{{target_lang}}", target_lang)
        if target_tone: compiled = compiled.replace("{{target_tone}}", target_tone)
        if category == "SYS_OPS":
            compiled = compiled.replace("{{target_os}}", target_os)
            compiled = compiled.replace("{{shell_type}}", shell_type)

        # [RAW MODE] 강제 주입 삭제. 단순히 줄바꿈만 추가하여 모델이 알아서 태그를 열게 함.
        return compiled + "\n\n<output_template>\n<thinking>"

    # === [5. 3단계: 감사관 컴파일 로직] ===
    def compile_auditor_prompt(self, user_input, generated_output):
        base_template = self.templates.get('auditor', "")
        if not base_template: return None

        compiled = base_template.replace("{{IDENTITY_BLOCK}}", self.identity)
        compiled = compiled.replace("{{user_input}}", user_input)
        compiled = compiled.replace("{{generated_output}}", generated_output)

        target_lang = self.detect_language(user_input)
        compiled = compiled.replace("{{target_lang}}", target_lang)

        # [RAW MODE] 강제 주입 삭제
        return compiled + "\n\n<thinking>"