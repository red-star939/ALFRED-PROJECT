import fitz  # PyMuPDF
import re
import os

class ContentExtractor:
    def __init__(self):
        # 1. 물리적 제거 영역 (상하단 여백)
        self.header_margin = 60  
        self.footer_margin = 60
        
        # 2. 노이즈 필터링 패턴
        self.noise_patterns = [
            r'\S+@\S+',                   # 이메일
            r'http[s]?://\S+',            # URL
            r'arXiv:\S+',                 # arXiv ID
            r'^\d{1,3}$',                 # 단순 페이지 번호
            r'VOL\.\s?\d+',               # Volume
            r'Figure\s?\d+',              # 그림 캡션
            r'Table\s?\d+',               # 표 캡션
            r'©|Copyright',               # 저작권
        ]
        self.min_words = 5
        
        # [NEW] 3. 추출을 강제 종료할 키워드 (대소문자 무시)
        # 이 단어들이 '단독'으로 등장하면 문서의 끝으로 간주합니다.
        self.stop_keywords = [
            "references", 
            "bibliography", 
            "referencias",
            "참고문헌", 
            "참고 문헌"
        ]

    def parse_page_range(self, selection_str, total_pages):
        """페이지 범위 파싱 (이전과 동일)"""
        selection_str = selection_str.strip().lower()
        if not selection_str or selection_str == 'all':
            return list(range(total_pages))

        selected_pages = set()
        parts = selection_str.split(',')
        
        for part in parts:
            part = part.strip()
            if '-' in part:
                try:
                    start, end = map(int, part.split('-'))
                    start = max(1, start) - 1
                    end = min(total_pages, end) - 1
                    selected_pages.update(range(start, end + 1))
                except ValueError:
                    continue
            else:
                try:
                    num = int(part)
                    if 1 <= num <= total_pages:
                        selected_pages.add(num - 1)
                except ValueError:
                    continue
        
        return sorted(list(selected_pages))

    def is_noise(self, text):
        """노이즈 패턴 검사"""
        for pattern in self.noise_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        words = text.split()
        if len(words) < self.min_words and not text.strip().endswith(('.', '!', '?')):
            return True
        return False

    def check_stop_trigger(self, text):
        """
        [NEW] 해당 텍스트가 '문서의 끝'을 알리는 키워드인지 확인합니다.
        예: "References", "1. Introduction" (X) -> "References" (O)
        """
        text_lower = text.lower().strip()
        
        # 숫자가 앞에 붙을 수도 있음 (예: 12. References)
        # 따라서 숫자와 점을 제거하고 순수 텍스트만 비교
        clean_header = re.sub(r'^[\d\.\s]+', '', text_lower)
        
        if clean_header in self.stop_keywords:
            return True
        return False

    def clean_text_block(self, text):
        text = text.replace('\n', ' ')
        text = re.sub(r'(\w+)-\s+(\w+)', r'\1\2', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def extract_clean_content(self, filepath, page_selection_str="all"):
        if not os.path.exists(filepath):
            return []

        doc = fitz.open(filepath)
        total_pages = len(doc)
        target_pages = self.parse_page_range(page_selection_str, total_pages)
        
        clean_paragraphs = []
        stop_processing = False # [NEW] 전체 중단 플래그

        print(f"[*] Extracting content from: {os.path.basename(filepath)}")

        for page_num in target_pages:
            if stop_processing: 
                break # 이미 References를 만났으면 페이지 루프도 탈출

            page = doc.load_page(page_num)
            rect = page.rect
            clip_rect = fitz.Rect(0, self.header_margin, rect.width, rect.height - self.footer_margin)
            blocks = page.get_text("blocks", clip=clip_rect, sort=True)

            current_paragraph = ""
            
            for b in blocks:
                if b[6] != 0: continue 
                
                raw_text = b[4]
                cleaned_block = self.clean_text_block(raw_text)
                
                if not cleaned_block: continue

                # [NEW] 종료 트리거 확인 (References 등)
                # 블록이 짧고(단어 5개 미만), 키워드와 일치하면 종료
                if len(cleaned_block.split()) < 5 and self.check_stop_trigger(cleaned_block):
                    print(f"    [!] Stop Trigger Detected: '{cleaned_block}' at Page {page_num + 1}")
                    stop_processing = True
                    break # 블록 루프 탈출
                
                if self.is_noise(cleaned_block): continue
                
                # 문단 병합 로직
                if current_paragraph and not current_paragraph.endswith(('.', '!', '?', ':')):
                    current_paragraph += " " + cleaned_block
                else:
                    if current_paragraph:
                        clean_paragraphs.append({
                            "page": page_num + 1,
                            "text": current_paragraph
                        })
                    current_paragraph = cleaned_block
            
            # 페이지 루프가 끝날 때 남은 문단 저장
            if current_paragraph and not stop_processing:
                clean_paragraphs.append({
                    "page": page_num + 1,
                    "text": current_paragraph
                })

        return clean_paragraphs

# --- 실행부 ---
if __name__ == "__main__":
    target_dir = "batcomputer_knowledge"
    if not os.path.exists(target_dir):
        target_dir = "."
        
    pdf_files = [f for f in os.listdir(target_dir) if f.lower().endswith('.pdf')]
    
    if not pdf_files:
        print("[!] PDF 파일이 없습니다.")
    else:
        extractor = ContentExtractor()
        
        for idx, f in enumerate(pdf_files, 1):
            print(f"[{idx}] {f}")
            
        try:
            f_idx = int(input("\n[*] 파일 번호를 선택하세요: ")) - 1
            if 0 <= f_idx < len(pdf_files):
                selected_file = os.path.join(target_dir, pdf_files[f_idx])
                
                page_input = input("[*] 페이지 (Enter=전체): ")
                results = extractor.extract_clean_content(selected_file, page_input)
                
                print(f"\n{'='*10} 전체 추출 결과 {'='*10}")
                if not results:
                    print("[!] 데이터 없음.")
                
                for item in results:
                    # 전체 출력 (제한 없음)
                    print(f"[Page {item['page']}]")
                    print(item['text'])
                    print("-" * 40)
                
                print(f"\n-> 총 {len(results)}개의 정제된 문단을 추출했습니다.")
            else:
                print("[!] 잘못된 번호입니다.")
        except ValueError:
            print("[!] 숫자를 입력해주세요.")