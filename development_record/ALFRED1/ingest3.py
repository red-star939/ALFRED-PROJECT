import os
import re
import time
import requests
import arxiv
from bs4 import BeautifulSoup  # [NEW] HTML 파싱 도구
from typing import List, Dict

class HybridSearchEngine:
    def __init__(self, save_dir: str = "batcomputer_knowledge/summaries"):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        self.save_dir = save_dir
        
        if not os.path.exists(self.save_dir):
            os.makedirs(self.save_dir)
            print(f"[*] 하이브리드 저장소 생성 완료: {self.save_dir}")

    def sanitize_filename(self, title: str) -> str:
        safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
        return safe_title.strip()[:200]

    def scrape_abstract_fallback(self, url: str) -> str:
        """
        [NEW] API가 정보를 주지 않을 때, 직접 웹페이지에 침투하여 초록을 가져옵니다.
        """
        if not url: return None
        
        print(f"    [!] API 데이터 누락. 웹 스크래핑 시도 중... ({url})")
        
        try:
            response = requests.get(url, headers=self.headers, timeout=5)
            if response.status_code != 200:
                print(f"    [X] 접속 실패 (Status: {response.status_code})")
                return None
            
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 전략 1: 메타 태그 (가장 범용적)
            # <meta name="description" content="...">
            meta_desc = soup.find('meta', attrs={'name': 'description'}) or \
                        soup.find('meta', attrs={'property': 'og:description'})
            if meta_desc and meta_desc.get('content'):
                text = meta_desc['content']
                if len(text) > 50: # 너무 짧으면 Abstract가 아닐 수 있음
                    print("    [V] 메타 태그에서 추출 성공")
                    return text.strip()

            # 전략 2: 일반적인 클래스 이름 탐색 (Semantic Scholar, ACM 등)
            # class="abstract", "abstract-text", "publication-abstract"
            for class_name in ['abstract', 'text-abstract', 'publication-abstract', 'summary']:
                element = soup.find(class_=re.compile(class_name, re.IGNORECASE))
                if element:
                    text = element.get_text(strip=True)
                    if len(text) > 50:
                        print(f"    [V] HTML 클래스('{class_name}')에서 추출 성공")
                        return text

            print("    [X] 추출 실패 (구조 파악 불가)")
            return None

        except Exception as e:
            print(f"    [!] 스크래핑 오류: {e}")
            return None

    def save_summary_text(self, paper: Dict) -> bool:
        title = paper['title']
        abstract_text = paper.get('abstract')
        
        # [핵심 로직] 초록이 없거나 너무 짧으면 스크래핑 시도
        if not abstract_text or len(abstract_text) < 20:
            scraped_text = self.scrape_abstract_fallback(paper['url'])
            if scraped_text:
                abstract_text = scraped_text
            else:
                abstract_text = "[데이터 없음] API와 스크래핑 모두 실패했습니다. URL을 확인하세요."
        
        # 저장할 내용 구성
        content = []
        content.append(f"Title: {title}")
        content.append(f"Source: {paper['source']}")
        content.append(f"Authors: {', '.join(paper['authors'])}")
        content.append(f"URL: {paper['url']}")
        content.append("-" * 50)
        content.append("Abstract:")
        content.append(abstract_text)
        content.append("-" * 50)
        
        full_text = "\n".join(content)

        print(f"\n[*] 정보 기록 중: {title}")

        try:
            filename = self.sanitize_filename(title) + ".txt"
            filepath = os.path.join(self.save_dir, filename)

            if os.path.exists(filepath):
                print(f"    [!] 이미 존재하는 기록입니다. 건너뜁니다.")
                return True

            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(full_text)
            return True

        except Exception as e:
            print(f"    [!] 저장 에러: {e}")
            return False

    def search_arxiv(self, query: str, max_results: int = 3) -> List[Dict]:
        # (기존 코드와 동일)
        results = []
        try:
            client = arxiv.Client(page_size=max_results, delay_seconds=3.0, num_retries=3)
            search = arxiv.Search(query=query, max_results=max_results, sort_by=arxiv.SortCriterion.Relevance)
            for result in client.results(search):
                results.append({
                    "source": "ArXiv",
                    "title": result.title,
                    "authors": [a.name for a in result.authors],
                    "url": result.pdf_url,
                    "abstract": result.summary.replace("\n", " ")
                })
        except Exception: pass
        return results

    def search_semantic_scholar(self, query: str, max_results: int = 3) -> List[Dict]:
        # (기존 코드와 동일, fields에 abstract 포함)
        results = []
        try:
            url = "https://api.semanticscholar.org/graph/v1/paper/search"
            params = {"query": query, "limit": max_results, "fields": "title,authors,url,abstract,openAccessPdf"}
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
                        "abstract": item.get('abstract') # None일 수 있음 -> save 함수에서 처리
                    })
        except Exception: pass
        return results

# --- 실행부 ---
if __name__ == "__main__":
    alfred = HybridSearchEngine()
    
    print(f"{'='*50}")
    print(f"   [Alfred Hybrid Ingestion] - API + Scraping Mode")
    print(f"{'='*50}")

    while True:
        try:
            keyword = input("\n[?] 검색 키워드 (q: 종료): ").strip()
        except KeyboardInterrupt: break
        
        if keyword.lower() in ['q', 'quit', 'exit']: break
        if not keyword: continue

        print("-" * 30)
        # 1. API 수집
        arxiv_res = alfred.search_arxiv(keyword, 3)
        sem_res = alfred.search_semantic_scholar(keyword, 3)
        
        all_papers = arxiv_res + sem_res
        unique_papers = {p['title']: p for p in all_papers}.values()
        
        print(f"[*] {len(unique_papers)}개 논문 식별. 데이터 저장 및 결측치 보완 시작...")
        
        # 2. 저장 및 스크래핑(필요 시)
        count = 0
        for paper in unique_papers:
            if alfred.save_summary_text(paper):
                count += 1
            time.sleep(1) # 스크래핑 차단 방지용 딜레이
            
        print(f"\n[Result] {count}건 처리 완료.")