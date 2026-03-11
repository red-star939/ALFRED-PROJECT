import os
import sys
import re
from llama_cpp import Llama
from modules.memory_manager import MemoryManager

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
    # 메모리 매니저 가동
    memory = MemoryManager(BASE_DIR)
    
    print("\n[MEMORY] Loading past context (Last 6 turns)...")
    past_context = memory.get_recent_history(max_turns=6)

    # 초기화 프롬프트 구성
    full_init_prompt = f"{SYSTEM_PROMPT}\n\n{past_context}\n\n[System]: Confirm initialization."

    messages = [{"role": "user", "content": full_init_prompt}]
    
    print("\n[ALFRED] Waiting for commands (Offline Mode).")
    print("------------------------------------------------")

    # 초기화 턴 (Silent)
    init_response = llm.create_chat_completion(messages=messages, max_tokens=20, temperature=0.6)
    assistant_init_msg = init_response["choices"][0]["message"]["content"].replace("ALFRED:", "").replace("Alfred:", "").strip()
    messages.append({"role": "assistant", "content": assistant_init_msg})

    while True:
        try:
            user_input = input("\nHONG: ")
            if not user_input: continue
            if user_input.lower() in ["exit", "quit", "종료"]:
                print("[ALFRED] Operations suspended.")
                break

            # === [RAG 로직] ===
            print("🔍", end="", flush=True) 
            long_term_context = memory.search_long_term_memory(user_input, k=2)
            
            final_user_msg = user_input
            if long_term_context:
                # 힌트가 있으면 프롬프트에 포함
                final_user_msg = f"{user_input}\n\n{long_term_context}\n[Instruction]: Use the above memories to answer if relevant."
                # 검색 결과 개수 표시 (줄바꿈 문자로 대략 계산)
                mem_count = long_term_context.count('- ') 
                print(f"\r[RAG] Retrieved {mem_count} memories.   ", end="") 

            # [수정 1] 화면 출력 정리 (중복 print 제거)
            # 커서를 앞으로 당기고 ALFRED: 출력
            print("\rALFRED: ", end="", flush=True)

            # [수정 2] 모델에게 '힌트가 포함된 질문' 전달 (가장 중요)
            messages.append({"role": "user", "content": final_user_msg})

            # 스트리밍 생성
            stream = llm.create_chat_completion(
                messages=messages,
                max_tokens=4096,
                temperature=0.1,       
                top_p=0.85,            
                repeat_penalty=1.1,    
                min_p=0.05,            
                stream=True
            )

            full_response = ""
            buffer = "" 
            
            # [수정 3] 버퍼링 및 중복 누적 방지 로직 개선
            for chunk in stream:
                if "content" in chunk["choices"][0]["delta"]:
                    text_chunk = chunk["choices"][0]["delta"]["content"]
                    buffer += text_chunk
                    
                    # 버퍼가 아직 짧으면 대기 (이름표 확인을 위해)
                    if len(buffer) < 10:
                        continue
                    
                    # 이름표 제거 로직
                    clean_part = buffer
                    if buffer.strip().startswith("ALFRED:") or buffer.strip().startswith("Alfred:"):
                        clean_part = re.sub(r'^(ALFRED:|Alfred:)\s*', '', buffer)
                    
                    # 화면 출력 및 결과 저장
                    print(clean_part, end="", flush=True)
                    full_response += clean_part # [중요] 여기서만 더해야 함
                    buffer = "" # 버퍼 비우기

            # 루프 종료 후 남은 버퍼 처리
            if buffer:
                clean_buffer = re.sub(r'^(ALFRED:|Alfred:)\s*', '', buffer)
                print(clean_buffer, end="", flush=True)
                full_response += clean_buffer

            # 저장 및 기록
            memory.save_turn(user_input, full_response.strip())
            messages.append({"role": "assistant", "content": full_response.strip()})

        except KeyboardInterrupt:
            print("\n[SYSTEM] Interrupted.")
            break

if __name__ == "__main__":
    alfred_engine = summon_alfred()
    if alfred_engine:
        chat_loop(alfred_engine)