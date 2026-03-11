import os
import sys
from huggingface_hub import hf_hub_download

# ==========================================
# [설정 영역]
# ==========================================

# 1. 경로 설정 수정
# os.getcwd()는 현재 위치를 가져오고, os.path.join으로 'model' 폴더와 합칩니다.
BASE_DIR = os.getcwd()
DOWNLOAD_PATH = os.path.join(BASE_DIR, "model") 

# 2. 대상 모델 저장소 ID (Hugging Face Repo ID)
# [중요] 실제 존재하는 저장소 ID로 변경해야 합니다.
# 2025년 12월 기준, 가장 신뢰할 수 있는 양자화 업로더 예시를 주석으로 남깁니다.
# 예: "google/gemma-3-4b-it-GGUF" (추정) 또는 공식 "google/gemma-3-4b-it-GGUF"
REPO_ID = "unsloth/gemma-3-4b-it-GGUF" 

# 3. 파일명
FILENAME = "gemma-3-4b-it-Q4_K_M.gguf"

# ==========================================
# [실행 영역]
# ==========================================

def download_alfred_brain():
    print(f"\n[ALFRED]: 시스템 초기화 중...")
    print(f" - 현재 위치: {BASE_DIR}")
    print(f" - 저장 경로: {DOWNLOAD_PATH}")
    print(f" - 다운로드 대상: {REPO_ID} / {FILENAME}")

    # 경로 생성
    if not os.path.exists(DOWNLOAD_PATH):
        try:
            os.makedirs(DOWNLOAD_PATH)
            print(f"[ALFRED]: 'model' 폴더가 없어 새로 생성했습니다.")
        except OSError as e:
            print(f"[오류]: 폴더 생성 실패. 권한을 확인하세요. {e}")
            return

    print("\n[ALFRED]: Hugging Face 서버에 접속하여 '두뇌'를 전송받습니다...")
    print("(주의: REPO_ID가 정확하지 않으면 404 오류가 발생합니다)")

    try:
        downloaded_model_path = hf_hub_download(
            repo_id=REPO_ID,
            filename=FILENAME,
            local_dir=DOWNLOAD_PATH,
            local_dir_use_symlinks=False 
        )
        print(f"\n[ALFRED]: 다운로드 완료! 성공적으로 설치되었습니다.")
        print(f"[경로]: {downloaded_model_path}")

    except Exception as e:
        print(f"\n[치명적 오류]: 다운로드 실패.")
        print(f"에러 메시지: {e}")
        print("\n[해결 가이드]:")
        print("1. 'REPO_ID'가 Hugging Face 웹사이트에 실제 존재하는지 확인하십시오.")
        print("2. 'FILENAME'이 해당 저장소의 'Files and versions' 탭에 있는지 확인하십시오.")

if __name__ == "__main__":
    download_alfred_brain()