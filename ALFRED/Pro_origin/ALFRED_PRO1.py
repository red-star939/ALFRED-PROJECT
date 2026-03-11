import os
import sys
import re
from llama_cpp import Llama

try:
    from ALFRED_ENGINE import AlfredEngine
except ImportError:
    print("[CRITICAL ERROR] 'ALFRED_ENGINE.py' not found.")
    sys.exit(1)

# === [1. 설정 및 경로] ===
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(BASE_DIR, "model", "gemma-2-9b-it-Q4_K_M.gguf")
PROMPT_DIR = os.path.join(BASE_DIR, "PROMPT")

# [UI 필터] 화면에 보여줄 때만 태그를 가립니다. (로직에는 영향 없음)
def clean_display_text(text):
    patterns = [
        r"<generated_content>", r"</generated_content>",
        r"<result_text>", r"</result_text>",
        r"<thinking>", r"</thinking>",
        r"<output_template>", r"</output_template>",
        r"<output>", r"</output>",
        r"<analysis>", r"</analysis>"
    ]
    for pattern in patterns:
        text = re.sub(pattern, "", text)
    return text

# === [2. 초기화] ===
def system_init():
    os.system('cls' if os.name == 'nt' else 'clear')
    print("================================================================")
    print("          BATCOMPUTER SYSTEM - ALFRED V4.4 (STABLE & CLEAN)     ")
    print("================================================================")
    print(f" [TARGET HARDWARE]: NVIDIA RTX 4050 (Local)")
    print(f" [ENGINE CORE]    : Router -> Expert(RAG) -> Auditor")
    print(f" [DISPLAY MODE]   : CLEAN INTERFACE (Tags Hidden)")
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
    
    print("\n [ALFRED]: Systems stable. Artifacts removed. Ready to serve.\n")

    # [STOP TOKENS] 태그가 닫히면 생성을 멈춰 속도를 높입니다.
    STOP_TOKENS = ["</output_template>", "<end_of_turn>", "User:"]

    while True:
        try:
            print(" [HONG] ", end="")
            user_input = input(">> ").strip()

            if not user_input: continue
            if user_input.lower() in ["exit", "quit", "shutdown"]:
                print("\n [ALFRED]: Saving protocols... Goodbye.")
                break

            # --- Phase 1: Routing ---
            router_prompt = engine.compile_router_prompt(user_input)
            router_res = llm.create_completion(
                prompt=router_prompt, max_tokens=128, temperature=0.1, stop=["}"]
            )
            raw_router_output = router_res['choices'][0]['text'] + "}"
            route_data = engine.parse_router_response(raw_router_output)
            category = route_data['category']
            
            print(f" [SYSTEM] Mode: \033[1;36m{category}\033[0m | Reason: \033[33m{route_data['reason']}\033[0m")

            # --- Phase 2: Expert (with RAG) ---
            final_prompt = engine.compile_expert_prompt(user_input, category)
            if not final_prompt: continue

            print(f" [ALFRED]: (Drafting Solution...)\r", end="")
            
            stream = llm.create_completion(
                prompt=final_prompt, max_tokens=4096, temperature=0.7, stream=True,
                stop=STOP_TOKENS
            )

            # 헤더 출력 (태그 대신 예쁜 헤더 사용)
            print(" [ALFRED]: 🧠 [THOUGHT PROCESS]", end="\n", flush=True)
            
            generated_output = ""
            for output in stream:
                chunk = output['choices'][0]['text']
                
                # [VISUAL FILTER] 화면에는 깨끗한 텍스트만!
                display_chunk = clean_display_text(chunk)
                
                print(display_chunk, end="", flush=True)
                generated_output += chunk # 저장은 원본 그대로 (감사관을 위해)
            
            print("\n")

            # --- Phase 3: Audit & Save ---
            final_response_raw = generated_output

            if category == "CODE_DEV":
                print(f" [SYSTEM] Auditing Code Integrity...", end="", flush=True)
                auditor_prompt = engine.compile_auditor_prompt(user_input, generated_output)
                audit_res = llm.create_completion(
                    prompt=auditor_prompt, max_tokens=1024, temperature=0.1,
                    stop=["<end_of_turn>"]
                )
                audit_text = audit_res['choices'][0]['text']
                
                if "[FAIL]" in audit_text:
                    print(f"\r [SYSTEM] \033[1;31mAUDIT FAILED. CORRECTING...\033[0m")
                    # 감사관 출력도 필터링
                    print(f" [AUDITOR]: 🧠 [THOUGHT PROCESS]\n{clean_display_text(audit_text)}")
                    final_response_raw = audit_text
                else:
                    print(f"\r [SYSTEM] \033[1;32mAUDIT PASSED.\033[0m")

            print("-" * 60 + "\n")
            
            # [MEMORY SAVE] 저장할 때 태그를 지울지 말지 결정
            # (RAG 검색 품질을 위해 태그를 지우고 저장하는 것을 추천합니다)
            if engine.memory:
                clean_memory = clean_display_text(final_response_raw)
                engine.memory.save_turn(user_input, clean_memory)

        except KeyboardInterrupt:
            print("\n\n [SYSTEM] Interrupted.")
            break
        except Exception as e:
            print(f"\n [ERROR] Runtime Exception: {e}")

if __name__ == "__main__":
    main_loop()