import os
import shutil
import glob
from llama_cpp import Llama

# === [설정 및 경로] ===
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
KNOWLEDGE_ROOT = os.path.join(CURRENT_DIR, "batcomputer_knowledge")
QUARANTINE_DIR = os.path.join(KNOWLEDGE_ROOT, "quarantine")
VERIFIED_DIR = os.path.join(KNOWLEDGE_ROOT, "verified")
TRASH_DIR = os.path.join(KNOWLEDGE_ROOT, "trash")

# 모델 경로 찾기
MODEL_FILENAME = "gemma-2-9b-it-Q4_K_M.gguf"
MODEL_PATH = os.path.join(CURRENT_DIR, "model", MODEL_FILENAME)
if not os.path.exists(MODEL_PATH):
    PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
    MODEL_PATH = os.path.join(PROJECT_ROOT, "model", MODEL_FILENAME)

def load_llm():
    print(f" [SYSTEM] Loading Inspector AI from:\n          {MODEL_PATH}")
    if not os.path.exists(MODEL_PATH):
        print(f" [CRITICAL ERROR] Model not found.")
        return None
    try:
        # 컨텍스트를 약간 줄여서 속도 확보
        return Llama(model_path=MODEL_PATH, n_gpu_layers=-1, n_ctx=2048, verbose=False)
    except Exception as e:
        print(f" [ERROR] Model load failed: {e}")
        return None

# [구조 유지 이동 함수]
def preserve_move(file_path, target_root_dir, source_root_dir):
    try:
        # 상대 경로 계산 (예: GitHub\2024\paper.txt)
        relative_path = os.path.relpath(file_path, source_root_dir)
        target_path = os.path.join(target_root_dir, relative_path)
        
        target_folder = os.path.dirname(target_path)
        if not os.path.exists(target_folder):
            os.makedirs(target_folder)
            
        shutil.move(file_path, target_path)
        return True
    except Exception as e:
        print(f"    [!] Move failed: {e}")
        return False

# [이중 검증 로직]
def cross_examine(llm, text_content, mode="RESCUE"):
    preview = text_content[:1500]
    
    if mode == "RESCUE":
        # 쓰레기통에서 보물 찾기 (관대하게)
        prompt = f"""<start_of_turn>user
Review this text discarded as 'trash'.
Verify if it actually contains useful technical code, math, or theories.
Ignore minor formatting errors.

Text:
\"\"\"
{preview}
\"\"\"

Is this ACTUALLY useful? Reply "YES" to rescue it, "NO" to leave it.<end_of_turn>
<start_of_turn>model
Decision:"""
    else:
        # 합격품에서 스파이 색출 (엄격하게)
        prompt = f"""<start_of_turn>user
Review this text accepted as 'verified'.
Check if it is actually spam, empty, or an error message (403/404).
Be very strict.

Text:
\"\"\"
{preview}
\"\"\"

Is this ACTUALLY garbage? Reply "YES" to purge it, "NO" to keep it.<end_of_turn>
<start_of_turn>model
Decision:"""

    try:
        output = llm.create_completion(prompt=prompt, max_tokens=10, temperature=0.1)
        decision = output['choices'][0]['text'].strip().upper()
        return "YES" in decision
    except:
        return False

def run_revalidation():
    print("================================================================")
    print("          KNOWLEDGE CROSS-EXAMINER (2ND STAGE AUDIT)            ")
    print("================================================================")
    
    llm = load_llm()
    if not llm: return

    # === [MISSION 1] RESCUE OPS (Trash -> Verified) ===
    print("\n [MISSION 1] Scanning TRASH for false negatives (Rescue Ops)...")
    trash_files = glob.glob(os.path.join(TRASH_DIR, "**", "*.txt"), recursive=True)
    rescued = 0
    
    for file_path in trash_files:
        filename = os.path.basename(file_path)
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            # 너무 짧은 건 진짜 쓰레기 맞음
            if len(content) < 200: continue

            # "이게 진짜 쓸모 있는가?" -> YES면 구조
            if cross_examine(llm, content, mode="RESCUE"):
                print(f" [RESCUE] \033[1;36mRECOVERED\033[0m: {filename[:20]}...")
                preserve_move(file_path, VERIFIED_DIR, TRASH_DIR)
                rescued += 1
        except: pass
    
    print(f" -> Mission 1 Complete. Rescued {rescued} files.")

    # === [MISSION 2] PURGE OPS (Verified -> Trash) ===
    print("\n [MISSION 2] Scanning VERIFIED for false positives (Purge Ops)...")
    verified_files = glob.glob(os.path.join(VERIFIED_DIR, "**", "*.txt"), recursive=True)
    purged = 0
    
    for file_path in verified_files:
        filename = os.path.basename(file_path)
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()

            # "이게 진짜 쓰레기인가?" -> YES면 숙청
            if cross_examine(llm, content, mode="PURGE"):
                print(f" [PURGE] \033[1;31mDISCARDED\033[0m: {filename[:20]}...")
                preserve_move(file_path, TRASH_DIR, VERIFIED_DIR)
                purged += 1
        except: pass

    print(f" -> Mission 2 Complete. Purged {purged} files.")
    print("================================================================")
    print(" [FINAL] Cross-validation finished. The knowledge base is clean.")

if __name__ == "__main__":
    run_revalidation()