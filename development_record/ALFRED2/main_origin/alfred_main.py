import os
import sys
import time
from llama_cpp import Llama

try:
    from alfred_engine import AlfredEngine
except ImportError:
    print("[CRITICAL ERROR] 'alfred_engine.py' not found.")
    sys.exit(1)

# === [1. 시스템 설정] ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "model", "gemma-2-9b-it-Q4_K_M.gguf")
PROMPT_DIR = os.path.join(BASE_DIR, "PROMPT")

# === [2. 초기화 함수] ===
def system_init():
    os.system('cls' if os.name == 'nt' else 'clear')
    print("================================================================")
    print("          BATCOMPUTER SYSTEM - ALFRED V3.5 (INTEGRATED)         ")
    print("================================================================")
    print(f" [TARGET HARDWARE]: NVIDIA RTX 4050 (Local)")
    print(f" [MODEL CORE]     : {os.path.basename(MODEL_PATH)}")
    print("----------------------------------------------------------------")

    # 엔진 초기화
    try:
        engine = AlfredEngine(prompt_dir=PROMPT_DIR)
    except Exception as e:
        print(f" [ERROR] Prompt Engine Failed: {e}")
        sys.exit(1)

    # 모델 로드 (컨텍스트 확장)
    print(" [SYSTEM] Loading Neural Network Weights...")
    try:
        llm = Llama(
            model_path=MODEL_PATH,
            n_gpu_layers=-1,
            n_ctx=8192,
            n_batch=256,
            verbose=False
        )
        print(" [SYSTEM] Neural Network Active. Online.")
    except Exception as e:
        print(f" [CRITICAL] Model Load Failed: {e}")
        sys.exit(1)

    return engine, llm

# === [3. 메인 루프 (2-Pass Logic)] ===
def main_loop():
    engine, llm = system_init()
    
    print("\n [ALFRED]: Systems fully operational. Ready for instructions, Master Hong.\n")

    while True:
        try:
            print(" [HONG] ", end="")
            user_input = input(">> ").strip()

            if not user_input: continue
            if user_input.lower() in ["exit", "quit", "shutdown"]:
                print("\n [ALFRED]: Saving protocols... Shutting down. Goodbye, Sir.")
                break

            # --- [Phase 1: 라우팅 (의도 파악)] ---
            router_prompt = engine.compile_router_prompt(user_input)
            
            # 라우팅은 짧고 빨라야 하므로 stream=False, max_tokens 제한
            router_res = llm.create_completion(
                prompt=router_prompt,
                max_tokens=128,
                temperature=0.1, # 정확한 분류를 위해 낮은 온도
                stop=["}"]
            )

            # JSON 파싱 및 카테고리 추출
            raw_router_output = router_res['choices'][0]['text'] + "}"
            try:
                # 엔진이 파싱해주지만, Reason 출력을 위해 여기서 임시 파싱
                import json
                temp_json = json.loads("{" + raw_router_output.strip())
                reason = temp_json.get("reason", "No reason provided")
                category = temp_json.get("category", "GENERAL_CHAT")
            except:
                category = engine.parse_router_response(raw_router_output)
                reason = "Hybrid/Fallback Logic"

            # [UX Upgrade] 판단 근거를 함께 출력
            print(f" [SYSTEM] Mode: \033[1;36m{category}\033[0m | Reason: \033[33m{reason}\033[0m")

            # --- [Phase 2: 전문가 실행 (응답 생성)] ---
            final_prompt = engine.compile_expert_prompt(user_input, category)
            
            if not final_prompt:
                print(f" [SYSTEM WARNING] Prompt compilation failed.")
                continue

            print(f" [ALFRED]: (Thinking...)\r", end="")

            stream = llm.create_completion(
                prompt=final_prompt,
                max_tokens=4096,
                temperature=0.7, # 창의적 해결을 위해 온도 상승
                stream=True,
                stop=["</output_template>", "<end_of_turn>", "User:"] 
            )

            # 출력 스트림 처리
            print(" [ALFRED]: <thinking>", end="", flush=True)
            
            for output in stream:
                chunk = output['choices'][0]['text']
                print(chunk, end="", flush=True)
            
            print("\n")

        except KeyboardInterrupt:
            print("\n\n [SYSTEM] Operations Interrupted by User.")
            break
        except Exception as e:
            print(f"\n [ERROR] Runtime Exception: {e}")

if __name__ == "__main__":
    main_loop()