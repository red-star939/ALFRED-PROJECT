import os
import sys
import pypdf
from llama_cpp import Llama
from preprocessor import TextPreprocessor

class ExaoneTranslator:
    def __init__(self, model_folder: str):
        self.preprocessor = TextPreprocessor()
        
        # 모델 파일명 설정
        model_filename = "EXAONE-3.0-7.8B-Instruct-Q4_K_M.gguf"
        self.model_path = os.path.join(model_folder, model_filename)

        # 모델 경로 검증
        if not os.path.exists(self.model_path):
            print(f"[!] 모델 파일을 찾을 수 없습니다: {self.model_path}")
            sys.exit(1)

        print(f"[*] EXAONE 3.0 모델 로딩 중... ({model_filename})")
        print("    -> GPU 레이어 할당 및 메모리 적재 중..")

        # Llama-cpp 모델 초기화
        try:
            self.llm = Llama(
                model_path=self.model_path,
                n_ctx=4096,       # 컨텍스트 윈도우 (논문 요약엔 4096이면 충분)
                n_gpu_layers=-1,  # -1은 가능한 모든 레이어를 GPU에 올림 (GPU 필수)
                verbose=False     # 잡다한 로딩 로그 숨김
            )
            print("    [V] 모델 로드 완료")
        except Exception as e:
            print(f"    [!] 모델 로드 실패: {e}")
            print("    (팁: llama-cpp-python이 제대로 설치되었는지, GPU 메모리가 충분한지 확인하세요)")
            sys.exit(1)

    def translate(self, text: str) -> str:
        """
        EXAONE 모델에게 번역을 요청합니다.
        """
        if not text: return ""

        # EXAONE을 위한 시스템 프롬프트 (학술 번역가 페르소나)
        system_prompt = (
            "You are a professional academic translator. "
            "Translate the following English text into natural and formal Korean. "
            "Do not explain, just provide the translation."
        )

        try:
            # Chat Completion API 사용 (Instruct 모델 형식 자동 처리)
            response = self.llm.create_chat_completion(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": text}
                ],
                temperature=0.1, # 번역이므로 창의성보다는 정확성(낮은 온도)
                max_tokens=2048  # 출력 길이 제한
            )
            
            return response['choices'][0]['message']['content']
        
        except Exception as e:
            return f"[!] 번역 생성 중 에러: {e}"

# --- 실행부 ---
if __name__ == "__main__":
    # 1. 모델 경로 지정 (주인님이 알려주신 절대 경로)
    # Python 문자열에서 역슬래시(\)는 이스케이프 문자이므로 raw string(r"...") 사용
    MODEL_DIR = r"C:\Users\USER\Desktop\ALFRED\models"
    
    # 2. 번역기 인스턴스 생성
    translator = ExaoneTranslator(model_folder=MODEL_DIR)
    
    # 3. 문서 선택 (preprocessor와 동일한 로직)
    target_dir = "batcomputer_knowledge"
    if not os.path.exists(target_dir):
        os.makedirs(target_dir)

    pdf_files = [f for f in os.listdir(target_dir) if f.lower().endswith('.pdf')]
    
    if not pdf_files:
        print(f"\n[!] '{target_dir}' 폴더에 PDF 파일이 없습니다.")
    else:
        print(f"\n{'='*10} 문서 선택 {'='*10}")
        for idx, filename in enumerate(pdf_files, 1):
            print(f"[{idx}] {filename}")
        print("="*30)

        try:
            user_input = input("\n[*] 번역할 문서 번호를 입력하세요: ")
            idx = int(user_input) - 1
            
            if 0 <= idx < len(pdf_files):
                selected_file = pdf_files[idx]
                filepath = os.path.join(target_dir, selected_file)
                
                print(f"\n[*] 분석 및 번역 시작: {selected_file}")
                print("-" * 60)

                # PDF 읽기
                reader = pypdf.PdfReader(filepath)
                raw_text = ""
                for i in range(min(2, len(reader.pages))):
                    raw_text += reader.pages[i].extract_text()

                # 전처리 (v2.6)
                clean_abstract = translator.preprocessor.extract_abstract(raw_text)
                print(f"[원문 요약 길이: {len(clean_abstract)}자]")
                
                # 번역 실행
                print("[*] EXAONE이 번역 중입니다...")
                korean_text = translator.translate(clean_abstract)

                print("-" * 60)
                print(f"[EXAONE 3.0 번역 결과]")
                print("-" * 60)
                print(korean_text)
                print("-" * 60)

            else:
                print("[!] 잘못된 번호입니다.")
        except ValueError:
            print("[!] 숫자를 입력해주세요.")
        except Exception as e:
            print(f"[!] 오류 발생: {e}")