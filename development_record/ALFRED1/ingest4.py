import os
import re
import time
import requests
import arxiv
from bs4 import BeautifulSoup
from typing import List, Dict

class OmniSearchEngine:
    def __init__(self, base_dir: str = "batcomputer_knowledge/summaries"):
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        self.base_dir = base_dir
        
        self.sources = [
            "ArXiv", "SemanticScholar", "OpenAlex", 
            "PubMed", "HuggingFace", "DOAJ"
        ]
        
        for source in self.sources:
            path = os.path.join(self.base_dir, source)
            if not os.path.exists(path):
                os.makedirs(path)
        
        print(f"[*] Omni-Search Engine V3 (Date-Aware) Initialized.")

    def sanitize_filename(self, title: str) -> str:
        # 파일명 안전하게 변환
        title = re.sub(r'[\r\n\t]+', ' ', title)
        safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
        safe_title = re.sub(r'\s+', ' ', safe_title)
        return safe_title.strip()[:200]

    def save_summary(self, paper: Dict) -> bool:
        title = paper.get('title', 'Untitled')
        source = paper.get('source', 'Unknown')
        date = paper.get('date', 'Unknown Date') # [NEW] 날짜 필드
        
        save_path = os.path.join(self.base_dir, source)
        if not os.path.exists(save_path): os.makedirs(save_path)

        # [NEW] Date 항목 추가
        content = [
            f"Title: {title}",
            f"Date: {date}", 
            f"Source: {source}",
            f"Authors: {', '.join(paper.get('authors', []))}",
            f"URL: {paper.get('url', 'N/A')}",
            "-" * 50,
            "Abstract:",
            paper.get('abstract', 'No abstract available.') or "No abstract available.",
            "-" * 50
        ]
        
        full_text = "\n".join(content)

        try:
            filename = self.sanitize_filename(title) + ".txt"
            filepath = os.path.join(save_path, filename)

            if os.path.exists(filepath): return False

            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(full_text)
            
            # 날짜까지 출력에 포함하여 확인
            print(f"    [V] 저장 완료 ({date}): {filename[:30]}...")
            return True

        except Exception as e:
            print(f"    [!] 저장 실패 ({source}): {e}")
            return False

    # --- Search Modules ---

    def search_arxiv(self, query: str, limit: int) -> List[Dict]:
        results = []
        try:
            client = arxiv.Client(page_size=limit, delay_seconds=3.0, num_retries=3)
            search = arxiv.Search(query=query, max_results=limit, sort_by=arxiv.SortCriterion.Relevance)
            for r in client.results(search):
                # [NEW] 날짜 포맷팅 (YYYY-MM-DD)
                pub_date = r.published.strftime("%Y-%m-%d") if r.published else "Unknown"
                
                results.append({
                    "source": "ArXiv",
                    "title": r.title,
                    "date": pub_date,
                    "authors": [a.name for a in r.authors],
                    "url": r.pdf_url,
                    "abstract": r.summary.replace("\n", " ")
                })
        except Exception: pass
        return results

    def search_semantic_scholar(self, query: str, limit: int) -> List[Dict]:
        results = []
        try:
            url = "https://api.semanticscholar.org/graph/v1/paper/search"
            # [NEW] publicationDate 필드 요청
            params = {"query": query, "limit": limit, "fields": "title,authors,url,abstract,openAccessPdf,publicationDate,year"}
            res = requests.get(url, params=params, headers=self.headers)
            if res.status_code == 200:
                for item in res.json().get("data", []):
                    pdf_info = item.get('openAccessPdf') or {}
                    # 날짜 우선순위: publicationDate -> year -> Unknown
                    date_str = item.get('publicationDate') or str(item.get('year')) or "Unknown"
                    
                    results.append({
                        "source": "SemanticScholar",
                        "title": item.get("title"),
                        "date": date_str,
                        "authors": [a['name'] for a in item.get('authors', [])],
                        "url": pdf_info.get('url', item.get('url')),
                        "abstract": item.get('abstract')
                    })
        except Exception: pass
        return results

    def search_openalex(self, query: str, limit: int) -> List[Dict]:
        results = []
        try:
            url = "https://api.openalex.org/works"
            params = {"search": query, "per-page": limit}
            res = requests.get(url, params=params, headers=self.headers)
            if res.status_code == 200:
                for item in res.json().get("results", []):
                    authors = [a['author']['display_name'] for a in item.get('authorships', [])]
                    # [NEW] publication_date 필드 사용
                    pub_date = item.get('publication_date', 'Unknown')
                    
                    results.append({
                        "source": "OpenAlex",
                        "title": item.get("title"),
                        "date": pub_date,
                        "authors": authors[:5],
                        "url": item.get("open_access", {}).get("oa_url", item.get("doi")),
                        "abstract": "Visit URL for details."
                    })
        except Exception: pass
        return results

    def search_pubmed(self, query: str, limit: int) -> List[Dict]:
        results = []
        base_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
        try:
            search_params = {"db": "pubmed", "term": query, "retmode": "json", "retmax": limit}
            res = requests.get(f"{base_url}/esearch.fcgi", params=search_params)
            id_list = res.json().get("esearchresult", {}).get("idlist", [])
            
            if not id_list: return []

            summary_params = {"db": "pubmed", "id": ",".join(id_list), "retmode": "json"}
            res_sum = requests.get(f"{base_url}/esummary.fcgi", params=summary_params)
            data = res_sum.json().get("result", {})
            
            for uid in id_list:
                item = data.get(uid)
                if item:
                    # [NEW] pubdate 필드 사용 (형식: "2023 Jun 15")
                    pub_date = item.get('pubdate', 'Unknown')
                    results.append({
                        "source": "PubMed",
                        "title": item.get("title"),
                        "date": pub_date,
                        "authors": [a['name'] for a in item.get('authors', [])],
                        "url": f"https://pubmed.ncbi.nlm.nih.gov/{uid}/",
                        "abstract": "Refer to PubMed link."
                    })
        except Exception: pass
        return results

    def search_doaj(self, query: str, limit: int) -> List[Dict]:
        results = []
        try:
            url = f"https://doaj.org/api/v2/search/articles/{query}"
            params = {"pageSize": limit}
            res = requests.get(url, params=params, headers=self.headers)
            if res.status_code == 200:
                for item in res.json().get("results", []):
                    bibjson = item.get("bibjson", {})
                    # [NEW] year 필드 사용
                    pub_year = bibjson.get("year", "Unknown")
                    
                    results.append({
                        "source": "DOAJ",
                        "title": bibjson.get("title"),
                        "date": f"{pub_year} (Year)",
                        "authors": [a.get("name") for a in bibjson.get("author", [])],
                        "url": bibjson.get("link", [{}])[0].get("url"),
                        "abstract": bibjson.get("abstract", "No abstract.")
                    })
        except Exception: pass
        return results

    def search_huggingface(self, query: str, limit: int) -> List[Dict]:
        results = []
        try:
            url = f"https://huggingface.co/papers?q={query}"
            res = requests.get(url, headers=self.headers)
            soup = BeautifulSoup(res.text, 'html.parser')
            
            articles = soup.find_all('article')
            count = 0
            for article in articles:
                if count >= limit: break
                
                title_tag = article.find('h3')
                if not title_tag: continue
                
                title = title_tag.get_text(strip=True)
                link = "https://huggingface.co" + article.find('a')['href']
                
                # [NEW] 스크래핑 날짜 처리
                # HuggingFace 리스트 뷰에는 날짜가 명시적이지 않은 경우가 많음.
                # 'Daily Papers' 특성상 최근 날짜로 추정
                
                results.append({
                    "source": "HuggingFace",
                    "title": title,
                    "date": "Recent (Scraped)",
                    "authors": ["Community"],
                    "url": link,
                    "abstract": "See Hugging Face page."
                })
                count += 1
        except Exception as e:
            print(f"[!] Hugging Face Scraping Error: {e}")
        return results

    def run_omni_search(self, query: str, limit_per_source: int = 2):
        print(f"\n{'='*20} Omni-Search: '{query}' {'='*20}")
        
        tasks = [
            (self.search_arxiv, "ArXiv"),
            (self.search_semantic_scholar, "Semantic Scholar"),
            (self.search_openalex, "OpenAlex"),
            (self.search_pubmed, "PubMed"),
            (self.search_doaj, "DOAJ"),
            (self.search_huggingface, "Hugging Face")
        ]
        
        total_saved = 0
        for search_func, name in tasks:
            print(f"[*] Connecting to {name}...")
            try:
                papers = search_func(query, limit_per_source)
                print(f"    -> Found {len(papers)} papers.")
                for p in papers:
                    if self.save_summary(p):
                        total_saved += 1
                time.sleep(0.5)
            except Exception as e:
                print(f"    [!] Error in {name}: {e}")
                
        print(f"\n[Result] Total {total_saved} new documents secured.")

if __name__ == "__main__":
    engine = OmniSearchEngine()
    while True:
        try:
            q = input("\n[?] Search Keyword (q: quit): ").strip()
            if q.lower() in ['q', 'exit']: break
            if not q: continue
            engine.run_omni_search(q, limit_per_source=3)
        except KeyboardInterrupt: break