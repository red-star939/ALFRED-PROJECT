import os
import re
import time
import requests
import arxiv
from scholarly import scholarly
from typing import List, Dict

class AcademicSearchEngine:
    def __init__(self, save_dir: str = "data/pdfs"):
        self.headers = {
            "User-Agent": "Alfred-RAG-Agent/1.0"
        }
        self.save_dir = save_dir
        
        # 저장 경로가 없으면 생성 (배트케이브 건설)
        if not os.path.exists(self.save_dir):
            os.makedirs(self.save_dir)
            print(f"[*] 저장 폴더를 생성했습니다: {self.save_dir}")

    def sanitize_filename(self, title: str) -> str:
        """
        논문 제목을 파일명으로 쓸 수 있게 특수문자를 제거합니다.
        (예: "RAG: A Survey" -> "RAG A Survey.pdf")
        """
        # 알파벳, 숫자, 공백, 하이픈(-), 언더바(_)만 남기고 제거
        safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
        return safe_title.strip()

    def download_pdf(self, paper: Dict) -> bool:
        """
        URL에서 PDF를 다운로드하여 제목으로 저장합니다.
        """
        url = paper['url']
        title = paper['title']
        
        if not url:
            print(f"[!] 링크 없음 - 다운로드 불가: {title}")
            return False

        # 요청하신 '제목 표시' 기능
        print(f"\n[*] 다운로드 시작: {title}")
        print(f"    -> URL: {url}")

        try:
            # 파일명 생성
            filename = self.sanitize_filename(title) + ".pdf"
            filepath = os.path.join(self.save_dir, filename)

            # 이미 다운로드된 파일인지 확인 (중복 방지)
            if os.path.exists(filepath):
                print(f"    [!] 이미 존재하는 파일입니다. 건너뜁니다.")
                return True

            # PDF 다운로드 요청
            response = requests.get(url, headers=self.headers, stream=True, timeout=10)
            
            if response.status_code == 200 and 'application/pdf' in response.headers.get('Content-Type', ''):
                with open(filepath, 'wb') as f:
                    f.write(response.content)
                print(f"    [V] 저장 완료: {filename}")
                return True
            else:
                print(f"    [X] 실패 (PDF 아님 또는 차단됨): Status {response.status_code}")
                return False

        except Exception as e:
            print(f"    [!] 다운로드 중 에러 발생: {e}")
            return False

    # --- 기존 검색 로직 (유지) ---
    def search_arxiv(self, query: str, max_results: int = 3) -> List[Dict]:
        print(f"[*] ArXiv에서 '{query}' 검색 중...")
        results = []
        client = arxiv.Client(page_size=max_results, delay_seconds=3.0, num_retries=3)
        try:
            search = arxiv.Search(query=query, max_results=max_results, sort_by=arxiv.SortCriterion.Relevance)
            for result in client.results(search):
                results.append({
                    "source": "ArXiv",
                    "title": result.title,
                    "authors": [a.name for a in result.authors],
                    "url": result.pdf_url,
                    "abstract": result.summary.replace("\n", " ")
                })
        except Exception as e:
            print(f"[!] ArXiv 검색 경고: {e}")
        return results

    def search_semantic_scholar(self, query: str, max_results: int = 3) -> List[Dict]:
        print(f"[*] Semantic Scholar에서 '{query}' 검색 중...")
        results = []
        try:
            url = "https://api.semanticscholar.org/graph/v1/paper/search"
            params = {"query": query, "limit": max_results, "fields": "title,authors,url,openAccessPdf"}
            response = requests.get(url, params=params, headers=self.headers)
            if response.status_code == 200:
                data = response.json().get("data", [])
                for item in data:
                    pdf_info = item.get('openAccessPdf')
                    final_url = pdf_info['url'] if pdf_info and pdf_info.get('url') else item.get('url')
                    results.append({
                        "source": "Semantic Scholar",
                        "title": item.get("title"),
                        "authors": [a['name'] for a in item.get('authors', [])] if item.get('authors') else [],
                        "url": final_url,
                        "abstract": "요약 생략 (다운로드 집중)"
                    })
            elif response.status_code == 429:
                print("[!] Semantic Scholar 요청 제한. 대기합니다.")
                time.sleep(2)
        except Exception as e:
            print(f"[!] Semantic Scholar 검색 실패: {e}")
        return results

# --- 실행부 ---
if __name__ == "__main__":
    # 1. 인스턴스 생성 (저장 폴더 지정)
    alfred = AcademicSearchEngine(save_dir="batcomputer_knowledge")
    
    keyword = "Retrieval-Augmented Generation Survey"
    
    # 2. 정보 수집 (Reconnaissance)
    arxiv_papers = alfred.search_arxiv(keyword, max_results=2)
    sem_papers = alfred.search_semantic_scholar(keyword, max_results=2)
    
    # 3. 중복 제거 및 통합
    all_papers = arxiv_papers + sem_papers
    unique_papers = {p['title']: p for p in all_papers}.values() # 제목 기준 중복 제거 trick
    
    print("\n" + "="*50)
    print(f"총 {len(unique_papers)}개의 논문을 발견했습니다. 다운로드를 시작합니다.")
    print("="*50)

    # 4. 다운로드 실행 (Acquisition)
    success_count = 0
    for paper in unique_papers:
        if alfred.download_pdf(paper):
            success_count += 1
        time.sleep(1) # 서버 부하 방지용 쿨타임
            
    print("\n" + "="*50)
    print(f"임무 완료: 총 {success_count}개의 파일을 'batcomputer_knowledge' 폴더에 확보했습니다.")
    print("="*50)