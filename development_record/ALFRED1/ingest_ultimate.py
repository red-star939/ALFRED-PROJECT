import os
import re
import time
import requests
import arxiv
from bs4 import BeautifulSoup
from typing import List, Dict, Optional

class UltimateSearchEngine:
    def __init__(self, base_dir: str = "batcomputer_knowledge/summaries"):
        self.email = "batcomputer@gotham.city" 
        
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "From": self.email
        }
        self.base_dir = base_dir
        
        # [8개 채널 확보]
        self.sources = [
            "Crossref", "ArXiv", "SemanticScholar", 
            "OpenAlex", "HuggingFace", "PubMed", "DOAJ" 
        ]
        
        for source in self.sources:
            path = os.path.join(self.base_dir, source)
            if not os.path.exists(path): os.makedirs(path)
            
        print(f"[*] Batcomputer Ingestion System Online. {len(self.sources)} Channels Active.")

    def safe_request(self, url: str, params: dict = None) -> Optional[requests.Response]:
        """차단 방지 안전 요청 함수"""
        try:
            response = requests.get(url, params=params, headers=self.headers, timeout=10)
            
            if response.status_code == 429:
                print(f"    [!] 과부하 감지 (429). 5초간 대기합니다...")
                time.sleep(5)
                return requests.get(url, params=params, headers=self.headers)
            elif response.status_code == 403:
                print(f"    [X] 접근 거부됨 (403): {url}")
                return None
            elif response.status_code >= 500:
                # 서버 오류는 조용히 넘김
                return None

            return response
        except Exception:
            return None

    def sanitize_filename(self, title: str) -> str:
        title = re.sub(r'[\r\n\t]+', ' ', title)
        safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
        safe_title = re.sub(r'\s+', ' ', safe_title)
        return safe_title.strip()[:100]

    def save_summary(self, paper: Dict) -> bool:
        save_path = os.path.join(self.base_dir, paper['source'])
        if not os.path.exists(save_path): os.makedirs(save_path)
        
        filename = self.sanitize_filename(paper['title']) + ".txt"
        filepath = os.path.join(save_path, filename)
        
        if os.path.exists(filepath): return False
        
        code_url = paper.get('code_url', 'N/A')
        
        content = [
            f"Title: {paper['title']}",
            f"Date: {paper.get('date', 'Unknown')}",
            f"Source: {paper['source']}",
            f"Authors: {', '.join(paper.get('authors', []))}",
            f"Paper URL: {paper.get('url', 'N/A')}",
            f"Code URL: {code_url}", 
            "-" * 50,
            "Abstract:",
            paper.get('abstract', 'No abstract.') or "No abstract.",
            "-" * 50
        ]
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write("\n".join(content))
            
        if code_url != 'N/A':
            print(f"    [V] 저장 완료 (CODE포함): {filename[:30]}...")
        else:
            print(f"    [V] 저장 완료: {filename[:30]}...")
        return True


    # ==========================
    # [2] Crossref
    # ==========================
    def search_crossref(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://api.crossref.org/works"
        params = {"query": query, "rows": limit, "sort": "relevance"}
        if year: params["filter"] = f"from-pub-date:{year}-01-01,until-pub-date:{year}-12-31"

        res = self.safe_request(url, params)
        if res and res.status_code == 200:
            try:
                for item in res.json().get('message', {}).get('items', []):
                    try:
                        parts = item['published']['date-parts'][0]
                        pub_date = "-".join(map(str, parts))
                    except: pub_date = "Unknown"

                    authors = []
                    for a in item.get('author', []):
                        if 'family' in a: authors.append(f"{a.get('given','')} {a['family']}".strip())
                    
                    results.append({
                        "source": "Crossref",
                        "title": item.get('title', ['Untitled'])[0],
                        "date": pub_date,
                        "authors": authors[:5],
                        "url": item.get('URL', 'N/A'),
                        "code_url": "N/A",
                        "abstract": "Metadata from Crossref."
                    })
            except: pass
        return results

    # ==========================
    # [3] ArXiv
    # ==========================
    def search_arxiv(self, query: str, limit: int, year=None) -> List[Dict]:
        time.sleep(3) # Safe delay
        results = []
        try:
            q_final = f"{query} AND submittedDate:[{year}01010000 TO {year}12312359]" if year else query
            client = arxiv.Client(page_size=limit, delay_seconds=3.0, num_retries=3)
            search = arxiv.Search(query=q_final, max_results=limit, sort_by=arxiv.SortCriterion.Relevance)
            for r in client.results(search):
                results.append({
                    "source": "ArXiv",
                    "title": r.title,
                    "date": r.published.strftime("%Y-%m-%d"),
                    "authors": [a.name for a in r.authors],
                    "url": r.pdf_url,
                    "abstract": r.summary.replace("\n", " ")
                })
        except: pass
        return results

    # ==========================
    # [4] Semantic Scholar
    # ==========================
    def search_semantic_scholar(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://api.semanticscholar.org/graph/v1/paper/search"
        params = {"query": query, "limit": limit, "fields": "title,authors,url,abstract,publicationDate,year"}
        if year: params["year"] = year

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

    # ==========================
    # [5] OpenAlex
    # ==========================
    def search_openalex(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://api.openalex.org/works"
        params = {"search": query, "per-page": limit}
        if year: params["filter"] = f"publication_year:{year}"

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

    # ==========================
    # [6] Hugging Face
    # ==========================
    def search_huggingface(self, query: str, limit: int, year=None) -> List[Dict]:
        if year and int(year) < 2023: return []
        results = []
        url = f"https://huggingface.co/papers?q={query}"
        
        res = self.safe_request(url)
        if res and res.status_code == 200:
            soup = BeautifulSoup(res.text, 'html.parser')
            articles = soup.find_all('article')
            count = 0
            for article in articles:
                if count >= limit: break
                title_tag = article.find('h3')
                if not title_tag: continue
                title = title_tag.get_text(strip=True)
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
        return results

    # ==========================
    # [7] PubMed (복구됨)
    # ==========================
    def search_pubmed(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        base_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
        try:
            final_query = f"{query} AND {year}[pdat]" if year else query
            search_params = {"db": "pubmed", "term": final_query, "retmode": "json", "retmax": limit}
            
            res = self.safe_request(f"{base_url}/esearch.fcgi", search_params)
            if not res: return []
            
            id_list = res.json().get("esearchresult", {}).get("idlist", [])
            if not id_list: return []

            summary_params = {"db": "pubmed", "id": ",".join(id_list), "retmode": "json"}
            res_sum = self.safe_request(f"{base_url}/esummary.fcgi", summary_params)
            if not res_sum: return []
            
            data = res_sum.json().get("result", {})
            for uid in id_list:
                item = data.get(uid)
                if item:
                    results.append({
                        "source": "PubMed",
                        "title": item.get("title"),
                        "date": item.get('pubdate', 'Unknown'),
                        "authors": [a['name'] for a in item.get('authors', [])],
                        "url": f"https://pubmed.ncbi.nlm.nih.gov/{uid}/",
                        "abstract": "Refer to PubMed link."
                    })
        except: pass
        return results

    # ==========================
    # [8] DOAJ (복구됨)
    # ==========================
    def search_doaj(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        try:
            final_query = f"{query} AND year:{year}" if year else query
            url = f"https://doaj.org/api/v2/search/articles/{final_query}"
            params = {"pageSize": limit}
            
            res = self.safe_request(url, params)
            if res and res.status_code == 200:
                for item in res.json().get("results", []):
                    bibjson = item.get("bibjson", {})
                    results.append({
                        "source": "DOAJ",
                        "title": bibjson.get("title"),
                        "date": bibjson.get("year", "Unknown"),
                        "authors": [a.get("name") for a in bibjson.get("author", [])],
                        "url": bibjson.get("link", [{}])[0].get("url"),
                        "abstract": bibjson.get("abstract", "No abstract.")
                    })
        except: pass
        return results

    # --- [최종 실행: 7개 사이트] ---
    def run_ultimate_search(self, query: str, limit: int = 3, year=None):
        label = f"(Year: {year})" if year else "(All Time)"
        print(f"\n{'='*20} Ultimate-Search: '{query}' {label} {'='*20}")
        
        hf_limit = min(limit, 5) 
        
        # [수정됨] 7개 태스크 전체 리스트
        tasks = [
            (self.search_crossref, "Crossref"),
            (self.search_arxiv, "ArXiv"),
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
                current_limit = hf_limit if name == "Hugging Face" else limit
                papers = func(query, current_limit, year)
                print(f"    -> Found {len(papers)} papers.")
                
                for p in papers:
                    if self.save_summary(p):
                        total_saved += 1
                
                if len(papers) > 0:
                    print("    [Sleep] 서버 예절 준수 (2s)...")
                    time.sleep(2) 
                
            except Exception as e:
                print(f"    [!] Error in {name}: {e}")
        
        print(f"\n[Result] Total {total_saved} documents secured in Batcomputer.")

if __name__ == "__main__":
    engine = UltimateSearchEngine()
    while True:
        q = input("\n[?] Search Keyword (q: quit): ").strip()
        if q in ['q', 'exit']: break
        y = input("[?] Year (Enter for All): ").strip() or None
        
        engine.run_ultimate_search(q, limit=5, year=y)