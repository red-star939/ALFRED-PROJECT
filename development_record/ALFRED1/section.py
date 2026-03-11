import fitz  # PyMuPDF
import re
import os

class SectionSplitter:
    def __init__(self):
        # 1. 물리적 제거 영역 (상하단 여백)
        self.header_margin = 60  
        self.footer_margin = 60
        
        # 2. 노이즈 필터링 패턴 (이전과 동일)
        self.noise_patterns = [
            r'\S+@\S+', r'http[s]?://\S+', r'arXiv:\S+', r'^\d{1,3}$',
            r'VOL\.\s?\d+', r'Figure\s?\d+', r'Table\s?\d+', r'©|Copyright'
        ]
        
        # 3. [NEW] 섹션 헤더로 의심되는 키워드
        # (이 키워드가 포함되고 짧은 줄이면 헤더로 간주)
        self.header_keywords = [
            "introduction", "related work", "method", "methodology", 
            "experiments", "results", "discussion", "conclusion", "abstract"
        ]

    def is_noise(self, text):
        """노이즈 판별"""
        for pattern in self.noise_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        words = text.split()
        if len(words) < 5 and not text.strip().endswith(('.', '!', '?')):
            # 단어가 적은데 마침표도 없으면 노이즈일 수 있음.
            # 하지만 헤더일 수도 있으므로 여기서 바로 True를 반환하지 않고,
            # is_header 함수에서 별도로 처리하게 함.
            return False 
        return False

    def is_header_candidate(self, text):
        """
        [핵심 로직] 이 텍스트 블록이 '섹션 제목'인지 판단합니다.
        조건:
        1. 길이가 짧아야 함 (단어 10개 미만 or 글자수 50자 미만)
        2. 마침표(.)로 끝나지 않아야 함 (문장이 아니라는 증거)
        3. 숫자로 시작하거나(1. Introduction), 주요 키워드를 포함해야 함
        """
        text = text.strip()
        words = text.split()
        
        # 조건 1: 길이가 너무 길면 제목이 아님
        if len(words) > 10:
            return False
            
        # 조건 2: 문장 부호로 끝나면 제목이 아님 (문장임)
        if text.endswith(('.', ':', '!', '?')):
            return False
            
        # 조건 3: 내용적 특징 확인
        # A. 숫자로 시작하는 패턴 (1. 서론, I. Introduction)
        if re.match(r'^(?:\d+\.?|I+V?\.?)\s+', text):
            return True
            
        # B. 주요 키워드 포함 (대소문자 무시)
        text_lower = text.lower()
        if any(kw in text_lower for kw in self.header_keywords):
            return True
            
        # C. (옵션) 아주 짧고 모든 글자가 대문자인 경우 (ABSTRACT 등)
        if text.isupper() and len(words) < 5:
            return True

        return False

    def clean_text_block(self, text):
        text = text.replace('\n', ' ')
        text = re.sub(r'(\w+)-\s+(\w+)', r'\1\2', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def extract_sections(self, filepath):
        if not os.path.exists(filepath):
            return {}

        doc = fitz.open(filepath)
        
        # 결과 저장소: { "Abstract": "내용...", "1. Introduction": "내용..." }
        sections = {}
        current_section_title = "Abstract" # 첫 부분은 무조건 Abstract로 가정 (또는 Prologue)
        current_content = []
        
        print(f"[*] Analyzing structure: {os.path.basename(filepath)}")

        # 1페이지~3페이지만 분석 (보통 서론은 초반에 있으므로)
        for page_num in range(min(3, len(doc))):
            page = doc.load_page(page_num)
            rect = page.rect
            clip_rect = fitz.Rect(0, self.header_margin, rect.width, rect.height - self.footer_margin)
            blocks = page.get_text("blocks", clip=clip_rect, sort=True)

            for b in blocks:
                if b[6] != 0: continue # 이미지 제외
                
                raw_text = b[4]
                clean_text = self.clean_text_block(raw_text)
                
                if not clean_text: continue
                
                # 노이즈 필터링 (단, 헤더 후보는 살려둠)
                if self.is_noise(clean_text) and not self.is_header_candidate(clean_text):
                    continue
                
                # --- [섹션 전환 로직] ---
                if self.is_header_candidate(clean_text):
                    # 1. 지금까지 모은 내용을 이전 섹션에 저장
                    if current_content:
                        merged_text = " ".join(current_content)
                        # 내용이 너무 짧으면(노이즈) 저장 안 함
                        if len(merged_text) > 50: 
                            sections[current_section_title] = merged_text
                    
                    # 2. 새로운 섹션 시작
                    current_section_title = clean_text # 제목 업데이트
                    current_content = [] # 내용 초기화
                    print(f"    [+] Found Section: {current_section_title}")
                else:
                    # 헤더가 아니면 내용에 추가
                    current_content.append(clean_text)
        
        # 마지막 섹션 저장
        if current_content:
            sections[current_section_title] = " ".join(current_content)

        return sections

# --- 실행부 ---
if __name__ == "__main__":
    target_dir = "batcomputer_knowledge"
    if not os.path.exists(target_dir): target_dir = "."
    
    pdf_files = [f for f in os.listdir(target_dir) if f.lower().endswith('.pdf')]
    
    if pdf_files:
        splitter = SectionSplitter()
        
        # 첫 번째 파일로 테스트
        test_file = os.path.join(target_dir, pdf_files[0])
        result = splitter.extract_sections(test_file)
        
        print(f"\n{'='*10} 섹션 분리 결과 {'='*10}")
        for title, content in result.items():
            print(f"\n[[ {title} ]]")
            # 내용이 너무 길면 앞부분만 출력
            preview = content[:200] + "..." if len(content) > 200 else content
            print(preview)
            print("-" * 30)