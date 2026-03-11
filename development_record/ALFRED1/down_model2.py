import os
from huggingface_hub import hf_hub_download

# [설정 구역]
# 저장할 폴더 경로 (원하시는 경로로 수정 가능합니다)
BASE_DIR = os.getcwd()
DOWNLOAD_DIR = os.path.join(BASE_DIR, "models") 

# 다운로드할 모델 정보 리스트
# 주인님의 VRAM 6GB에 최적화된 Q4_K_M (4비트 중간) 버전을 선택했습니다.
models_to_download = [
    {
        "name": "Qwen 2.5 Coder 7B",
        "repo_id": "Qwen/Qwen2.5-Coder-7B-Instruct-GGUF",
        "filename": "qwen2.5-coder-7b-instruct-q4_k_m.gguf"
    },
    {
        "name": "EXAONE 3.0 7.8B",
        # EXAONE은 공식 GGUF가 없으므로 가장 신뢰도 높은 Bartowski의 양자화 버전을 사용합니다.
        "repo_id": "bartowski/EXAONE-3.0-7.8B-Instruct-GGUF", 
        "filename": "EXAONE-3.0-7.8B-Instruct-Q4_K_M.gguf"
    },
    {
    "name": "Aya Expanse 8B",
    "repo_id": "bartowski/aya-expanse-8b-GGUF",
    "filename": "aya-expanse-8b-Q4_K_M.gguf"
    }
]

def download_model(model_info):
    print(f"--- [{model_info['name']}] 다운로드 시작 ---")
    print(f"저장소: {model_info['repo_id']}")
    print(f"파일명: {model_info['filename']}")
    
    try:
        file_path = hf_hub_download(
            repo_id=model_info['repo_id'],
            filename=model_info['filename'],
            local_dir=DOWNLOAD_DIR,
            local_dir_use_symlinks=False  # 실제 파일을 다운로드 (심볼릭 링크 아님)
        )
        print(f"다운로드 완료. 저장 위치: {file_path}\n")
    except Exception as e:
        print(f"다운로드 실패: {e}\n")

if __name__ == "__main__":
    # 저장 폴더가 없으면 생성
    if not os.path.exists(DOWNLOAD_DIR):
        os.makedirs(DOWNLOAD_DIR)
        
    print(f"배트 컴퓨터 모델 다운로드 프로토콜을 시작합니다...\n저장 경로: {os.path.abspath(DOWNLOAD_DIR)}\n")
    
    for model in models_to_download:
        download_model(model)
        
    print("모든 작업이 종료되었습니다.")