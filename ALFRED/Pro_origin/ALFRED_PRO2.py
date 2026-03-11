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
# 모델 경로 확인 (사용자 환경에 맞게 수정 필요할 수 있음)
MODEL_PATH = os.path.join(BASE_DIR, "model", "gemma-2-9b-it-Q4_K_M.gguf")
PROMPT_DIR = os.path.join(BASE_DIR, "PROMPT")

# [UI 필터]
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

# [안전한 멀티라인 입력 함수]
def get_multiline_input():
    """ 
    사용자가 '\"\"\"' (따옴표 3개)로 시작하면 멀티라인 모드로 진입합니다.
    종료하려면 새로운 줄에 ':END'를 입력해야 합니다.
    """
    first_line = input(">> ").strip()
    
    # 멀티라인 모드 감지
    if first_line.startswith('"""'):
        print("   [MULTI-LINE MODE] Paste your code. Type ':END' on a new line to finish.")
        lines = []
        
        # 첫 줄에 내용이 있으면 추가
        if len(first_line) > 3: 
            lines.append(first_line[3:])
            
        while True:
            line = input(".. ")
            if line.strip().upper() == ':END':
                break
            lines.append(line)
        return "\n".join(lines)
    
    return first_line

# === [2. 초기화 (최적화 적용)] ===
def system_init():
    os.system('cls' if os.name == 'nt' else 'clear')
    print("================================================================")
    print("          BATCOMPUTER SYSTEM - ALFRED V4.6 (SPEED OPTIMIZED)    ")
    print("================================================================")
    print(f" [TARGET HARDWARE]: NVIDIA RTX 4050 (Local)")
    print(f" [ENGINE CORE]    : Router -> Expert(RAG) -> Auditor")
    print(f" [OPTIMIZATION]   : Flash Attention + KV Cache Quant (Q8_0)")
    print("----------------------------------------------------------------")

    engine = AlfredEngine(prompt_dir=PROMPT_DIR)

    print(" [SYSTEM] Loading Neural Network Weights (Applying Genius Hacks)...")
    try:
        llm = Llama(
            model_path=MODEL_PATH,
            n_gpu_layers=-1,      # 모든 레이어를 GPU로 (VRAM 허용 범위 내)
            
            # [GENIUS HACK 1: 등가교환] 
            # 긴 기억(8192)을 포기하고 속도와 VRAM 공간을 확보(2048)
            n_ctx=2048,           
            
            # [GENIUS HACK 2: 기억 압축]
            # FP16 대신 8비트로 대화 맥락 저장 -> VRAM 획기적 절약 -> 레이어 오프로딩 방지
            type_k=8,        
            type_v=8,        
            
            # [GENIUS HACK 3: 초광속 연산]
            # 최신 GPU(40번대) 전용 가속 기능 활성화
            flash_attn=True,      
            
            n_batch=512,          # 배치 사이즈 증량 (Flash Attn 효율 증대)
            verbose=False
        )
        print(" [SYSTEM] Neural Network Active. High-Speed Mode Online.")
    except Exception as e:
        print(f" [CRITICAL] Model Load Failed: {e}")
        print(" [TIP] If 'flash_attn' fails, update llama-cpp-python or set it to False.")
        sys.exit(1)

    return engine, llm

# === [3. 메인 루프] ===
def main_loop():
    engine, llm = system_init()
    
    print("\n [ALFRED]: Optimization protocols applied. Ready for rapid response.\n")

    STOP_TOKENS = ["</output_template>", "<end_of_turn>", "User:"]

    while True:
        try:
            print(" [HONG] ", end="")
            
            # 멀티라인 입력 받기
            user_input = get_multiline_input().strip()

            if not user_input: continue
            if user_input.lower() in ["exit", "quit", "shutdown"]:
                print("\n [ALFRED]: Saving protocols... Goodbye.")
                break

            # --- Phase 1: Routing ---
            # 라우터는 매우 짧으므로 빠르게 처리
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
            
            # 스트리밍 생성 (가속화된 속도 체감 구간)
            stream = llm.create_completion(
                prompt=final_prompt, max_tokens=2048, temperature=0.7, stream=True,
                stop=STOP_TOKENS
            )

            print(" [ALFRED]: 🧠 [THOUGHT PROCESS]", end="\n", flush=True)
            
            generated_output = ""
            for output in stream:
                chunk = output['choices'][0]['text']
                display_chunk = clean_display_text(chunk)
                print(display_chunk, end="", flush=True)
                generated_output += chunk
            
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
                    print(f" [AUDITOR]: 🧠 [THOUGHT PROCESS]\n{clean_display_text(audit_text)}")
                    final_response_raw = audit_text
                else:
                    print(f"\r [SYSTEM] \033[1;32mAUDIT PASSED.\033[0m")

            print("-" * 60 + "\n")
            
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