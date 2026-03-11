import os
import sys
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
    print("          BATCOMPUTER SYSTEM - ALFRED V4.0 (PRODUCTION)         ")
    print("================================================================")
    print(f" [TARGET HARDWARE]: NVIDIA RTX 4050 (Local)")
    print(f" [ENGINE CORE]    : V4.0 (Router -> Expert -> Auditor)")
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

# === [3. 메인 루프] ===
def main_loop():
    engine, llm = system_init()
    
    print("\n [ALFRED]: I am ready to serve, Master Hong.\n")

    while True:
        try:
            print(" [HONG] ", end="")
            user_input = input(">> ").strip()

            if not user_input: continue
            if user_input.lower() in ["exit", "quit", "shutdown"]:
                print("\n [ALFRED]: Protocol Zero. Shutting down. Goodbye.")
                break

            # ====================================================
            # PHASE 1: ROUTING (판단)
            # ====================================================
            router_prompt = engine.compile_router_prompt(user_input)
            
            router_res = llm.create_completion(
                prompt=router_prompt,
                max_tokens=128,
                temperature=0.1, 
                stop=["}"]
            )
            
            raw_router_output = router_res['choices'][0]['text'] + "}"
            route_data = engine.parse_router_response(raw_router_output)
            
            category = route_data['category']
            reason = route_data['reason']

            print(f" [SYSTEM] Mode: \033[1;36m{category}\033[0m | Reason: \033[33m{reason}\033[0m")

            # ====================================================
            # PHASE 2: EXPERT EXECUTION (실행)
            # ====================================================
            final_prompt = engine.compile_expert_prompt(user_input, category)
            
            if not final_prompt: continue

            print(f" [ALFRED]: (Drafting Solution...)\r", end="")

            # 스트리밍 출력을 하면서 동시에 내용을 변수에 저장 (감사용)
            stream = llm.create_completion(
                prompt=final_prompt,
                max_tokens=4096,
                temperature=0.7,
                stream=True,
                stop=["</output_template>", "<end_of_turn>", "User:"] 
            )

            print(" [ALFRED]: <thinking>", end="", flush=True)
            
            generated_output = ""
            for output in stream:
                chunk = output['choices'][0]['text']
                print(chunk, end="", flush=True)
                generated_output += chunk # 저장
            
            print("\n")

            # ====================================================
            # PHASE 3: AUDIT (감사) - 코드 생성 시에만 작동
            # ====================================================
            if category == "CODE_DEV":
                print(f" [SYSTEM] Auditing Code Integrity...", end="", flush=True)
                
                auditor_prompt = engine.compile_auditor_prompt(user_input, generated_output)
                
                # 감사는 빠르고 정확하게 (Low Temp)
                audit_res = llm.create_completion(
                    prompt=auditor_prompt,
                    max_tokens=1024,
                    temperature=0.1,
                    stop=["</corrected_solution>", "<end_of_turn>"]
                )
                
                audit_text = audit_res['choices'][0]['text']
                
                # 감사 결과에 [FAIL]이 있는지 확인
                if "[FAIL]" in audit_text:
                    print(f"\r [SYSTEM] \033[1;31mAUDIT FAILED. REJECTING SOLUTION.\033[0m")
                    print(" [ALFRED (AUDITOR)]: I found flaws in the proposed code. Here is the corrected version:\n")
                    print(audit_text) # 수정된 코드 출력
                else:
                    print(f"\r [SYSTEM] \033[1;32mAUDIT PASSED.\033[0m Code is secure.")
            
            print("-" * 60 + "\n")

        except KeyboardInterrupt:
            print("\n\n [SYSTEM] Interrupted.")
            break
        except Exception as e:
            print(f"\n [ERROR] Runtime Exception: {e}")

if __name__ == "__main__":
    main_loop()