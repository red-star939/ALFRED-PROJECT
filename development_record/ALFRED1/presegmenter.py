import fitz  # PyMuPDF 라이브러리
import re
import os
from collections import Counter

class AdvancedStructureScanner:
    def __init__(self):
        # 헤더로 인정할 최소 텍스트 길이와 최대 길이
        self.min_len = 3
        self.max_len = 100
        
        # 제외할 노이즈 (그림 캡션 등)
        self.ignore_patterns = [
            r'^Figure \d+', r'^Fig\.? \d+', r'^Table \d+', 
            r'^Tab\.? \d+', r'arXiv:', r'^\d+$' # 단순 페이지 번호
        ]
        
        # 헤더임을 확신할 수 있는 키워드 패턴 (번호가 없어도 잡기 위함)
        self.header_keywords = [
            "Abstract", "Introduction", "Related Work", "Method", "Methodology",
            "Experiments", "Results", "Discussion", "Conclusion", 
            "References", "Bibliography", "Acknowledgments"
        ]

    def get_body_font_size(self, doc):
        """
        문서 전체를 스캔하여 '본문 폰트 크기'를 통계적으로 추정합니다.
        가장 많이 등장한 폰트 크기가 본문일 확률이 높습니다.
        """
        font_sizes = []
        
        # 속도를 위해 앞쪽 5페이지만 샘플링
        for page_num in range(min(5, len(doc))):
            page = doc.load_page(page_num)
            blocks = page.get_text("dict")["blocks"]
            
            for b in blocks:
                if "lines" in b:
                    for l in b["lines"]:
                        for s in l["spans"]:
                            # 텍스트가 있고 공백이 아니면 사이즈 기록
                            if s["text"].strip():
                                font_sizes.append(round(s["size"], 1))
        
        if not font_sizes:
            return 10.0 # 기본값
            
        # 최빈값(Mode) 반환
        common_size = Counter(font_sizes).most_common(1)[0][0]
        print(f"    [*] 감지된 본문 폰트 크기: {common_size}pt")
        return common_size

    def is_header_candidate(self, span, body_size):
        """
        이 텍스트 조각(span)이 헤더일 가능성이 있는지 시각적으로 판단합니다.
        """
        text = span["text"].strip()
        size = round(span["size"], 1)
        font = span["font"].lower()
        
        if len(text) < self.min_len or len(text) > self.max_len:
            return False

        # 조건 1: 본문보다 폰트가 확연히 큰 경우 (예: +1.5pt 이상)
        if size > body_size + 0.8:
            return True
            
        # 조건 2: 본문과 크기는 비슷하거나 약간 큰데, 'Bold' 속성이 있는 경우
        # (폰트 이름에 bold, black, heavy 등이 포함됨)
        is_bold = any(x in font for x in ["bold", "black", "heavy", "medi"])
        if is_bold and size >= body_size:
            return True
            
        # 조건 3: 대문자로만 구성된 경우 (크기가 본문과 같아도 헤더일 수 있음)
        if text.isupper() and len(text) > 4:
            return True

        return False

    def clean_header_text(self, text):
        """헤더 텍스트 정제"""
        text = text.strip()
        text = text.replace('\n', ' ')
        text = re.sub(r'\s+', ' ', text)
        return text

    def scan_structure(self, filepath):
        if not os.path.exists(filepath):
            return []

        doc = fitz.open(filepath)
        body_size = self.get_body_font_size(doc)
        
        headers = []
        
        for page in doc:
            blocks = page.get_text("dict")["blocks"]
            
            for b in blocks:
                if "lines" not in b: continue
                
                # 블록 단위로 텍스트를 합치되, 헤더 속성이 있는 줄만 골라냄
                for l in b["lines"]:
                    line_text = ""
                    is_line_header = False
                    
                    # 한 줄(Line)은 여러 조각(Span)으로 나뉠 수 있음
                    # 조각 중 하나라도 헤더 조건을 만족하면 그 줄은 헤더 후보
                    for s in l["spans"]:
                        line_text += s["text"] + " "
                        if self.is_header_candidate(s, body_size):
                            is_line_header = True
                    
                    line_text = self.clean_header_text(line_text)
                    
                    if is_line_header and line_text:
                        # [검증 단계] 시각적으로는 헤더 같지만, 내용도 헤더 같은지 2차 검증
                        
                        # 1. 노이즈 패턴 제외 (Figure, Table 등)
                        if any(re.search(pat, line_text, re.IGNORECASE) for pat in self.ignore_patterns):
                            continue
                            
                        # 2. 강력한 헤더 패턴 (숫자로 시작 OR 키워드 포함)
                        # 예: "1. Introduction", "IV. Method", "Abstract"
                        is_valid_content = False
                        
                        # A. 숫자로 시작 (1., 1.1, I., 2)
                        if re.match(r'^(?:\d+\.?|I+V?\.?)\s+', line_text):
                            is_valid_content = True
                        
                        # B. 주요 키워드와 정확히 일치하거나 포함
                        # (대소문자 구분 없이 비교하되, 너무 긴 문장은 제외)
                        if not is_valid_content:
                            for kw in self.header_keywords:
                                # "Introduction" 혹은 "1. Introduction" 형태 허용
                                if kw.lower() in line_text.lower() and len(line_text) < 40:
                                    is_valid_content = True
                                    break
                        
                        if is_valid_content:
                            # 중복 추가 방지 (바로 이전 헤더와 동일하면 스킵)
                            if not headers or headers[-1] != line_text:
                                headers.append(line_text)

        return headers

# --- 실행부 ---
if __name__ == "__main__":
    target_dir = "batcomputer_knowledge"
    
    if not os.path.exists(target_dir):
        print(f"[!] '{target_dir}' 폴더가 없습니다.")
        exit()

    pdf_files = [f for f in os.listdir(target_dir) if f.lower().endswith('.pdf')]
    scanner = AdvancedStructureScanner()
    
    print(f"\n{'='*10} 시각적 구조 분석(Visual Structure Scan) {'='*10}")
    for idx, filename in enumerate(pdf_files, 1):
        print(f"[{idx}] {filename}")
    print("="*30)

    try:
        user_input = input("\n[*] 분석할 문서 번호를 입력하세요: ")
        idx = int(user_input) - 1
        
        if 0 <= idx < len(pdf_files):
            selected_file = pdf_files[idx]
            filepath = os.path.join(target_dir, selected_file)
            
            print(f"\n[*] 스캔 시작: {selected_file}")
            print("-" * 60)
            
            headers = scanner.scan_structure(filepath)
            
            if not headers:
                print("[!] 감지된 섹션이 없습니다. (본문과 제목 폰트가 동일한 특이 케이스일 수 있음)")
            else:
                for i, h in enumerate(headers, 1):
                    print(f"{i}. {h}")
            
            print("-" * 60)
            print(f"-> 총 {len(headers)}개의 섹션을 식별했습니다.")
            
        else:
            print("[!] 잘못된 번호입니다.")
    except Exception as e:
        print(f"[!] 에러 발생: {e}")