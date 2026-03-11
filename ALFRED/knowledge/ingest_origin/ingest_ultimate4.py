import os
import sys
import subprocess
import importlib
import re
import time
import glob

# --- [Auto-Install Module] 라이브러리 자동 설치 ---
def check_and_install_dependencies():
    required_packages = {
        "requests": "requests",
        "fitz": "pymupdf",         
        "arxiv": "arxiv",
        "bs4": "beautifulsoup4"
    }

    print("[*] Checking system dependencies...")
    for import_name, install_name in required_packages.items():
        try:
            importlib.import_module(import_name)
        except ImportError:
            print(f"    [!] '{install_name}' 모듈이 없습니다. 자동 설치를 시작합니다...")
            try:
                subprocess.check_call([sys.executable, "-m", "pip", "install", install_name])
                print(f"    [V] '{install_name}' 설치 완료.")
            except Exception as e:
                print(f"    [X] 설치 실패: {e}")
                sys.exit(1)
    print("[*] All systems operational.\n")

check_and_install_dependencies()

# --- Imports ---
import requests
import fitz  # PyMuPDF
import arxiv
from bs4 import BeautifulSoup
from typing import List, Dict, Optional

# ==============================================================================
# [CORE] TextPreprocessor (주인님이 제공하신 정제 로직 이식)
# ==============================================================================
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

        # [NEW] 종료 지점 마커 강화
        self.end_markers = [
            # 1. Keywords 계열
            r'(?:\n|\r|\.)\s*Keywords[:\s]',
            r'(?:\n|\r|\.)\s*Key\s+words[:\s]',
            r'(?:\n|\r|\.)\s*Index\s+Terms[:\s]',
            
            # 2. 깨진 Introduction (I NTRODUCTION)
            r'(?:\n|\r|\.|^)\s*(?:1\.?|I\.?|1)?\s*I\s+NTRODUCTION',
            
            # 3. 대문자 INTRODUCTION
            r'(?:\n|\r|\.|^)\s*(?:1\.?|I\.?|1)?\s*INTRODUCTION',
            
            # 4. 일반적인 Introduction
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
        if not match: 
            # Abstract 단어가 없으면 앞부분 1500자 반환 (clean_text 적용)
            return self.clean_text(full_text[:1500])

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
            end_match = re.search(marker, search_area)
            if end_match:
                if end_match.start() < best_end_idx:
                    best_end_idx = end_match.start()
                    found_marker = True
        
        # 마커를 못 찾았으면 최대 3000자까지 끊음
        if not found_marker:
             best_end_idx = min(3000, len(search_area))

        raw_abstract = search_area[:best_end_idx]

        # 3. 정제
        cleaned = self.clean_text(raw_abstract)
        final_polished = self.cleanup_tail(cleaned)

        return final_polished

# ==============================================================================
# [CORE] Universal Search Engine (V5.0 Universal PDF)
# ==============================================================================
class UniversalSearchEngine:
    def __init__(self, base_dir: str = "batcomputer_knowledge/quarantine"):
        self.email = "batcomputer@gotham.city" 
        self.preprocessor = TextPreprocessor()
        
        # [강화된 헤더] PDF 다운로드 시 403 방지
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "From": self.email
        }
        self.base_dir = base_dir

        if not os.path.exists(self.base_dir): os.makedirs(self.base_dir)

        self.sources = [
            "GitHub", "Wikipedia", "DBLP", "Crossref", "ArXiv", 
            "SemanticScholar", "OpenAlex", "HuggingFace", "PubMed", "DOAJ"
        ]
        
        for source in self.sources:
            path = os.path.join(self.base_dir, source)
            if not os.path.exists(path): os.makedirs(path)
            
        print(f"[*] Batcomputer Hyper-Ingest V5.0 (Universal PDF) Online.")

    def safe_request(self, url: str, params: dict = None) -> Optional[requests.Response]:
        try:
            # 타임아웃 20초
            response = requests.get(url, params=params, headers=self.headers, timeout=20)
            if response.status_code == 429:
                time.sleep(5)
                return requests.get(url, params=params, headers=self.headers)
            elif response.status_code >= 500:
                return None
            return response
        except Exception:
            return None

    def sanitize_filename(self, title: str) -> str:
        title = re.sub(r'[\r\n\t]+', ' ', title)
        safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
        safe_title = re.sub(r'\s+', ' ', safe_title)
        return safe_title.strip()[:100]
    
    def validate_content_quality(self, content_list: list) -> bool:
        full_text = " ".join(content_list)
        if len(full_text) < 200: 
            print("    [!] Rejected: Content too short.")
            return False
        error_keywords = ["access denied", "403 forbidden", "enable javascript", "captcha", "cloudflare"]
        if any(k in full_text.lower() for k in error_keywords) and len(full_text) < 1000:
            print("    [!] Rejected: Looks like an error page.")
            return False
        return True

    def fix_arxiv_url(self, url: str) -> str:
        # ArXiv는 여전히 특별 관리가 필요함 (/abs/ -> /pdf/)
        if "arxiv.org/abs/" in url:
            new_url = url.replace("/abs/", "/pdf/")
            if not new_url.endswith(".pdf"): new_url += ".pdf"
            return new_url
        return url

    # === [V5.0 핵심] 범용 PDF 추출 로직 ===
    def extract_abstract_from_pdf(self, pdf_url: str) -> str:
        if not pdf_url: return None
        
        # 1. ArXiv면 전용 수정, 아니면 그대로 사용
        pdf_url = self.fix_arxiv_url(pdf_url)
        temp_filename = "temp_scan.pdf"
        
        try:
            print(f"    [>] Downloading PDF: {pdf_url[:60]}...")
            # stream=True로 헤더부터 받아서 검사
            response = requests.get(pdf_url, headers=self.headers, timeout=30, stream=True)
            
            # [CHECK] 실제 Content-Type이 PDF인지 확인
            content_type = response.headers.get('Content-Type', '').lower()
            if 'pdf' not in content_type:
                # 403 에러나 HTML 페이지가 온 경우
                # print(f"    [!] Not a PDF (Type: {content_type}). Skipping.") 
                return None
            
            if response.status_code == 200:
                with open(temp_filename, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
            else:
                return None

            # PyMuPDF 추출
            extracted_text = ""
            with fitz.open(temp_filename) as doc:
                max_pages = min(2, len(doc))
                for i in range(max_pages):
                    extracted_text += doc[i].get_text() + "\n"

            # 전처리
            if extracted_text:
                cleaned_abstract = self.preprocessor.extract_abstract(extracted_text)
            else:
                cleaned_abstract = None

            if os.path.exists(temp_filename): os.remove(temp_filename)
                
            if not cleaned_abstract or len(cleaned_abstract) < 50:
                return None
                
            print(f"    [V] PDF Scanned! ({len(cleaned_abstract)} chars)")
            return cleaned_abstract

        except Exception as e:
            if os.path.exists(temp_filename):
                try: os.remove(temp_filename)
                except: pass
            # print(f"    [!] PDF Error: {e}") # 디버그 노이즈 줄임
            return None

    def save_summary(self, paper: Dict) -> bool:
        source = paper['source']
        raw_date = str(paper.get('date', 'Unknown'))
        year_match = re.search(r'\d{4}', raw_date)
        if year_match: year_folder = year_match.group(0)
        elif "recent" in raw_date.lower(): year_folder = "Recent"
        else: year_folder = "Unknown_Year"
            
        save_path = os.path.join(self.base_dir, source, year_folder)
        if not os.path.exists(save_path): os.makedirs(save_path)
        
        filename = self.sanitize_filename(paper['title']) + ".txt"
        filepath = os.path.join(save_path, filename)
        
        if os.path.exists(filepath): return False
        
        abstract = paper.get('abstract')
        pdf_url = paper.get('url')
        
        # [V5.0] PDF URL이 있으면 소스 불문하고 무조건 시도
        if pdf_url:
            extracted = self.extract_abstract_from_pdf(pdf_url)
            if extracted:
                abstract = f"[Source: Full PDF Scan]\n{extracted}"
            else:
                # PDF 실패시 기존 메타데이터 abstract 사용
                pass
        
        code_url = paper.get('code_url', 'N/A')
        
        content = [
            f"Title: {paper['title']}",
            f"Date: {paper.get('date', 'Unknown')}",
            f"Source: {source}",
            f"Authors: {', '.join(paper.get('authors', []))}",
            f"URL: {pdf_url or 'N/A'}",
            f"Code URL: {code_url}", 
            "-" * 50,
            "Abstract / Description:",
            str(abstract) or "No description available.",
            "-" * 50
        ]
        
        if not self.validate_content_quality(content): return False

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write("\n".join(content))
            
        log_msg = f"[{year_folder}] {filename[:30]}..."
        print(f"    [V] SAVED: {log_msg}")
        return True

    # --- Search Methods (기존 V4와 동일) ---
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

    def search_openalex(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        params = {"search": query, "per-page": limit}
        if year: params["filter"] = f"publication_year:{year}"
        res = self.safe_request("https://api.openalex.org/works", params)
        if res and res.status_code == 200:
            for item in res.json().get("results", []):
                results.append({"source": "OpenAlex", "title": item.get("title"), "date": item.get('publication_date'), "authors": [a['author']['display_name'] for a in item.get('authorships', [])][:5], "url": item.get("doi"), "abstract": "OpenAlex Metadata."})
        return results

    def search_semantic_scholar(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        params = {"query": query, "limit": limit, "fields": "title,authors,url,abstract,publicationDate,year,openAccessPdf"}
        if year: params["year"] = year
        res = self.safe_request("https://api.semanticscholar.org/graph/v1/paper/search", params)
        if res and res.status_code == 200:
            for item in res.json().get("data", []):
                pdf_url = None
                if item.get('openAccessPdf'): pdf_url = item['openAccessPdf'].get('url')
                if not pdf_url: pdf_url = item.get('url')
                results.append({"source": "SemanticScholar", "title": item.get("title"), "date": item.get('publicationDate') or str(item.get('year')), "authors": [a['name'] for a in item.get('authors', [])], "url": pdf_url, "abstract": item.get("abstract")})
        return results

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

    def search_doaj(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        q_final = f"{query} AND year:{year}" if year else query
        res = self.safe_request(f"https://doaj.org/api/v2/search/articles/{q_final}", {"pageSize": limit})
        if res and res.status_code == 200:
            for item in res.json().get("results", []):
                b = item.get("bibjson", {})
                results.append({"source": "DOAJ", "title": b.get("title"), "date": b.get("year"), "authors": [a.get("name") for a in b.get("author", [])], "url": b.get("link", [{}])[0].get("url"), "abstract": b.get("abstract")})
        return results

    def run_universal_search(self, query: str, limit: int = 3, year=None):
        label = f"(Year: {year})" if year else "(All Time)"
        print(f"\n{'='*20} Hyper-Scan Search: '{query}' {label} {'='*20}")
        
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
        
        print(f"\n[Result] Total {total_saved} items secured in Quarantine.")

if __name__ == "__main__":
    engine = UniversalSearchEngine()
    while True:
        q = input("\n[?] Search Keyword (q: quit): ").strip()
        if q in ['q', 'exit']: break
        y = input("[?] Year (Enter for All): ").strip() or None
        engine.run_universal_search(q, limit=5, year=y)