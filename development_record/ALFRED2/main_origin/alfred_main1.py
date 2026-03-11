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

# === [2. 초기화] ===
def system_init():
    os.system('cls' if os.name == 'nt' else 'clear')
    print("================================================================")
    print("          BATCOMPUTER SYSTEM - ALFRED V4.0 (TEST MODE)          ")
    print("================================================================")
    print(f" [TARGET HARDWARE]: NVIDIA RTX 4050 (Local)")
    print(f" [ENGINE CORE]    : V4.0 (Router-Expert Pipeline)")
    print("----------------------------------------------------------------")

    engine = AlfredEngine(prompt_dir=PROMPT_DIR)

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

# === [3. 메인 루프 (테스트용)] ===
def main_loop():
    engine, llm = system_init()
    
    print("\n [ALFRED]: Systems online. Ready for V4.0 diagnostics.\n")

    while True:
        try:
            print(" [HONG] ", end="")
            user_input = input(">> ").strip()

            if not user_input: continue
            if user_input.lower() in ["exit", "quit", "shutdown"]:
                print("\n [ALFRED]: Shutting down test sequence. Goodbye.")
                break

            # ====================================================
            # PHASE 1: ROUTING (판단)
            # ====================================================
            router_prompt = engine.compile_router_prompt(user_input)
            
            # V4.0 전략: JSON 강제 시작 ("Output: {")
            router_res = llm.create_completion(
                prompt=router_prompt,
                max_tokens=128,
                temperature=0.1, # 판단은 냉철하게
                stop=["}"]       # JSON 닫히면 종료
            )
            
            # 파싱 (엔진이 딕셔너리를 반환함)
            raw_router_output = router_res['choices'][0]['text'] + "}"
            route_data = engine.parse_router_response(raw_router_output)
            
            category = route_data['category']
            reason = route_data['reason']

            # [검증 포인트] 판단의 근거(Reason)를 시각화
            print(f" [SYSTEM] Mode: \033[1;36m{category}\033[0m | Reason: \033[33m{reason}\033[0m")

            # ====================================================
            # PHASE 2: EXPERT EXECUTION (실행)
            # ====================================================
            final_prompt = engine.compile_expert_prompt(user_input, category)
            
            if not final_prompt:
                print(f" [SYSTEM WARNING] Expert prompt compilation failed.")
                continue

            print(f" [ALFRED]: (Processing...)\r", end="")

            stream = llm.create_completion(
                prompt=final_prompt,
                max_tokens=4096,
                temperature=0.7, # 창의성 허용
                stream=True,
                stop=["</output_template>", "<end_of_turn>", "User:"] 
            )

            print(" [ALFRED]: <thinking>", end="", flush=True)
            
            for output in stream:
                chunk = output['choices'][0]['text']
                print(chunk, end="", flush=True)
            
            print("\n")

        except KeyboardInterrupt:
            print("\n\n [SYSTEM] Interrupted.")
            break
        except Exception as e:
            print(f"\n [ERROR] Runtime Exception: {e}")

if __name__ == "__main__":
    main_loop()