import os
import pypdf
from deep_translator import GoogleTranslator

class DocumentTranslator:
    def __init__(self, target_dir: str = "batcomputer_knowledge"):
        self.target_dir = target_dir
        self.translator = GoogleTranslator(source='auto', target='ko')
        
        # 번역 결과 저장 폴더 (선택 사항)
        self.output_dir = os.path.join(target_dir, "translated_summaries")
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def get_pdf_files(self):
        """폴더 내의 모든 PDF 파일 목록을 가져옵니다."""
        if not os.path.exists(self.target_dir):
            print(f"[!] 경고: '{self.target_dir}' 폴더가 없습니다. 먼저 논문을 수집해주세요.")
            return []
            
        files = [f for f in os.listdir(self.target_dir) if f.lower().endswith('.pdf')]
        return files

    def extract_text_from_pdf(self, filename: str, pages: int = 1) -> str:
        """
        PDF의 첫 N페이지 텍스트를 추출합니다.
        (논문의 핵심은 보통 1페이지에 다 있습니다)
        """
        filepath = os.path.join(self.target_dir, filename)
        text_content = ""
        
        try:
            reader = pypdf.PdfReader(filepath)
            # 요청한 페이지 수만큼, 혹은 전체 페이지 수만큼 반복
            max_pages = min(pages, len(reader.pages))
            
            for i in range(max_pages):
                page = reader.pages[i]
                text_content += page.extract_text() + "\n"
                
            return text_content
        except Exception as e:
            print(f"[!] PDF 읽기 실패 ({filename}): {e}")
            return ""

    def translate_content(self, text: str) -> str:
        """
        추출된 텍스트를 번역합니다.
        (너무 길면 3000자로 자릅니다 - 무료 번역 API 한계 고려)
        """
        if not text.strip():
            return "내용 없음"
            
        try:
            # 텍스트 전처리 (불필요한 공백 제거)
            clean_text = text.replace('\n', ' ').replace('  ', ' ')
            
            # 길이 제한 (안전하게 3000자)
            target_text = clean_text[:3000]
            
            return self.translator.translate(target_text)
        except Exception as e:
            return f"번역 에러: {e}"

# --- 실행부 ---
if __name__ == "__main__":
    worker = DocumentTranslator()
    
    # 1. 파일 목록 확인
    pdf_files = worker.get_pdf_files()
    print(f"[*] '{worker.target_dir}' 폴더에서 {len(pdf_files)}개의 문서를 발견했습니다.\n")
    
    # 2. 순차적 번역 처리
    for idx, pdf_file in enumerate(pdf_files, 1):
        print(f"[{idx}] 처리 중: {pdf_file}")
        
        # 텍스트 추출 (첫 1페이지만)
        raw_text = worker.extract_text_from_pdf(pdf_file, pages=1)
        
        if raw_text:
            print("    -> 텍스트 추출 완료. 번역을 시작합니다...")
            translated_text = worker.translate_content(raw_text)
            
            # 결과 출력 (너무 기니까 앞부분만 보여줌)
            print("-" * 50)
            print(f"[번역 요약] {pdf_file}")
            print("-" * 50)
            print(translated_text[:300] + "...\n(지면 관계상 중략)") 
            print("-" * 50 + "\n")
            
            # (선택 사항) 번역 결과를 텍스트 파일로 저장하려면 아래 주석 해제
            # save_path = os.path.join(worker.output_dir, pdf_file.replace('.pdf', '.txt'))
            # with open(save_path, 'w', encoding='utf-8') as f:
            #     f.write(translated_text)
            
        else:
            print("    [!] 텍스트를 추출할 수 없습니다. (이미지 기반 PDF일 가능성 있음)")