import os
import sys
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
        print(f"[SYSTEM] ALFRED V3.3 Final Engine Initialized. All Modules + AUDITOR Loaded.")

    def _load_prompts(self):
        """디스크에서 모든 프롬프트 파일을 읽어 메모리에 로드합니다."""
        self.identity = self._read_file("00_SYSTEM_CORE/identity.txt")

        # Experts 로드
        self.templates['router'] = self._read_file("01_GATEKEEPER/router.txt")
        self.templates['expert_coder'] = self._read_file("02_EXPERTS/expert_coder.txt")
        self.templates['expert_analyst'] = self._read_file("02_EXPERTS/expert_analyst.txt")
        self.templates['expert_writer'] = self._read_file("02_EXPERTS/expert_writer.txt")
        self.templates['expert_shell'] = self._read_file("02_EXPERTS/expert_shell.txt")
        
        # [NEW] Auditor 로드
        self.templates['auditor'] = self._read_file("03_AUDIT/auditor.txt")

    def _read_file(self, relative_path):
        full_path = os.path.join(self.prompt_dir, relative_path)
        try:
            with open(full_path, "r", encoding="utf-8") as f:
                return f.read()
        except FileNotFoundError:
            print(f"[WARNING] Prompt file missing: {relative_path}")
            return ""

    # ... (기존 라우팅/감지 로직은 테스트 목적상 생략하고, 컴파일 기능에 집중합니다) ...

    def compile_audit_prompt(self, user_input, generated_output, target_lang="python"):
        """
        [NEW] 생성된 결과물(generated_output)을 검증하기 위한 감사 프롬프트를 조립합니다.
        """
        base_template = self.templates.get('auditor', "")
        if not base_template: return "Error: Auditor template missing."

        # 변수 주입
        compiled = base_template.replace("{{IDENTITY_BLOCK}}", self.identity)
        compiled = compiled.replace("{{user_input}}", user_input)
        compiled = compiled.replace("{{generated_output}}", generated_output)
        compiled = compiled.replace("{{target_lang}}", target_lang)

        return compiled

if __name__ == "__main__":
    engine = AlfredEngine(prompt_dir=PROMPT_DIR)

    # === TEST CASE 5: 품질 관리 (Audit) 테스트 ===
    print("\n--- TEST CASE 5: Security Audit Simulation ---")
    
    # [상황 설정]
    # 사용자: 팩토리얼 함수 짜줘.
    # LLM(가정): 재귀함수인데 종료 조건(Base Case)을 빼먹은 버그 코드를 짬.
    user_req = "Write a python function for factorial."
    bad_code = """
def factorial(n):
    return n * factorial(n-1) # Bug: No base case (Infinite Recursion)
    """
    
    # [검증 실행]
    audit_prompt = engine.compile_audit_prompt(user_req, bad_code, target_lang="python")
    
    # [결과 확인]
    if "SENIOR QUALITY ASSURANCE" in audit_prompt:
        print("[PASS] Auditor Persona Loaded.")
    else:
        print("[FAIL] Auditor Persona Missing.")

    if bad_code in audit_prompt:
        print("[PASS] Target Code Injected correctly.")
    else:
        print("[FAIL] Target Code Injection Failed.")

    # 미리보기
    print("\n[AUDIT PROMPT PREVIEW]:")
    start_idx = audit_prompt.find("<context>") # 컨텍스트 부분 확인
    print(audit_prompt[start_idx:start_idx+400] + "...")
    print("\n------------------------------------------------")
    print(" [SYSTEM] Verification Complete. Ready for Main Launch.")