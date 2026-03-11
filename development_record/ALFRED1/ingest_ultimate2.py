import os
import re
import time
import requests
import arxiv
from bs4 import BeautifulSoup
from typing import List, Dict, Optional

class UniversalSearchEngine:
    def __init__(self, base_dir: str = "batcomputer_knowledge/summaries"):
        self.email = "batcomputer@gotham.city" 
        
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "From": self.email
        }
        self.base_dir = base_dir
        
        # [총 10개 채널]
        self.sources = [
            "GitHub", "Wikipedia", "DBLP",
            "Crossref", "ArXiv", "SemanticScholar", 
            "OpenAlex", "HuggingFace", "PubMed", "DOAJ"
        ]
        
        # 기본 소스 폴더 생성
        for source in self.sources:
            path = os.path.join(self.base_dir, source)
            if not os.path.exists(path): os.makedirs(path)
            
        print(f"[*] Batcomputer Structured Ingestion System Online. {len(self.sources)} Channels.")

    def safe_request(self, url: str, params: dict = None) -> Optional[requests.Response]:
        try:
            response = requests.get(url, params=params, headers=self.headers, timeout=10)
            if response.status_code == 429:
                print(f"    [!] 과부하 (429). 5초 대기...")
                time.sleep(5)
                return requests.get(url, params=params, headers=self.headers)
            elif response.status_code == 403:
                print(f"    [X] 차단됨 (403): {url}")
                return None
            elif response.status_code >= 500:
                return None
            return response
        except Exception:
            return None

    def sanitize_filename(self, title: str) -> str:
        title = re.sub(r'[\r\n\t]+', ' ', title)
        safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
        safe_title = re.sub(r'\s+', ' ', safe_title)
        # 경로 제한 방지 (100자)
        return safe_title.strip()[:100]

    # --- [핵심 변경] 연도별 폴더 정리 로직 ---
    def save_summary(self, paper: Dict) -> bool:
        source = paper['source']
        raw_date = str(paper.get('date', 'Unknown'))
        
        # 1. 연도 추출 (YYYY 형태 찾기)
        year_match = re.search(r'\d{4}', raw_date)
        if year_match:
            year_folder = year_match.group(0)
        elif "recent" in raw_date.lower():
            year_folder = "Recent"
        else:
            year_folder = "Unknown_Year"
            
        # 2. 경로 생성: summaries/[Source]/[Year]/
        save_path = os.path.join(self.base_dir, source, year_folder)
        if not os.path.exists(save_path): os.makedirs(save_path)
        
        filename = self.sanitize_filename(paper['title']) + ".txt"
        filepath = os.path.join(save_path, filename)
        
        if os.path.exists(filepath): return False
        
        code_url = paper.get('code_url', 'N/A')
        
        content = [
            f"Title: {paper['title']}",
            f"Date: {paper.get('date', 'Unknown')}",
            f"Source: {source}",
            f"Authors: {', '.join(paper.get('authors', []))}",
            f"URL: {paper.get('url', 'N/A')}",
            f"Code URL: {code_url}", 
            "-" * 50,
            "Abstract / Description:",
            paper.get('abstract', 'No description.') or "No description.",
            "-" * 50
        ]
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write("\n".join(content))
            
        # 로그에 연도 표시
        log_msg = f"[{year_folder}] {filename[:30]}..."
        if code_url != 'N/A' and source == 'GitHub':
             print(f"    [V] 저장 (Repo): {log_msg}")
        else:
            print(f"    [V] 저장: {log_msg}")
        return True

    # ==========================
    # [1] GitHub
    # ==========================
    def search_github(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://api.github.com/search/repositories"
        q_final = query
        if year: q_final += f" created:{year}-01-01..{year}-12-31"
        params = {"q": q_final, "sort": "stars", "order": "desc", "per_page": limit}
        res = self.safe_request(url, params)
        if res and res.status_code == 200:
            for item in res.json().get('items', []):
                pub_date = item.get('created_at', 'Unknown')[:10]
                results.append({"source": "GitHub", "title": item.get('full_name'), "date": pub_date, "authors": [item.get('owner', {}).get('login')], "url": item.get('html_url'), "code_url": item.get('html_url'), "abstract": item.get('description')})
        return results

    # ==========================
    # [2] Wikipedia
    # ==========================
    def search_wikipedia(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://en.wikipedia.org/w/api.php"
        params = {"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": limit}
        res = self.safe_request(url, params)
        if res and res.status_code == 200:
            for item in res.json().get('query', {}).get('search', []):
                snippet = BeautifulSoup(item.get('snippet', ''), "html.parser").get_text()
                results.append({"source": "Wikipedia", "title": item.get('title'), "date": "Encyclopedia", "authors": ["Wikipedia"], "url": f"https://en.wikipedia.org/?curid={item.get('pageid')}", "abstract": snippet})
        return results

    # ==========================
    # [3] DBLP
    # ==========================
    def search_dblp(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://dblp.org/search/publ/api"
        q_final = f"{query} year:{year}" if year else query
        params = {"q": q_final, "h": limit, "format": "json"}
        res = self.safe_request(url, params)
        if res and res.status_code == 200:
            for hit in res.json().get('result', {}).get('hits', {}).get('hit', []):
                info = hit.get('info', {})
                authors = info.get('authors', {}).get('author', [])
                a_list = [authors] if isinstance(authors, (str, dict)) else authors
                a_names = [a.get('text') if isinstance(a, dict) else str(a) for a in a_list]
                results.append({"source": "DBLP", "title": info.get('title'), "date": info.get('year'), "authors": a_names, "url": info.get('url'), "abstract": f"Venue: {info.get('venue')}"})
        return results

    # ==========================
    # [4] Crossref
    # ==========================
    def search_crossref(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://api.crossref.org/works"
        params = {"query": query, "rows": limit, "sort": "relevance"}
        if year: params["filter"] = f"from-pub-date:{year}-01-01,until-pub-date:{year}-12-31"
        res = self.safe_request(url, params)
        if res and res.status_code == 200:
            for item in res.json().get('message', {}).get('items', []):
                try: 
                    pub_date = "-".join(map(str, item['published']['date-parts'][0]))
                    results.append({"source": "Crossref", "title": item['title'][0], "date": pub_date, "authors": [f"{a.get('given','')} {a.get('family','')}" for a in item.get('author', [])][:5], "url": item.get('URL'), "abstract": "Metadata."})
                except: pass
        return results

    # ==========================
    # [5] OpenAlex (Fixed)
    # ==========================
    def search_openalex(self, query: str, limit: int, year=None) -> List[Dict]:
        results = [] # Fix applied
        params = {"search": query, "per-page": limit}
        if year: params["filter"] = f"publication_year:{year}"
        res = self.safe_request("https://api.openalex.org/works", params)
        if res and res.status_code == 200:
            for item in res.json().get("results", []):
                results.append({"source": "OpenAlex", "title": item.get("title"), "date": item.get('publication_date'), "authors": [a['author']['display_name'] for a in item.get('authorships', [])][:5], "url": item.get("doi"), "abstract": "OpenAlex Metadata."})
        return results

    # ==========================
    # [6] Semantic Scholar
    # ==========================
    def search_semantic_scholar(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        params = {"query": query, "limit": limit, "fields": "title,authors,url,abstract,publicationDate,year"}
        if year: params["year"] = year
        res = self.safe_request("https://api.semanticscholar.org/graph/v1/paper/search", params)
        if res and res.status_code == 200:
            for item in res.json().get("data", []):
                results.append({"source": "SemanticScholar", "title": item.get("title"), "date": item.get('publicationDate') or str(item.get('year')), "authors": [a['name'] for a in item.get('authors', [])], "url": item.get("url"), "abstract": item.get("abstract")})
        return results

    # ==========================
    # [7] ArXiv
    # ==========================
    def search_arxiv(self, query: str, limit: int, year=None) -> List[Dict]:
        time.sleep(3)
        results = []
        try:
            q_final = f"{query} AND submittedDate:[{year}01010000 TO {year}12312359]" if year else query
            client = arxiv.Client(page_size=limit, delay_seconds=3.0, num_retries=3)
            for r in client.results(arxiv.Search(query=q_final, max_results=limit, sort_by=arxiv.SortCriterion.Relevance)):
                results.append({"source": "ArXiv", "title": r.title, "date": r.published.strftime("%Y-%m-%d"), "authors": [a.name for a in r.authors], "url": r.pdf_url, "abstract": r.summary.replace("\n", " ")})
        except: pass
        return results

    # ==========================
    # [8] Hugging Face
    # ==========================
    def search_huggingface(self, query: str, limit: int, year=None) -> List[Dict]:
        if year and int(year) < 2023: return []
        results = []
        res = self.safe_request(f"https://huggingface.co/papers?q={query}")
        if res and res.status_code == 200:
            soup = BeautifulSoup(res.text, 'html.parser')
            for article in soup.find_all('article')[:limit]:
                try: results.append({"source": "HuggingFace", "title": article.find('h3').get_text(strip=True), "date": "Recent", "authors": ["Community"], "url": "https://huggingface.co" + article.find('a')['href'], "abstract": "Scraped from HF."})
                except: pass
        return results

    # ==========================
    # [9] PubMed
    # ==========================
    def search_pubmed(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        base = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
        q_final = f"{query} AND {year}[pdat]" if year else query
        res = self.safe_request(f"{base}/esearch.fcgi", {"db": "pubmed", "term": q_final, "retmode": "json", "retmax": limit})
        if res and res.json().get("esearchresult", {}).get("idlist"):
            ids = res.json()["esearchresult"]["idlist"]
            res_sum = self.safe_request(f"{base}/esummary.fcgi", {"db": "pubmed", "id": ",".join(ids), "retmode": "json"})
            if res_sum:
                data = res_sum.json().get("result", {})
                for uid in ids:
                    item = data.get(uid)
                    if item: results.append({"source": "PubMed", "title": item.get("title"), "date": item.get('pubdate'), "authors": [a['name'] for a in item.get('authors', [])], "url": f"https://pubmed.ncbi.nlm.nih.gov/{uid}/", "abstract": "Refer to link."})
        return results

    # ==========================
    # [10] DOAJ
    # ==========================
    def search_doaj(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        q_final = f"{query} AND year:{year}" if year else query
        res = self.safe_request(f"https://doaj.org/api/v2/search/articles/{q_final}", {"pageSize": limit})
        if res and res.status_code == 200:
            for item in res.json().get("results", []):
                b = item.get("bibjson", {})
                results.append({"source": "DOAJ", "title": b.get("title"), "date": b.get("year"), "authors": [a.get("name") for a in b.get("author", [])], "url": b.get("link", [{}])[0].get("url"), "abstract": b.get("abstract")})
        return results

    # --- 실행 ---
    def run_universal_search(self, query: str, limit: int = 3, year=None):
        label = f"(Year: {year})" if year else "(All Time)"
        print(f"\n{'='*20} Universal-Search: '{query}' {label} {'='*20}")
        
        hf_limit = min(limit, 5) 
        tasks = [
            (self.search_github, "GitHub"),
            (self.search_wikipedia, "Wikipedia"),
            (self.search_dblp, "DBLP"),
            (self.search_arxiv, "ArXiv"),
            (self.search_crossref, "Crossref"),
            (self.search_semantic_scholar, "Semantic Scholar"),
            (self.search_openalex, "OpenAlex"),
            (self.search_huggingface, "Hugging Face"),
            (self.search_pubmed, "PubMed"),
            (self.search_doaj, "DOAJ")
        ]
        
        total_saved = 0
        for func, name in tasks:
            print(f"[*] Connecting to {name}...")
            try:
                limit_val = hf_limit if name == "Hugging Face" else limit
                papers = func(query, limit_val, year)
                print(f"    -> Found {len(papers)} results.")
                for p in papers:
                    if self.save_summary(p): total_saved += 1
                if len(papers) > 0: time.sleep(1.5)
            except Exception as e:
                print(f"    [!] Error in {name}: {e}")
        
        print(f"\n[Result] Total {total_saved} items secured in Batcomputer.")

if __name__ == "__main__":
    engine = UniversalSearchEngine()
    while True:
        q = input("\n[?] Search Keyword (q: quit): ").strip()
        if q in ['q', 'exit']: break
        y = input("[?] Year (Enter for All): ").strip() or None
        engine.run_universal_search(q, limit=5, year=y)