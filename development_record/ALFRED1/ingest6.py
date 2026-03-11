import os
import re
import time
import requests
import arxiv
from bs4 import BeautifulSoup
from typing import List, Dict, Optional

class SafeOmniSearchEngine:
    def __init__(self, base_dir: str = "batcomputer_knowledge/summaries"):
        # [중요] 이메일을 넣으면 OpenAlex 등에서 차단 확률이 획기적으로 낮아집니다.
        self.email = "batcomputer@gotham.city" 
        
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "From": self.email  # 예의 바른 봇임을 증명
        }
        self.base_dir = base_dir
        self.sources = ["ArXiv", "SemanticScholar", "OpenAlex", "PubMed", "HuggingFace", "DOAJ"]
        
        for source in self.sources:
            path = os.path.join(self.base_dir, source)
            if not os.path.exists(path): os.makedirs(path)
            
        print("[*] Safe-Mode Activated. Rate limits will be respected.")

    # --- [NEW] 안전 요청 래퍼 함수 (핵심 기능) ---
    def safe_request(self, url: str, params: dict = None) -> Optional[requests.Response]:
        """
        요청을 보내고 차단 여부를 감지하여 대응합니다.
        """
        try:
            response = requests.get(url, params=params, headers=self.headers, timeout=10)
            
            # [CASE 1] 너무 빠른 요청 (429)
            if response.status_code == 429:
                print(f"    [!] 경고: 요청 속도가 너무 빠릅니다 (429). 10초간 냉각합니다...")
                time.sleep(10)
                # 재시도
                return requests.get(url, params=params, headers=self.headers)
            
            # [CASE 2] 접속 차단 (403)
            elif response.status_code == 403:
                print(f"    [X] 위험: 서버가 접근을 거부했습니다 (403). WAF 차단 또는 권한 없음.")
                print(f"    -> URL: {url}")
                return None
            
            # [CASE 3] 기타 서버 에러 (5xx)
            elif response.status_code >= 500:
                print(f"    [!] 서버 내부 오류 ({response.status_code}). 잠시 후 다시 시도하세요.")
                return None

            return response

        except Exception as e:
            print(f"    [!] 네트워크 오류: {e}")
            return None

    # --- 기존 기능들 (safe_request 적용) ---

    def sanitize_filename(self, title: str) -> str:
        title = re.sub(r'[\r\n\t]+', ' ', title)
        safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
        safe_title = re.sub(r'\s+', ' ', safe_title)
        return safe_title.strip()[:200]

    def save_summary(self, paper: Dict) -> bool:
        # (기존과 동일하되 생략)
        save_path = os.path.join(self.base_dir, paper['source'])
        if not os.path.exists(save_path): os.makedirs(save_path)
        
        filename = self.sanitize_filename(paper['title']) + ".txt"
        filepath = os.path.join(save_path, filename)
        
        if os.path.exists(filepath): return False
        
        content = f"Title: {paper['title']}\nDate: {paper.get('date')}\nSource: {paper['source']}\nURL: {paper['url']}\n{'-'*50}\n{paper.get('abstract')}"
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"    [V] 저장 완료: {filename[:30]}...")
        return True

    # --- Search Modules (Updated with safe_request) ---

    def search_semantic_scholar(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://api.semanticscholar.org/graph/v1/paper/search"
        params = {"query": query, "limit": limit, "fields": "title,authors,url,abstract,publicationDate,year"}
        if year: params["year"] = year

        # [변경] safe_request 사용
        res = self.safe_request(url, params)
        
        if res and res.status_code == 200:
            for item in res.json().get("data", []):
                date_str = item.get('publicationDate') or str(item.get('year')) or "Unknown"
                results.append({
                    "source": "SemanticScholar",
                    "title": item.get("title"),
                    "date": date_str,
                    "authors": [a['name'] for a in item.get('authors', [])],
                    "url": item.get("url"),
                    "abstract": item.get('abstract')
                })
        return results

    def search_openalex(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://api.openalex.org/works"
        params = {"search": query, "per-page": limit}
        if year: params["filter"] = f"publication_year:{year}"

        # [변경] safe_request 사용
        res = self.safe_request(url, params)
        
        if res and res.status_code == 200:
            for item in res.json().get("results", []):
                results.append({
                    "source": "OpenAlex",
                    "title": item.get("title"),
                    "date": item.get('publication_date', 'Unknown'),
                    "authors": [a['author']['display_name'] for a in item.get('authorships', [])][:5],
                    "url": item.get("doi"),
                    "abstract": "Visit URL."
                })
        return results

    def search_huggingface(self, query: str, limit: int, year=None) -> List[Dict]:
        if year and int(year) < 2023: return []
        results = []
        url = f"https://huggingface.co/papers?q={query}"
        
        # [변경] safe_request 사용
        res = self.safe_request(url)
        
        if res and res.status_code == 200:
            soup = BeautifulSoup(res.text, 'html.parser')
            articles = soup.find_all('article')
            count = 0
            for article in articles:
                if count >= limit: break
                title = article.find('h3').get_text(strip=True)
                link = "https://huggingface.co" + article.find('a')['href']
                results.append({
                    "source": "HuggingFace",
                    "title": title,
                    "date": "Recent",
                    "authors": ["Community"],
                    "url": link,
                    "abstract": "Scraped from HF."
                })
                count += 1
        elif res and res.status_code == 403:
            print("    [!] Hugging Face에서 봇 탐지에 걸렸을 수 있습니다.")
        return results

    # (ArXiv, PubMed, DOAJ는 구조상 기존 라이브러리/로직 유지하되 time.sleep만 잘 지키면 됨)
    def search_arxiv(self, query: str, limit: int, year=None) -> List[Dict]:
        # ArXiv는 라이브러리가 내부적으로 처리하지만, 우리가 추가 딜레이를 줌
        time.sleep(3) # [핵심] ArXiv는 무조건 3초 대기
        results = []
        try:
            final_query = f"{query} AND submittedDate:[{year}01010000 TO {year}12312359]" if year else query
            client = arxiv.Client(page_size=limit, delay_seconds=3.0, num_retries=3)
            search = arxiv.Search(query=final_query, max_results=limit, sort_by=arxiv.SortCriterion.Relevance)
            for r in client.results(search):
                results.append({
                    "source": "ArXiv",
                    "title": r.title,
                    "date": r.published.strftime("%Y-%m-%d"),
                    "authors": [a.name for a in r.authors],
                    "url": r.pdf_url,
                    "abstract": r.summary.replace("\n", " ")
                })
        except Exception: pass
        return results

    def run_safe_search(self, query: str, limit: int = 3, year=None):
        print(f"\n{'='*20} Safe-Search: '{query}' {'='*20}")
        
        # Hugging Face는 스크래핑이므로 limit가 높아지면 위험. 강제로 낮춤.
        hf_limit = min(limit, 5) 
        
        tasks = [
            (self.search_arxiv, "ArXiv"),
            (self.search_semantic_scholar, "Semantic Scholar"),
            (self.search_openalex, "OpenAlex"),
            (self.search_huggingface, "Hugging Face") 
            # (지면 관계상 PubMed, DOAJ 생략했으나 원리는 동일)
        ]
        
        for func, name in tasks:
            print(f"[*] Connecting to {name}...")
            try:
                # Hugging Face일 때는 limit를 조절해서 전달
                current_limit = hf_limit if name == "Hugging Face" else limit
                
                papers = func(query, current_limit, year)
                print(f"    -> Found {len(papers)} papers.")
                for p in papers:
                    self.save_summary(p)
                
                # [중요] 사이트 하나 털고 나면 숨을 고릅니다.
                print("    [Sleep] 서버 부하 방지를 위해 2초 대기...")
                time.sleep(2) 
                
            except Exception as e:
                print(f"    [!] Error in {name}: {e}")

if __name__ == "__main__":
    engine = SafeOmniSearchEngine()
    while True:
        q = input("\n[?] Search Keyword (q: quit): ").strip()
        if q in ['q', 'exit']: break
        y = input("[?] Year (Enter for All): ").strip() or None
        
        # 한 번에 너무 많이 가져오지 않도록 5개 권장
        engine.run_safe_search(q, limit=5, year=y)