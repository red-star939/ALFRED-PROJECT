import os
import sys
import subprocess
import importlib
import re
import time
import requests
from typing import List, Dict, Optional

# --- [Auto-Install Module] ---
def check_and_install_dependencies():
    required_packages = {
        "requests": "requests",
        "bs4": "beautifulsoup4" # HTML 파싱용
    }
    print("[*] Checking dependencies...")
    for import_name, install_name in required_packages.items():
        try:
            importlib.import_module(import_name)
        except ImportError:
            subprocess.check_call([sys.executable, "-m", "pip", "install", install_name])
    print("[*] Ready.\n")

check_and_install_dependencies()

# ==============================================================================
# [CORE] Batcomputer Archiver (V8.1 - GitHub Focus)
# ==============================================================================
class GitHubArchiver:
    def __init__(self, base_dir: str = "batcomputer_knowledge/quarantine"):
        self.base_dir = base_dir
        self.email = "batcomputer@gotham.city" 
        
        self.headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            "Accept": "application/vnd.github.v3+json", # GitHub API 전용 헤더
            "From": self.email
        }

        if not os.path.exists(self.base_dir): os.makedirs(self.base_dir)

        # GitHub 전용 폴더 생성
        self.source_dir = os.path.join(self.base_dir, "GitHub")
        if not os.path.exists(self.source_dir): os.makedirs(self.source_dir)
            
        print(f"[*] Batcomputer Archiver V8.1 (Target: GitHub) Online.")

    def safe_request(self, url: str, params: dict = None) -> Optional[requests.Response]:
        try:
            # GitHub API 요청 시 인증 헤더 추가 가능 (Rate Limit 회피용)
            # if 'GITHUB_TOKEN' in os.environ: self.headers['Authorization'] = f"token {os.environ['GITHUB_TOKEN']}"
            
            resp = requests.get(url, params=params, headers=self.headers, timeout=15)
            if resp.status_code == 429: # Rate limit
                print("    [!] Rate limit detected. Cooling down...")
                time.sleep(10)
                return requests.get(url, params=params, headers=self.headers)
            elif resp.status_code >= 500:
                return None
            return resp
        except Exception as e: 
            print(f"    [!] Connection Error: {e}")
            return None

    def sanitize_filename(self, title: str) -> str:
        title = re.sub(r'[\\/*?:"<>|]', "", title) # 윈도우 파일명 금지 문자 제거
        title = re.sub(r'[\r\n\t]+', ' ', title)
        return title.strip()[:100]

    def download_file(self, url: str, save_path: str) -> bool:
        """파일 다운로드 (HTML 거부, MD/PDF 허용)"""
        try:
            print(f"    [>] Downloading asset: {url[:60]}...")
            
            with requests.get(url, headers=self.headers, stream=True, timeout=60) as r:
                if r.status_code != 200:
                    print(f"    [!] Download Failed (Status: {r.status_code})")
                    return False
                
                content_type = r.headers.get('Content-Type', '').lower()
                
                # [보안 검사] HTML 페이지면 다운로드 취소 (단, .md 파일은 text/plain으로 올 수 있음)
                if 'text/html' in content_type:
                    print(f"    [!] Rejected: Link is a webpage, not a raw file.")
                    return False
                
                with open(save_path, 'wb') as f:
                    for chunk in r.iter_content(chunk_size=8192):
                        f.write(chunk)
                        
            print(f"    [V] \033[1;36mASSET SECURED\033[0m: {os.path.basename(save_path)}")
            return True
            
        except Exception as e:
            print(f"    [!] Download Error: {e}")
            if os.path.exists(save_path): os.remove(save_path)
            return False

    def save_entry(self, item: Dict) -> bool:
        """GitHub 메타데이터 및 README 저장"""
        source = "GitHub"
        raw_date = str(item.get('date', 'Unknown'))
        
        year_match = re.search(r'\d{4}', raw_date)
        year_folder = year_match.group(0) if year_match else "Unknown_Year"
            
        save_path = os.path.join(self.source_dir, year_folder)
        if not os.path.exists(save_path): os.makedirs(save_path)
        
        clean_title = self.sanitize_filename(item['title'])
        
        # [1] 메타데이터 저장 (.txt)
        txt_filename = f"{clean_title}_info.txt"
        txt_path = os.path.join(save_path, txt_filename)
        
        content = [
            f"Repository: {item['title']}",
            f"Created Date: {item.get('date', 'Unknown')}",
            f"Owner: {', '.join(item.get('authors', []))}",
            f"Raw README URL: {item.get('url', 'N/A')}",
            f"Web URL: {item.get('web_url', 'N/A')}", # 웹 링크 별도 저장
            "-" * 50,
            "Description:",
            str(item.get('abstract', ''))
        ]
        
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write("\n".join(content))
        print(f"    [V] Metadata Logged: {txt_filename[:30]}...")

        # [2] README.md 다운로드 시도
        raw_url = item.get('url')
        if raw_url and raw_url.endswith(".md"):
            md_filename = f"{clean_title}.md"
            md_path = os.path.join(save_path, md_filename)
            
            if not os.path.exists(md_path):
                self.download_file(raw_url, md_path)
            else:
                print(f"    [~] File already exists. Skipping.")
        
        return True

    # ==========================
    # GitHub Surgical Strike Module
    # ==========================
    def search_github(self, query: str, limit: int, year=None) -> List[Dict]:
        results = []
        url = "https://api.github.com/search/repositories"
        
        # [정밀 쿼리]
        q_final = query + (f" created:{year}-01-01..{year}-12-31" if year else "")
        print(f"    [>] Target Acquired: '{q_final}'")
        
        res = self.safe_request(url, {"q": q_final, "sort": "stars", "order": "desc", "per_page": limit})
        
        if res and res.status_code == 200:
            items = res.json().get('items', [])
            print(f"    [!] {len(items)} repositories detected.")
            
            for item in items:
                try:
                    owner = item.get('owner', {}).get('login')
                    repo_name = item.get('name')
                    full_name = item.get('full_name')
                    stars = item.get('stargazers_count', 0)
                    
                    # [Branch Detection] 기본 브랜치(main/master) 감지
                    branch = item.get('default_branch', 'master') 
                    
                    # [Raw URL Construction] README.md 원본 경로 생성
                    # 형식: https://raw.githubusercontent.com/{owner}/{repo}/{branch}/README.md
                    raw_readme_url = f"https://raw.githubusercontent.com/{full_name}/{branch}/README.md"
                    
                    results.append({
                        "source": "GitHub",
                        "title": f"{owner}_{repo_name}_Star{stars}", # 파일명: 작성자_프로젝트_별점
                        "date": item.get('created_at', '')[:10],
                        "authors": [owner],
                        "url": raw_readme_url,   # 다운로드 타겟 (Raw File)
                        "web_url": item.get('html_url'), # 참조용 웹 링크
                        "abstract": item.get('description', 'No description.')
                    })
                except Exception as e:
                    print(f"    [!] Error parsing item: {e}")
                    
        return results

    def execute(self, query: str, limit: int = 3, year=None):
        print(f"\n{'='*20} GitHub Extraction Protocol: '{query}' {'='*20}")
        
        try:
            papers = self.search_github(query, limit, year)
            count = 0
            for p in papers:
                if self.save_entry(p): count += 1
            print(f"\n[Result] Processed {count} entries into {self.source_dir}")
            
        except Exception as e:
            print(f"    [!] Critical Failure: {e}")

if __name__ == "__main__":
    archiver = GitHubArchiver()
    while True:
        q = input("\n[?] GitHub Search Keyword (q: quit): ").strip()
        if q in ['q', 'exit']: break
        y = input("[?] Year (Enter for All): ").strip() or None
        
        # 기본 5개 수집
        archiver.execute(q, limit=5, year=y)