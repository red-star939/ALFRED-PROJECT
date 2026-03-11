import os
import sys
import subprocess
import importlib
import re
import time
import requests
from bs4 import BeautifulSoup
from typing import List, Dict, Optional

# --- [Auto-Install Module] ---
def check_and_install_dependencies():
    required_packages = {
        "requests": "requests",
        "bs4": "beautifulsoup4",
        "arxiv": "arxiv"
    }
    print("[*] Checking dependencies...")
    for import_name, install_name in required_packages.items():
        try:
            importlib.import_module(import_name)
        except ImportError:
            subprocess.check_call([sys.executable, "-m", "pip", "install", install_name])
    print("[*] Ready.\n")

check_and_install_dependencies()
import arxiv

# ==============================================================================
# [CORE] Universal Document Archiver (V8.0 - Full Spectrum)
# ==============================================================================
class UniversalArchiver:
    def __init__(self, base_dir: str = "batcomputer_knowledge/quarantine"):
        self.base_dir = base_dir
        self.email = "batcomputer@gotham.city" 
        
        # [강화된 헤더]
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Referer": "https://www.google.com/",
            "From": self.email
        }

        if not os.path.exists(self.base_dir): os.makedirs(self.base_dir)

        # 10대 소스 폴더 생성
        self.sources = [
            "GitHub", "Wikipedia", "DBLP", "Crossref", "ArXiv", 
            "SemanticScholar", "OpenAlex", "HuggingFace", "PubMed", "DOAJ"
        ]
        for source in self.sources:
            path = os.path.join(self.base_dir, source)
            if not os.path.exists(path): os.makedirs(path)
            
        print(f"[*] Batcomputer Archiver V8.0 (Full Spectrum) Online.")

    def safe_request(self, url: str, params: dict = None) -> Optional[requests.Response]:
        try:
            resp = requests.get(url, params=params, headers=self.headers, timeout=15)
            if resp.status_code == 429: # Rate limit
                time.sleep(5)
                return requests.get(url, params=params, headers=self.headers)
            elif resp.status_code >= 500:
                return None
            return resp
        except: return None

    def sanitize_filename(self, title: str) -> str:
        title = re.sub(r'[\\/*?:"<>|]', "", title)
        title = re.sub(r'[\r\n\t]+', ' ', title)
        title = re.sub(r'\s+', ' ', title)
        return title.strip()[:100]

    def fix_pdf_url(self, url: str) -> str:
        """각종 사이트의 뷰어 링크를 PDF 다운로드 링크로 변환"""
        if not url: return None
        url = str(url).strip()
        
        # 1. ArXiv
        if "arxiv.org/abs/" in url:
            url = url.replace("/abs/", "/pdf/")
            if not url.endswith(".pdf"): url += ".pdf"
            
        # 2. OpenReview
        elif "openreview.net/forum" in url:
            url = url.replace("/forum", "/pdf")
            
        # 3. ScienceDirect / Elsevier (API 키 없으면 힘들지만 시도는 해봄)
        # 4. PubMed Central (PMC) - HTML 링크일 경우 PDF 추측은 어렵지만 일단 유지
        
        return url

    def download_file(self, url: str, save_path: str) -> bool:
        """파일 다운로드 시도 (HTML이면 거부)"""
        try:
            print(f"    [>] Downloading raw file: {url[:60]}...")
            
            with requests.get(url, headers=self.headers, stream=True, timeout=60) as r:
                if r.status_code != 200:
                    print(f"    [!] Download Failed (Status: {r.status_code})")
                    return False
                
                content_type = r.headers.get('Content-Type', '').lower()
                # HTML 페이지면 다운로드 취소 (PDF나 바이너리만 받음)
                if 'text/html' in content_type:
                    print(f"    [!] Rejected: Link is a webpage, not a file.")
                    return False
                
                with open(save_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        f.write(chunk)
                        
            print(f"    [V] \033[1;36mFILE SAVED\033[0m: {os.path.basename(save_path)}")
            return True
            
        except Exception as e:
            print(f"    [!] Download Error: {e}")
            if os.path.exists(save_path): os.remove(save_path)
            return False

    def save_entry(self, paper: Dict) -> bool:
        """메타데이터 저장 후, 가능하면 원본 파일 다운로드"""
        source = paper['source']
        raw_date = str(paper.get('date', 'Unknown'))
        
        year_match = re.search(r'\d{4}', raw_date)
        year_folder = year_match.group(0) if year_match else "Unknown_Year"
            
        save_path = os.path.join(self.base_dir, source, year_folder)
        if not os.path.exists(save_path): os.makedirs(save_path)
        
        clean_title = self.sanitize_filename(paper['title'])
        
        # [1] 메타데이터 저장 (.txt)
        txt_filename = f"{clean_title}_info.txt"
        txt_path = os.path.join(save_path, txt_filename)
        
        # 내용이 없는 경우를 대비해 기본값 설정
        abstract_text = str(paper.get('abstract', ''))
        if not abstract_text or len(abstract_text) < 10:
            abstract_text = "No abstract available. Check original URL."

        content = [
            f"Title: {paper['title']}",
            f"Date: {paper.get('date', 'Unknown')}",
            f"Source: {source}",
            f"Authors: {', '.join(paper.get('authors', []))}",
            f"URL: {paper.get('url', 'N/A')}",
            f"Code URL: {paper.get('code_url', 'N/A')}", 
            "-" * 50,
            "Abstract:",
            abstract_text
        ]
        
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write("\n".join(content))
        print(f"    [V] Info Saved: {txt_filename[:30]}...")

        # [2] 원본 파일 다운로드 시도
        raw_url = paper.get('url')
        if raw_url:
            target_url = self.fix_pdf_url(raw_url)
            
            # 다운로드 시도 조건: URL이 .pdf로 끝나거나 특정 도메인인 경우
            should_try_download = False
            
            lower_url = target_url.lower()
            if ".pdf" in lower_url or ".epub" in lower_url:
                should_try_download = True
            elif "arxiv.org/pdf" in target_url:
                should_try_download = True
            elif "openreview.net/pdf" in target_url:
                should_try_download = True
            elif source == "DOAJ": # DOAJ는 링크가 대부분 Full Text
                should_try_download = True
            elif source == "SemanticScholar" and paper.get('has_pdf'):
                should_try_download = True

            if should_try_download:
                # 확장자 추측 (기본 pdf)
                ext = ".pdf"
                if ".epub" in lower_url: ext = ".epub"
                
                bin_filename = f"{clean_title}{ext}"
                bin_path = os.path.join(save_path, bin_filename)
                
                if not os.path.exists(bin_path):
                    self.download_file(target_url, bin_path)
                else:
                    print(f"    [~] File already exists. Skipping.")
        
        return True

    # ==========================
    # Search Modules (All 10 Channels)
    # ==========================
    
    # 1. GitHub
    def search_github(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://api.github.com/search/repositories"
        q_final = query + (f" created:{year}-01-01..{year}-12-31" if year else "")
        res = self.safe_request(url, {"q": q_final, "sort": "stars", "order": "desc", "per_page": limit})
        if res and res.status_code == 200:
            for item in res.json().get('items', []):
                results.append({
                    "source": "GitHub", "title": item.get('full_name'), "date": item.get('created_at', '')[:10], 
                    "authors": [item.get('owner', {}).get('login')], "url": item.get('html_url'), "abstract": item.get('description')
                })
        return results

    # 2. Wikipedia
    def search_wikipedia(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://en.wikipedia.org/w/api.php"
        res = self.safe_request(url, {"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": limit})
        if res and res.status_code == 200:
            for item in res.json().get('query', {}).get('search', []):
                snippet = BeautifulSoup(item.get('snippet', ''), "html.parser").get_text()
                results.append({
                    "source": "Wikipedia", "title": item.get('title'), "date": "Encyclopedia", 
                    "authors": ["Wikipedia"], "url": f"https://en.wikipedia.org/?curid={item.get('pageid')}", "abstract": snippet
                })
        return results

    # 3. DBLP
    def search_dblp(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://dblp.org/search/publ/api"
        q_final = f"{query} year:{year}" if year else query
        res = self.safe_request(url, {"q": q_final, "h": limit, "format": "json"})
        if res and res.status_code == 200:
            for hit in res.json().get('result', {}).get('hits', {}).get('hit', []):
                info = hit.get('info', {})
                authors = info.get('authors', {}).get('author', [])
                if isinstance(authors, dict): authors = [authors] # 단일 저자 처리
                if isinstance(authors, list): authors = [a.get('text', str(a)) if isinstance(a, dict) else str(a) for a in authors]
                
                results.append({
                    "source": "DBLP", "title": info.get('title'), "date": info.get('year'), 
                    "authors": authors, "url": info.get('url'), "abstract": f"Venue: {info.get('venue')}"
                })
        return results

    # 4. Crossref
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
                    pdf_link = None
                    if 'link' in item: # PDF 링크 찾기 시도
                        for l in item['link']:
                            if l.get('content-type') == 'application/pdf':
                                pdf_link = l.get('URL')
                                break
                    
                    results.append({
                        "source": "Crossref", "title": item['title'][0], "date": pub_date, 
                        "authors": [f"{a.get('given','')} {a.get('family','')}" for a in item.get('author', [])][:3], 
                        "url": pdf_link or item.get('URL'), "abstract": "Metadata from Crossref"
                    })
                except: pass
        return results

    # 5. ArXiv
    def search_arxiv(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        try:
            q_final = f"{query} AND submittedDate:[{year}01010000 TO {year}12312359]" if year else query
            client = arxiv.Client(page_size=limit, delay_seconds=3.0, num_retries=3)
            for r in client.results(arxiv.Search(query=q_final, max_results=limit, sort_by=arxiv.SortCriterion.Relevance)):
                results.append({
                    "source": "ArXiv", "title": r.title, "date": r.published.strftime("%Y-%m-%d"), 
                    "authors": [a.name for a in r.authors], "url": r.pdf_url, "abstract": r.summary.replace("\n", " ")
                })
        except: pass
        return results

    # 6. Semantic Scholar
    def search_semantic_scholar(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        params = {"query": query, "limit": limit, "fields": "title,authors,url,abstract,publicationDate,year,openAccessPdf"}
        if year: params["year"] = year
        res = self.safe_request("https://api.semanticscholar.org/graph/v1/paper/search", params)
        if res and res.status_code == 200:
            for item in res.json().get("data", []):
                pdf_url = None
                has_pdf = False
                if item.get('openAccessPdf'): 
                    pdf_url = item['openAccessPdf'].get('url')
                    has_pdf = True
                
                results.append({
                    "source": "SemanticScholar", "title": item.get("title"), 
                    "date": item.get('publicationDate') or str(item.get('year')), 
                    "authors": [a['name'] for a in item.get('authors', [])], "url": pdf_url or item.get('url'), 
                    "abstract": item.get("abstract"), "has_pdf": has_pdf
                })
        return results

    # 7. OpenAlex
    def search_openalex(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        params = {"search": query, "per-page": limit}
        if year: params["filter"] = f"publication_year:{year}"
        res = self.safe_request("https://api.openalex.org/works", params)
        if res and res.status_code == 200:
            for item in res.json().get("results", []):
                pdf_url = item.get("open_access", {}).get("oa_url")
                results.append({
                    "source": "OpenAlex", "title": item.get("title"), "date": item.get('publication_date'), 
                    "authors": [a['author']['display_name'] for a in item.get('authorships', [])][:3], 
                    "url": pdf_url or item.get("doi"), "abstract": "Metadata from OpenAlex"
                })
        return results

    # 8. Hugging Face
    def search_huggingface(self, query: str, limit: int, year=None) -> List[Dict]:
        if year and int(year) < 2023: return []
        results = []
        res = self.safe_request(f"https://huggingface.co/papers?q={query}")
        if res and res.status_code == 200:
            soup = BeautifulSoup(res.text, 'html.parser')
            for article in soup.find_all('article')[:limit]:
                try: 
                    link = "https://huggingface.co" + article.find('a')['href']
                    results.append({
                        "source": "HuggingFace", "title": article.find('h3').get_text(strip=True), 
                        "date": "Recent", "authors": ["Community"], "url": link, "abstract": "HF Paper Page"
                    })
                except: pass
        return results

    # 9. PubMed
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
                    if item: 
                        # PMC 링크가 있는지 확인 (PMC가 있으면 PDF 가능성 높음)
                        pmc_id = None
                        for aid in item.get('articleids', []):
                            if aid.get('idtype') == 'pmc':
                                pmc_id = aid.get('value')
                                break
                        
                        pdf_url = f"https://www.ncbi.nlm.nih.gov/pmc/articles/{pmc_id}/pdf/" if pmc_id else None
                        
                        results.append({
                            "source": "PubMed", "title": item.get("title"), "date": item.get('pubdate'), 
                            "authors": [a['name'] for a in item.get('authors', [])], 
                            "url": pdf_url or f"https://pubmed.ncbi.nlm.nih.gov/{uid}/", "abstract": "Refer to link."
                        })
        return results

    # 10. DOAJ (Directory of Open Access Journals)
    def search_doaj(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        q_final = f"{query} AND year:{year}" if year else query
        res = self.safe_request(f"https://doaj.org/api/v2/search/articles/{q_final}", {"pageSize": limit})
        if res and res.status_code == 200:
            for item in res.json().get("results", []):
                b = item.get("bibjson", {})
                link = b.get("link", [{}])[0].get("url")
                results.append({
                    "source": "DOAJ", "title": b.get("title"), "date": b.get("year"), 
                    "authors": [a.get("name") for a in b.get("author", [])], 
                    "url": link, "abstract": b.get("abstract")
                })
        return results

    # --- Runner ---
    def run_archiver(self, query: str, limit: int = 3, year=None):
        print(f"\n{'='*20} Universal Archiver: '{query}' {'='*20}")
        
        tasks = [
            (self.search_arxiv, "ArXiv"),
            (self.search_semantic_scholar, "Semantic Scholar"),
            (self.search_github, "GitHub"),
            (self.search_openalex, "OpenAlex"),
            (self.search_doaj, "DOAJ"),
            (self.search_pubmed, "PubMed"),
            (self.search_dblp, "DBLP"),
            (self.search_crossref, "Crossref"),
            (self.search_huggingface, "Hugging Face"),
            (self.search_wikipedia, "Wikipedia")
        ]
        
        count = 0
        for func, name in tasks:
            print(f"[*] Contacting {name}...")
            try:
                papers = func(query, limit, year)
                print(f"    -> Found {len(papers)} candidates.")
                for p in papers:
                    if self.save_entry(p): count += 1
            except Exception as e:
                print(f"    [!] Error in {name}: {e}")
        
        print(f"\n[Result] Processed {count} entries into {self.base_dir}")

if __name__ == "__main__":
    archiver = UniversalArchiver()
    while True:
        q = input("\n[?] Search Keyword (q: quit): ").strip()
        if q in ['q', 'exit']: break
        y = input("[?] Year (Enter for All): ").strip() or None
        archiver.run_archiver(q, limit=5, year=y)