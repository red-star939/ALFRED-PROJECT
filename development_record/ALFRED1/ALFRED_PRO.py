import os
import sys
from llama_cpp import Llama

# === [1. 설정 및 경로] ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 모델 경로 (주인님이 소유한 GGUF 파일 경로로 정확히 수정해주세요)
MODEL_PATH = os.path.join(BASE_DIR, "model", "gemma-2-9b-it-Q4_K_M.gguf")

# 프롬프트 모듈 경로
INSTRUCTION_FILE = os.path.join(BASE_DIR, "PROMPT", "alfred_instruction.txt")
REASONING_FILE = os.path.join(BASE_DIR, "PROMPT", "alfred_reasoning.txt")

def load_system_modules():
    """ 텍스트 파일들을 읽어와 강력한 시스템 프롬프트를 조립합니다. """
    full_prompt = ""
    
    # 1. 페르소나(Identity) 로드
    if os.path.exists(INSTRUCTION_FILE):
        with open(INSTRUCTION_FILE, "r", encoding="utf-8") as f:
            full_prompt += f.read() + "\n\n"
        print(f"[MODULE] Instruction Loaded: {INSTRUCTION_FILE}")
    else:
        print(f"[WARNING] Instruction module missing.")

    # 2. 사고 프로세스(Reasoning) 로드
    if os.path.exists(REASONING_FILE):
        with open(REASONING_FILE, "r", encoding="utf-8") as f:
            full_prompt += f.read() + "\n\n"
        print(f"[MODULE] Reasoning Logic Loaded: {REASONING_FILE}")
    
    return full_prompt.strip()

# 전역 시스템 프롬프트 로드
SYSTEM_PROMPT = load_system_modules()

def summon_alfred():
    print(f"\n[ALFRED] System Initializing... (Engine: Llama.cpp / GGUF)")
    
    if not os.path.exists(MODEL_PATH):
        print(f"[ERROR] Model file not found at: {MODEL_PATH}")
        print("Please check the file path and name.")
        return None

    try:
        # GGUF 모델 로드 (GPU 가속 활성화)
        llm = Llama(
            model_path=MODEL_PATH,
            n_gpu_layers=-1,      # 모든 레이어를 GPU(RTX 4050)에 올림
            n_ctx=8192,           # Gemma-2의 긴 문맥 처리 (메모리 부족 시 4096으로 줄일 것)
            n_batch=512,          # 처리 속도 향상
            verbose=False         # 불필요한 로그 끄기
        )
        print("[ALFRED] Engine Online. Hybrid Protocol Active.")
        return llm
    except Exception as e:
        print(f"[ERROR] Engine Start Failed: {e}")
        return None

def format_gemma2_prompt(user_input, history, system_prompt):
    """ Gemma-2의 Chat Template 구조를 수동으로 생성 """
    # Gemma-2 Format:
    # <start_of_turn>user {prompt}<end_of_turn><start_of_turn>model
    
    formatted_text = ""
    
    # 1. 시스템 프롬프트 (User 턴의 맨 앞에 주입하는 방식 권장)
    if len(history) == 0:
        # 첫 대화일 때만 시스템 프롬프트 전체 포함
        full_user_input = f"{system_prompt}\n\nUser Question: {user_input}"
        formatted_text += f"<start_of_turn>user\n{full_user_input}<end_of_turn>\n<start_of_turn>model\n"
    else:
        # 이후 대화는 문맥 유지 (히스토리 재구성 필요 없음, llama.cpp는 상태 유지 가능하지만 여기선 단순화)
        # llama.cpp의 chat_format="gemma" 기능을 쓰지 않고 raw text로 제어
        pass
        
    return formatted_text

def chat_loop(llm):
    # 1. 초기 메시지 구성 (시스템 프롬프트 포함)
    messages = [
        {"role": "user", "content": SYSTEM_PROMPT + "\n\n[System]: Confirm initialization."}
    ]
    
    print("\n[ALFRED] Waiting for commands (Offline Mode).")
    print("------------------------------------------------")

    # 2. 초기화 턴 수행 (Silent Initialization)
    # 여기서 모델이 "System ready" 등을 생성하지만 화면엔 출력하지 않습니다.
    init_response = llm.create_chat_completion(
        messages=messages,
        max_tokens=20,
        temperature=0.6
    )
    
    # [핵심 수정 사항] 
    # 모델의 초기 응답을 대화 기록에 '강제로' 추가해야 합니다.
    # 이걸 안 하면 기록이 [User] -> [User]가 되어 에러가 발생합니다.
    assistant_init_msg = init_response["choices"][0]["message"]["content"]
    messages.append({"role": "assistant", "content": assistant_init_msg})

    while True:
        try:
            user_input = input("\nHONG: ")
            if not user_input: continue
            if user_input.lower() in ["exit", "quit", "종료"]:
                print("[ALFRED] Operations suspended.")
                break

            # 3. 사용자 입력 추가 ([User] -> [Assistant] -> [User] 순서 유지됨)
            messages.append({"role": "user", "content": user_input})

            print("ALFRED: ", end="", flush=True)

            # 4. 스트리밍 출력
            stream = llm.create_chat_completion(
                messages=messages,
                max_tokens=4096,       # 답변 길이를 넉넉하게
                temperature=0.1,       # [핵심] 0.6 -> 0.1 (창의성 거의 제거, 논리력 극대화)
                top_p=0.85,            # [핵심] 확실한 단어만 선택
                repeat_penalty=1.1,    # [핵심] 같은 말 반복 금지
                min_p=0.05,            # [신기술] 헛소리(Hallucination) 차단
                stream=True
            )

            full_response = ""
            for chunk in stream:
                if "content" in chunk["choices"][0]["delta"]:
                    text_chunk = chunk["choices"][0]["delta"]["content"]
                    print(text_chunk, end="", flush=True)
                    full_response += text_chunk
            
            # 5. 모델 응답 기록 (다음 턴을 위해 필수)
            messages.append({"role": "assistant", "content": full_response})

        except KeyboardInterrupt:
            print("\n[SYSTEM] Interrupted.")
            break

if __name__ == "__main__":
    alfred_engine = summon_alfred()
    if alfred_engine:
        chat_loop(alfred_engine)