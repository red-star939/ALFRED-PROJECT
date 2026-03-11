import os
import sys
import re
import time
import requests
from typing import List, Dict, Optional

# ==============================================================================
# [CORE] Batcomputer Archiver (V8.3 - Classified Sector System)
# ==============================================================================
class WikiArchiver:
    def __init__(self, base_dir: str = "batcomputer_knowledge/quarantine"):
        self.base_dir = base_dir
        self.email = "batcomputer@gotham.city" 
        
        self.headers = {
            "User-Agent": "Batcomputer-Bot/8.3 (Classified)",
            "From": self.email
        }
        
        # [섹터 정의] 지식의 성격에 따른 분류
        self.sectors = {
            "0": "General_Concept",   # 방대한 지식 (정의, 역사, 배경)
            "1": "Deep_Technical"     # 특수 지식 (구현, 알고리즘, 문법)
        }

        # 기본 디렉토리 생성
        if not os.path.exists(self.base_dir): os.makedirs(self.base_dir)
        print(f"[*] Batcomputer Archiver V8.3 (Classified Sector System) Online.")

    def sanitize_filename(self, title: str) -> str:
        title = re.sub(r'[\\/*?:"<>|]', "", title)
        title = re.sub(r'[\r\n\t]+', ' ', title)
        return title.strip()[:100]

    def save_to_sector(self, title: str, content: str, url: str, sector_key: str) -> bool:
        """지정된 섹터(폴더)에 지식을 격리 저장"""
        try:
            sector_name = self.sectors.get(sector_key, "Unclassified")
            
            # 경로: batcomputer_knowledge/quarantine/Wikipedia/{Sector_Name}
            save_path = os.path.join(self.base_dir, "Wikipedia", sector_name)
            if not os.path.exists(save_path): os.makedirs(save_path)
            
            clean_title = self.sanitize_filename(title)
            filename = f"{clean_title}.txt"
            full_path = os.path.join(save_path, filename)
            
            # 메타데이터 헤더 + 본문
            full_text = (
                f"Title: {title}\n"
                f"Sector: {sector_name}\n" # 저장된 섹터 명시
                f"Source: Wikipedia\n"
                f"URL: {url}\n"
                f"Retrieved: {time.strftime('%Y-%m-%d')}\n"
                f"{'-'*50}\n\n"
                f"{content}"
            )
            
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(full_text)
                
            print(f"    [V] Saved to [{sector_name}]: {filename}")
            return True
        except Exception as e:
            print(f"    [!] Save Error: {e}")
            return False

    def search_wikipedia(self, query: str, sector_key: str, limit: int = 3):
        sector_name = self.sectors.get(sector_key, "Unknown")
        print(f"    [>] Target: '{query}' -> Routing to Sector: [{sector_name}]")
        
        base_url = "https://en.wikipedia.org/w/api.php"
        
        # 1. 검색
        search_params = {
            "action": "query", "list": "search", "srsearch": query,
            "format": "json", "srlimit": limit
        }
        
        try:
            s_res = requests.get(base_url, params=search_params, headers=self.headers, timeout=10)
            if s_res.status_code != 200: return

            search_results = s_res.json().get('query', {}).get('search', [])
            if not search_results:
                print("    [!] No results found.")
                return

            # 2. 본문 추출
            for item in search_results:
                page_id = item['pageid']
                title = item['title']
                
                content_params = {
                    "action": "query", "prop": "extracts|info", "pageids": page_id,
                    "explaintext": True, "inprop": "url", "format": "json"
                }
                
                c_res = requests.get(base_url, params=content_params, headers=self.headers, timeout=10)
                pages = c_res.json().get('query', {}).get('pages', {})
                
                for _, page_data in pages.items():
                    full_text = page_data.get('extract', '')
                    page_url = page_data.get('fullurl', '')
                    
                    if len(full_text) < 200: continue # 너무 짧은 문서 패스
                        
                    # 지정된 섹터로 저장 요청
                    self.save_to_sector(title, full_text, page_url, sector_key)
                    
        except Exception as e:
            print(f"    [!] Wiki Module Error: {e}")

    def execute(self):
        while True:
            print(f"\n{'='*10} Batcomputer Input Terminal {'='*10}")
            q = input("[?] Search Concept (q: quit): ").strip()
            if q in ['q', 'exit']: break
            
            print("    [Select Sector]")
            print("    [0] General Concept (Broad Knowledge, History, Definitions)")
            print("    [1] Deep Technical  (Algorithms, Code Specs, Math)")
            
            sector = input("    [?] Sector Code (0/1): ").strip()
            if sector not in ['0', '1']:
                print("    [!] Invalid Sector. Defaulting to General(0).")
                sector = '0'
                
            self.search_wikipedia(q, sector, limit=3)
            print(f"\n[Status] Task Complete.")

if __name__ == "__main__":
    archiver = WikiArchiver()
    archiver.execute()