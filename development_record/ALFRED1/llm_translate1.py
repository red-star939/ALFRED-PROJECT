import os
import sys
from llama_cpp import Llama

# TextPreprocessor는 이제 텍스트 파일이 정제되어 있으므로 필수는 아니지만, 
# 기존 구조 유지를 위해 import는 남겨두거나 필요 없으면 제거해도 됩니다.
# 여기서는 텍스트 파일 파싱 로직을 직접 구현하여 사용합니다.

class ExaoneTranslator:
    def __init__(self, model_folder: str):
        # 모델 파일명 설정
        model_filename = "EXAONE-3.0-7.8B-Instruct-Q4_K_M.gguf"
        self.model_path = os.path.join(model_folder, model_filename)

        # 모델 경로 검증
        if not os.path.exists(self.model_path):
            print(f"[!] 모델 파일을 찾을 수 없습니다: {self.model_path}")
            sys.exit(1)

        print(f"[*] EXAONE 3.0 모델 로딩 중... ({model_filename})")
        # Llama-cpp 모델 초기화
        try:
            self.llm = Llama(
                model_path=self.model_path,
                n_ctx=4096,       
                n_gpu_layers=-1,  
                verbose=False     
            )
            print("    [V] 모델 로드 완료")
        except Exception as e:
            print(f"    [!] 모델 로드 실패: {e}")
            sys.exit(1)

    def translate(self, text: str) -> str:
        """
        EXAONE 모델에게 번역을 요청합니다.
        """
        if not text: return ""

        # 학술 번역가 페르소나
        system_prompt = (
            "You are a professional academic translator. "
            "Translate the following text into natural and formal Korean. "
            "Focus on accuracy and academic tone. "
            "Do not explain, just provide the translation."
        )

        try:
            response = self.llm.create_chat_completion(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text}
                ],
                temperature=0.1, 
                max_tokens=2048
            )
            return response['choices'][0]['message']['content']
        except Exception as e:
            return f"[!] 번역 생성 중 에러: {e}"

def read_summary_file(filepath: str) -> str:
    """
    저장된 .txt 파일에서 'Abstract / Description' 이후의 본문만 추출합니다.
    """
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            
        # 우리가 저장한 형식을 기준으로 본문만 분리
        # "Abstract / Description:" 또는 "Abstract:" 키워드 찾기
        markers = ["Abstract / Description:", "Abstract:"]
        
        for marker in markers:
            if marker in content:
                # 마커 이후의 텍스트만 리턴 (제목, 날짜 등 메타데이터 제외)
                return content.split(marker)[1].strip()
        
        # 마커가 없으면 전체 반환
        return content
    except Exception as e:
        print(f"[!] 파일 읽기 오류: {e}")
        return ""

def list_directories(path: str) -> list:
    """해당 경로의 폴더 목록만 반환"""
    return [d for d in os.listdir(path) if os.path.isdir(os.path.join(path, d))]

def list_files(path: str) -> list:
    """해당 경로의 .txt 파일 목록만 반환"""
    return [f for f in os.listdir(path) if f.lower().endswith('.txt')]

# --- 실행부 ---
if __name__ == "__main__":
    # 1. 모델 경로 (사용자 환경)
    MODEL_DIR = r"C:\Users\USER\Desktop\ALFRED\models"
    
    # 2. 번역기 인스턴스 생성
    translator = ExaoneTranslator(model_folder=MODEL_DIR)
    
    # 3. 지식 저장소 경로 설정 (summaries 폴더)
    base_knowledge_dir = "batcomputer_knowledge/summaries"
    
    if not os.path.exists(base_knowledge_dir):
        print(f"[!] '{base_knowledge_dir}' 폴더가 없습니다. 먼저 수집하고 실행하세요.")
        sys.exit(0)

    # --- 메인 루프 (폴더 선택) ---
    while True:
        sources = list_directories(base_knowledge_dir)
        
        if not sources:
            print("[!] 표시할 폴더가 없습니다.")
            break
            
        print(f"\n{'='*10} 지식 소스 선택 {'='*10}")
        for idx, source in enumerate(sources, 1):
            print(f"[{idx}] {source}")
        print("[q] 종료")
        print("="*30)

        choice = input("\n[*] 소스 번호를 선택하세요: ").strip()
        
        if choice.lower() == 'q':
            print("시스템을 종료합니다.")
            break
            
        try:
            idx = int(choice) - 1
            if 0 <= idx < len(sources):
                selected_source = sources[idx]
                current_path = os.path.join(base_knowledge_dir, selected_source)
                
                # --- 서브 루프 (연도/파일 선택) ---
                # 폴더 구조가 [Source] -> [Year] -> [File] 일 수도 있고
                # [Source] -> [File] 일 수도 있음. 
                # 여기서는 바로 하위 탐색을 하되, 연도 폴더가 있으면 한 번 더 들어가는 로직 구현
                
                while True:
                    # 현재 경로의 폴더와 파일 확인
                    sub_dirs = list_directories(current_path)
                    files = list_files(current_path)
                    
                    items = sub_dirs + files # 폴더 먼저 보여주고 파일 보여줌
                    
                    print(f"\n{'='*10} 문서 선택: {selected_source} {'='*10}")
                    print("[0] .. (뒤로 가기 / 상위 폴더)")
                    
                    for i, item in enumerate(items, 1):
                        type_mark = "[DIR]" if item in sub_dirs else "[FILE]"
                        print(f"[{i}] {type_mark} {item}")
                    print("="*40)
                    
                    sub_choice = input("\n[*] 번호를 입력하세요: ").strip()
                    
                    if sub_choice == '0':
                        # 만약 연도 폴더 안에 들어와 있다면 상위(소스 선택)로 가기 위해 break
                        # (단순화를 위해 여기선 무조건 소스 선택 화면으로 나감)
                        break
                    
                    try:
                        s_idx = int(sub_choice) - 1
                        if 0 <= s_idx < len(items):
                            selected_item = items[s_idx]
                            full_item_path = os.path.join(current_path, selected_item)
                            
                            # 선택한 것이 폴더(연도)라면 -> 경로 갱신하고 루프 계속
                            if os.path.isdir(full_item_path):
                                current_path = full_item_path
                                continue
                            
                            # 선택한 것이 파일이라면 -> 번역 시작
                            elif os.path.isfile(full_item_path):
                                print(f"\n[*] 내용 분석 중: {selected_item}")
                                content_to_translate = read_summary_file(full_item_path)
                                
                                print(f"[원문 길이: {len(content_to_translate)}자]")
                                print("[*] EXAONE이 번역 중입니다...")
                                
                                translated_text = translator.translate(content_to_translate)
                                
                                print("\n" + "="*60)
                                print(f"[번역 결과] {selected_item}")
                                print("="*60)
                                print(translated_text)
                                print("="*60)
                                
                                input("\n[Enter] 키를 누르면 목록으로 돌아갑니다...")
                                # 번역 후에는 계속 해당 폴더에 머무름
                            
                        else:
                            print("[!] 잘못된 번호입니다.")
                    except ValueError:
                        print("[!] 숫자를 입력해주세요.")

            else:
                print("[!] 잘못된 번호입니다.")
        except ValueError:
            print("[!] 숫자를 입력해주세요.")