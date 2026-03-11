import sys
import os
from llama_cpp import Llama

# ==========================================
# [설정 영역]
# ==========================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__)) # 현재 파일 위치 기준
MODEL_PATH = os.path.join(BASE_DIR, "model", "gemma-2-9b-it-Q4_K_M.gguf")
INSTRUCTION_FILE = os.path.join(BASE_DIR, "PROMPT", "alfred_instruction.txt") # 페르소나 프로세스
REASONING_FILE = os.path.join(BASE_DIR, "PROMPT", "alfred_reasoning.txt")     # 사고 프로세스

# 1. 프롬프트 로드 함수 (기능 업그레이드)
def load_system_prompt():
    system_prompt = ""
    
    # (1) 기본 페르소나 로드
    if os.path.exists(INSTRUCTION_FILE):
        with open(INSTRUCTION_FILE, "r", encoding="utf-8") as f:
            system_prompt += f.read() + "\n\n"
            print(f"[SYSTEM]: Loaded Persona Module ({INSTRUCTION_FILE}).")
    else:
        print("[WARNING]: Persona file missing.")

    # (2) 사고 프로세스 로드 (새로 추가된 부분)
    if os.path.exists(REASONING_FILE):
        with open(REASONING_FILE, "r", encoding="utf-8") as f:
            system_prompt += f.read() + "\n\n"
            print(f"[SYSTEM]: Loaded Reasoning Logic Module ({REASONING_FILE}).")
    else:
        print("[WARNING]: Reasoning file missing. Operating in Standard Mode.")

    # 파일이 둘 다 없으면 기본값
    if not system_prompt:
        return "You are a helpful assistant."
    
    return system_prompt

# 전역 변수로 프롬프트 로드 (시작할 때 한 번만 읽음)
SYSTEM_PROMPT = load_system_prompt()

# 모델 로드 설정
# n_gpu_layers=-1: 모든 연산을 RTX 4050에 맡김 (가장 빠름)
# n_ctx=8192: 대화 기억 용량 (Gemma 3는 길게 기억 가능하지만, VRAM 절약을 위해 8k로 설정)
try:
    print("[SYSTEM]: Loading ALFRED's neural network onto the GPU...")
    llm = Llama(
        model_path=MODEL_PATH,
        n_gpu_layers=-1,      # GPU 가속 핵심 설정
        n_ctx=8192,           # 컨텍스트 길이
        verbose=False         # 잡다한 로딩 로그 끄기
    )
    print("[SYSTEM]: Loading complete. ALFRED wakes up.\n")
except Exception as e:
    print(f"\n[FATAL ERROR]: Failed to load model..\nReason: {e}")
    print("TIP: You may not have the CUDA Toolkit or have installed the CPU version of llama-cpp-python.")
    sys.exit(1)

# ==========================================
# [대화 엔진 영역]
# ==========================================


def format_prompt(user_msg, history):
    # Gemma 전용 프롬프트 템플릿 적용
    # <start_of_turn>user ... <end_of_turn> <start_of_turn>model ...
    formatted_chat = ""
    
    # 시스템 메시지 (알프레드의 페르소나)
    system_msg = SYSTEM_PROMPT

    # Gemma 3 프롬프트 포맷
    formatted_chat += f"<start_of_turn>user\n{system_msg}\n\n"
    for u, a in history:
        formatted_chat += f"User Input: {u}<end_of_turn>\n<start_of_turn>model\n{a}<end_of_turn>\n<start_of_turn>user\n"
    formatted_chat += f"Current Input: {user_msg}<end_of_turn>\n<start_of_turn>model\n"
    
    return formatted_chat

    # 1. 시스템 메시지 주입 (Gemma는 시스템 프롬프트를 user 턴에 포함시키는 것을 권장)
    formatted_chat += f"<start_of_turn>user\n{system_msg}\n\n"
    
    # 2. 이전 대화 기록 추가 (기억력 구현)
    for u, a in history:
        formatted_chat += f"{u}<end_of_turn>\n<start_of_turn>model\n{a}<end_of_turn>\n<start_of_turn>user\n"
    
    # 3. 현재 질문 추가
    formatted_chat += f"{user_msg}<end_of_turn>\n<start_of_turn>model\n"
    
    return formatted_chat

def chat_loop():
    history = [] # 대화 기록 저장소
    
    print("------------------------------------------------------")
    print("   BAT-COMPUTER TERMINAL: ALFRED PROTOCOL ONLINE      ")
    print("------------------------------------------------------")
    print("Type 'exit' to escape.\n")

    while True:
        try:
            user_input = input(" [HONG]: ")
            if not user_input: continue
            if user_input.lower() in ['exit', 'quit', '종료']:
                print("\n [ALFRED]: Good luck, sir.")
                break

            # 생각 중 표시
            print(" [ALFRED]: (Considering ...)", end="\r")

            # 프롬프트 구성
            prompt = format_prompt(user_input, history)

            # 생성 시작
            output = llm(
                prompt,
                max_tokens=2048,  # 답변 최대 길이
                stop=["<end_of_turn>"], # 모델이 스스로 말을 멈추는 지점
                temperature=0.7,  # 창의성 조절
                echo=False        # 프롬프트는 출력 안 함
            )

            response = output['choices'][0]['text'].strip()
            
            # (연산 중...) 지우고 답변 출력
            print(f" [ALFRED]: {response}\n")

            # 대화 기록 저장 (너무 길어지면 앞부분 삭제하는 로직 필요하나 일단 생략)
            history.append((user_input, response))

        except KeyboardInterrupt:
            print("\n [SYSTEM]: Terminate.")
            break

if __name__ == "__main__":
    chat_loop()