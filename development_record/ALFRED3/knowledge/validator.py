import os
import shutil
import glob
from llama_cpp import Llama

# === [설정 및 경로 자동 보정] ===
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

# 1. 지식 저장소 경로
KNOWLEDGE_ROOT = os.path.join(CURRENT_DIR, "batcomputer_knowledge")
QUARANTINE_DIR = os.path.join(KNOWLEDGE_ROOT, "quarantine")
VERIFIED_DIR = os.path.join(KNOWLEDGE_ROOT, "verified")
TRASH_DIR = os.path.join(KNOWLEDGE_ROOT, "trash")

# 2. 모델 경로 찾기 (스마트 탐색)
MODEL_FILENAME = "gemma-2-9b-it-Q4_K_M.gguf"
MODEL_PATH = os.path.join(CURRENT_DIR, "model", MODEL_FILENAME)
if not os.path.exists(MODEL_PATH):
    PROJECT_ROOT = os.path.dirname(CURRENT_DIR)
    MODEL_PATH = os.path.join(PROJECT_ROOT, "model", MODEL_FILENAME)

def initialize_structure():
    """기본 루트 폴더만 생성 (하위 구조는 파일 이동 시 동적 생성)"""
    print(" [SYSTEM] Checking Knowledge Base Structure...")
    created = False
    for path in [QUARANTINE_DIR, VERIFIED_DIR, TRASH_DIR]:
        if not os.path.exists(path):
            os.makedirs(path)
            print(f"    [+] Created root: {os.path.basename(path)}")
            created = True
    if not created:
        print("    [V] Root directories ready.")
    print("-" * 60)

def load_llm():
    print(f" [SYSTEM] Loading Validator AI from:\n          {MODEL_PATH}")
    if not os.path.exists(MODEL_PATH):
        print(f" [CRITICAL ERROR] Model not found.")
        return None
    try:
        return Llama(model_path=MODEL_PATH, n_gpu_layers=-1, n_ctx=4096, verbose=False)
    except Exception as e:
        print(f" [ERROR] Model load failed: {e}")
        return None

def evaluate_document(llm, text_content):
    preview = text_content[:1500]
    prompt = f"""<start_of_turn>user
You are a strict 'Knowledge Auditor'. Review the following text snippet gathered from the web.
Determine if this is useful, informative, and technical content suitable for a supercomputer's database.

Reject if:
- It contains mostly error messages (403 Forbidden, Access Denied).
- It is too short or empty.
- It is purely promotional or spam.
- It is a login page or cookie consent form.

Text Snippet:
\"\"\"
{preview}
\"\"\"

Reply with ONLY one word: "KEEP" if it is good knowledge, or "DISCARD" if it is garbage.<end_of_turn>
<start_of_turn>model
Decision:"""

    try:
        output = llm.create_completion(prompt=prompt, max_tokens=10, temperature=0.1)
        return "KEEP" in output['choices'][0]['text'].strip().upper()
    except:
        return False

# [NEW] 구조를 유지하며 파일 이동하는 함수
def preserve_move(file_path, target_root_dir):
    try:
        # 1. 격리구역 기준 상대 경로 계산 (예: GitHub\2024\paper.txt)
        relative_path = os.path.relpath(file_path, QUARANTINE_DIR)
        
        # 2. 목적지 전체 경로 생성
        target_path = os.path.join(target_root_dir, relative_path)
        
        # 3. 목적지 폴더가 없으면 생성 (예: verified\GitHub\2024)
        target_folder = os.path.dirname(target_path)
        if not os.path.exists(target_folder):
            os.makedirs(target_folder)
            
        # 4. 파일 이동
        shutil.move(file_path, target_path)
        return True
    except Exception as e:
        print(f"    [!] Move failed: {e}")
        return False

def run_validation():
    print("================================================================")
    print("          KNOWLEDGE VALIDATOR (STRUCTURE MIRRORING)             ")
    print("================================================================")
    
    initialize_structure()
    
    print(f" [SOURCE] Scanning: {QUARANTINE_DIR}")
    files = glob.glob(os.path.join(QUARANTINE_DIR, "**", "*.txt"), recursive=True)
    
    if not files:
        print(" [SYSTEM] Quarantine is empty.")
        return

    llm = load_llm()
    if not llm: return

    print(f" [SYSTEM] {len(files)} documents queued for audit.\n")
    
    stats = {"verified": 0, "rejected": 0, "error": 0}

    for file_path in files:
        filename = os.path.basename(file_path)
        try:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
            
            # [1차 필터] 너무 짧음 -> 쓰레기통 (구조 유지)
            if len(content.strip()) < 200:
                print(f" [AUTO-TRASH] Too short: {filename[:20]}...")
                preserve_move(file_path, TRASH_DIR)
                stats["rejected"] += 1
                continue

            # [2차 필터] AI 판단
            print(f" [AUDIT] Analyzing: {filename[:20]}...", end="", flush=True)
            is_valid = evaluate_document(llm, content)
            
            if is_valid:
                print(f"\r [PASSED] \033[1;32mVERIFIED\033[0m: {filename[:20]}...")
                preserve_move(file_path, VERIFIED_DIR)
                stats["verified"] += 1
            else:
                print(f"\r [FAILED] \033[1;31mREJECTED\033[0m: {filename[:20]}...")
                preserve_move(file_path, TRASH_DIR)
                stats["rejected"] += 1
                
        except Exception as e:
            print(f"\r [ERROR] Processing {filename}: {e}")
            stats["error"] += 1

    print("\n" + "="*60)
    print(f" [REPORT] Verified: {stats['verified']} | Rejected: {stats['rejected']} | Errors: {stats['error']}")
    print(f" [NEXT] Run 'train_memory.py'. It will recursively load from: {VERIFIED_DIR}")

if __name__ == "__main__":
    run_validation()