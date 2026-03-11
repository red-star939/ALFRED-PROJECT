import re
import pypdf

class TextPreprocessor:
    def __init__(self):
        self.basic_noise_patterns = [
            r'arXiv:\d+\.\d+v\d+\s+\[.*?\]\s+\d+\s+\w+\s+\d{4}', 
            r'Page \d+ of \d+',
            r'\(cid:\d+\)',
            r'\S+@\S+' 
        ]
        
        self.phrase_blocklist = [
            r'(?:[A-Z][a-z]+\s+){1,5}(?:and|&)\s+(?:[A-Z][a-z]+\s+){1,5}contributed equally to this work[\.,]?',
            r'contributed equally to this work[\.,]?',
            r'Corresponding author[\.,]?',
            r'Preprint\. Under review\.', 
            r'Under review\.',
            r'Submitted to.*',
            r'© \d{4}.*',
            r'All rights reserved.*'
        ]
        
        self.url_pattern = r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'

        # [NEW] 종료 지점 마커 강화 (깨진 글자 대응)
        # 우선순위: Keywords -> 깨진 Intro -> 정상 Intro
        self.end_markers = [
            # 1. Keywords 계열
            r'(?:\n|\r|\.)\s*Keywords[:\s]',
            r'(?:\n|\r|\.)\s*Key\s+words[:\s]',
            r'(?:\n|\r|\.)\s*Index\s+Terms[:\s]',
            
            # 2. [핵심 수정] 깨진 Introduction (I NTRODUCTION) 대응
            # (?:1\.?|I\.?|1)? : 앞에 숫자나 로마자가 있을 수도 있고 없을 수도 있음
            # \s* : 공백
            # I\s+NTRODUCTION : I와 NTRODUCTION 사이에 공백이 낀 경우
            r'(?:\n|\r|\.|^)\s*(?:1\.?|I\.?|1)?\s*I\s+NTRODUCTION',
            
            # 3. 대문자 INTRODUCTION (I와 N이 붙어있는 경우)
            r'(?:\n|\r|\.|^)\s*(?:1\.?|I\.?|1)?\s*INTRODUCTION',
            
            # 4. 일반적인 Introduction (소문자 포함)
            r'(?:\n|\r|\.|^)\s*(?:1\.?|I\.?|1)?\s*Introduction'
        ]

    def remove_captions(self, text: str) -> str:
        caption_pattern = r'(?:Figure|Fig\.|Table)\s*\d+\s*[.:].*?(?:\.|\n)'
        return re.sub(caption_pattern, '', text, flags=re.IGNORECASE)

    def cleanup_tail(self, text: str) -> str:
        text = re.sub(r'\[URL\]\s*$', '[URL].', text)
        text = re.sub(r'(?:available|found|data)\s+at\s*[\.,]?\s*$', '.', text, flags=re.IGNORECASE)
        text = re.sub(r'(\.)\s*\d+\s*$', r'\1', text) 
        text = re.sub(r'\s+\d+\s*$', '', text)
        return text

    def clean_text(self, text: str) -> str:
        if not text: return ""

        for pattern in self.basic_noise_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)

        text = self.remove_captions(text)

        for phrase in self.phrase_blocklist:
            text = re.sub(phrase, '', text, flags=re.IGNORECASE)

        text = re.sub(self.url_pattern, '[URL]', text)
        text = re.sub(r'\[\d+(?:-\d+)?(?:,\s*\d+)*\]', '', text)
        text = re.sub(r'(?<=[a-z])\d+(?=[A-Z])', ' ', text)
        text = re.sub(r'\s\d+(?=[A-Z])', ' ', text)
        text = re.sub(r',\s*\d+\s+(?=[a-z])', ', ', text)

        text = text.replace('\n', ' ')
        text = re.sub(r'(\w+)-\s+(\w+)', r'\1\2', text)
        text = re.sub(r'\s+', ' ', text)

        return text.strip()

    def extract_abstract(self, full_text: str) -> str:
        # 1. Abstract 시작 찾기
        match = re.search(r'abstract', full_text, re.IGNORECASE)
        if not match: return self.clean_text(full_text[:1000])

        start_idx = match.end()
        
        # 시작 부분 노이즈 제거 (Abstract: ...)
        post_header_match = re.search(r'^[\s:\-\.]+', full_text[start_idx:])
        if post_header_match:
            start_idx += post_header_match.end()

        # 2. 종료 마커 탐색
        search_area = full_text[start_idx:]
        best_end_idx = len(search_area)
        found_marker = False

        for marker in self.end_markers:
            # search_area 안에서 마커를 찾음
            end_match = re.search(marker, search_area) # 대소문자 구분 없이 잡으려면 re.IGNORECASE 추가 가능하나, 이번엔 대문자 패턴 명시했으므로 생략 가능. 안전을 위해 추가.
            if end_match:
                if end_match.start() < best_end_idx:
                    best_end_idx = end_match.start()
                    found_marker = True
        
        if not found_marker:
             best_end_idx = min(2000, len(search_area))

        raw_abstract = search_area[:best_end_idx]

        # 3. 정제
        cleaned = self.clean_text(raw_abstract)
        final_polished = self.cleanup_tail(cleaned)

        return final_polished

# --- 테스트 실행부 ---
if __name__ == "__main__":
    import os
    target_dir = "batcomputer_knowledge"
    processor = TextPreprocessor()

    if not os.path.exists(target_dir):
        print(f"[!] Error: '{target_dir}' 폴더가 없습니다.")
        exit()

    pdf_files = [f for f in os.listdir(target_dir) if f.lower().endswith('.pdf')]
    
    if not pdf_files:
        print("[!] Error: 폴더에 PDF 파일이 하나도 없습니다.")
        exit()

    print(f"\n{'='*10} 문서 선택 (v2.8 깨진 헤더 대응) {'='*10}")
    for idx, filename in enumerate(pdf_files, 1):
        print(f"[{idx}] {filename}")
    print("="*30)

    try:
        user_input = input("\n[*] 분석할 문서의 번호를 입력하세요: ")
        if not user_input.isdigit(): raise ValueError("숫자 필요")
            
        file_idx = int(user_input) - 1
        
        if 0 <= file_idx < len(pdf_files):
            selected_file = pdf_files[file_idx]
            filepath = os.path.join(target_dir, selected_file)
            
            print(f"\n[*] 분석 시작: {selected_file}")
            print("-" * 60)
            
            reader = pypdf.PdfReader(filepath)
            raw_text = ""
            for i in range(min(2, len(reader.pages))):
                raw_text += reader.pages[i].extract_text()
            
            clean_abstract = processor.extract_abstract(raw_text)
            
            print("[Abstract 추출 결과]")
            print("-" * 60)
            print(clean_abstract)
            print("-" * 60)
            print(f"-> 끝부분 확인: \"{clean_abstract[-50:]}\"")
            
        else:
            print("[!] 잘못된 번호입니다.")
            
    except Exception as e:
        print(f"[!] 오류 발생: {e}")