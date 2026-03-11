import re
import pypdf

class TextPreprocessor:
    def __init__(self):
        # 1. 기본 노이즈
        self.basic_noise_patterns = [
            r'arXiv:\d+\.\d+v\d+\s+\[.*?\]\s+\d+\s+\w+\s+\d{4}', 
            r'Page \d+ of \d+',
            r'\(cid:\d+\)',
            r'\S+@\S+' 
        ]
        
        # 2. 문맥 끊는 문구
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

    def remove_captions(self, text: str) -> str:
        caption_pattern = r'(?:Figure|Fig\.|Table)\s*\d+\s*[.:].*?(?:\.|\n)'
        return re.sub(caption_pattern, '', text, flags=re.IGNORECASE)

    def cleanup_tail(self, text: str) -> str:
        """
        꼬리 정제 로직
        """
        text = re.sub(r'\[URL\]\s*$', '[URL].', text)
        text = re.sub(r'(?:available|found|data)\s+at\s*[\.,]?\s*$', '.', text, flags=re.IGNORECASE)
        text = re.sub(r'(\.)\s*\d+\s*$', r'\1', text) 
        text = re.sub(r'\s+\d+\s*$', '', text)
        return text

    def clean_text(self, text: str) -> str:
        if not text: return ""

        # Step 1: 기본 패턴
        for pattern in self.basic_noise_patterns:
            text = re.sub(pattern, '', text, flags=re.IGNORECASE)

        # Step 2: 캡션
        text = self.remove_captions(text)

        # Step 3: 특정 문구
        for phrase in self.phrase_blocklist:
            text = re.sub(phrase, '', text, flags=re.IGNORECASE)

        # Step 4: URL
        text = re.sub(self.url_pattern, '[URL]', text)

        # Step 5: 인용구
        text = re.sub(r'\[\d+(?:-\d+)?(?:,\s*\d+)*\]', '', text)

        # Step 6: [기존] 단어 앞/뒤 각주 번호 (Word1 Word, Word 1 Word)
        text = re.sub(r'(?<=[a-z])\d+(?=[A-Z])', ' ', text)
        text = re.sub(r'\s\d+(?=[A-Z])', ' ', text)
        
        # Step 6-1: [NEW] 쉼표 뒤에 낀 고립 숫자 제거 (benchmarks, 1 including)
        # 콤마(,) + 공백(옵션) + 숫자 + 공백 + 소문자(문장 연결됨을 의미)
        text = re.sub(r',\s*\d+\s+(?=[a-z])', ', ', text)

        # Step 7: 포맷팅
        text = text.replace('\n', ' ')
        text = re.sub(r'(\w+)-\s+(\w+)', r'\1\2', text)
        text = re.sub(r'\s+', ' ', text)

        return text.strip()

    def extract_abstract(self, full_text: str) -> str:
        match = re.search(r'abstract', full_text, re.IGNORECASE)
        if not match: return self.clean_text(full_text[:1000])

        start_idx = match.end()
        
        # Introduction 섹션 번호 포함 자르기
        end_match = re.search(r'(?:\s)(?:1\.?|I\.?|1)\s+introduction', full_text[start_idx:], re.IGNORECASE)
        
        if end_match:
            end_idx = start_idx + end_match.start()
            abstract_section = full_text[start_idx:end_idx]
        else:
            fallback_match = re.search(r'(?:\s)introduction', full_text[start_idx:], re.IGNORECASE)
            if fallback_match:
                end_idx = start_idx + fallback_match.start()
                abstract_section = full_text[start_idx:end_idx]
            else:
                abstract_section = full_text[start_idx:start_idx+2000]

        cleaned = self.clean_text(abstract_section)
        final_polished = self.cleanup_tail(cleaned)

        return final_polished

# --- 테스트 실행부 ---
if __name__ == "__main__":
    import os
    
    # 1. 대상 폴더 설정
    target_dir = "batcomputer_knowledge"
    processor = TextPreprocessor()

    # 2. 폴더 확인 및 PDF 목록 로드
    if not os.path.exists(target_dir):
        print(f"[!] Error: '{target_dir}' 폴더가 없습니다.")
        exit()

    pdf_files = [f for f in os.listdir(target_dir) if f.lower().endswith('.pdf')]
    
    if not pdf_files:
        print("[!] Error: 폴더에 PDF 파일이 하나도 없습니다.")
        exit()

    # 3. 파일 목록 출력 및 사용자 입력
    print(f"\n{'='*10} 문서 선택 {'='*10}")
    for idx, filename in enumerate(pdf_files, 1):
        print(f"[{idx}] {filename}")
    print("="*30)

    try:
        user_input = input("\n[*] 분석할 문서의 번호를 입력하세요: ")
        
        # 입력값 검증
        if not user_input.isdigit():
            raise ValueError("숫자를 입력해야 합니다.")
            
        file_idx = int(user_input) - 1
        
        if 0 <= file_idx < len(pdf_files):
            selected_file = pdf_files[file_idx]
            filepath = os.path.join(target_dir, selected_file)
            
            print(f"\n[*] 분석 시작: {selected_file}")
            print("-" * 60)
            
            # 4. PDF 읽기 및 처리 (앞 2페이지 스캔)
            reader = pypdf.PdfReader(filepath)
            raw_text = ""
            for i in range(min(2, len(reader.pages))):
                raw_text += reader.pages[i].extract_text()
            
            # 정제 수행
            clean_abstract = processor.extract_abstract(raw_text)
            
            # 5. 결과 출력
            print("[정제된 요약문 (Abstract)]")
            print("-" * 60)
            print(clean_abstract)
            print("-" * 60)
            print(f"-> 텍스트 길이: {len(clean_abstract)}자")
            
        else:
            print(f"[!] 잘못된 번호입니다. (1 ~ {len(pdf_files)} 사이 입력 필요)")
            
    except Exception as e:
        print(f"[!] 실행 중 오류 발생: {e}")