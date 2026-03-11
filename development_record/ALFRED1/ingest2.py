import os
import re
import time
import requests
import arxiv
from typing import List, Dict

class AcademicSearchEngine:
    def __init__(self, save_dir: str = "batcomputer_knowledge/summaries"):
        self.headers = {
            "User-Agent": "Alfred-RAG-Agent/1.0"
        }
        self.save_dir = save_dir
        
        # 텍스트 저장용 폴더 생성
        if not os.path.exists(self.save_dir):
            os.makedirs(self.save_dir)
            print(f"[*] 텍스트 저장소(Library)를 생성했습니다: {self.save_dir}")

    def sanitize_filename(self, title: str) -> str:
        """제목을 파일명으로 쓸 수 있게 특수문자 제거"""
        safe_title = re.sub(r'[\\/*?:"<>|]', "", title)
        # 파일명이 너무 길면 OS 에러 발생 가능하므로 자름
        return safe_title.strip()[:200]

    def save_summary_text(self, paper: Dict) -> bool:
        """
        PDF 대신 논문 정보를 텍스트 파일로 저장합니다.
        포맷: 제목, 출처, 저자, URL, 초록
        """
        title = paper['title']
        
        # 저장할 내용 구성
        content = []
        content.append(f"Title: {title}")
        content.append(f"Source: {paper['source']}")
        content.append(f"Authors: {', '.join(paper['authors'])}")
        content.append(f"URL: {paper['url']}")
        content.append("-" * 50)
        content.append("Abstract (Summary):")
        
        # 초록이 없으면 '정보 없음' 표시
        abstract_text = paper.get('abstract')
        if not abstract_text:
            abstract_text = "No abstract available via API."
        
        content.append(abstract_text)
        content.append("-" * 50)
        
        # 하나의 문자열로 합침
        full_text = "\n".join(content)

        print(f"\n[*] 정보 기록 중: {title}")

        try:
            filename = self.sanitize_filename(title) + ".txt"
            filepath = os.path.join(self.save_dir, filename)

            # 이미 존재하는지 확인
            if os.path.exists(filepath):
                print(f"    [!] 이미 존재하는 기록입니다. 건너뜁니다.")
                return True

            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(full_text)
                
            print(f"    [V] 텍스트 저장 완료: {filename}")
            return True

        except Exception as e:
            print(f"    [!] 저장 중 에러 발생: {e}")
            return False

    def search_arxiv(self, query: str, max_results: int = 3) -> List[Dict]:
        print(f"[*] ArXiv에서 '{query}' 정보 수집 중...")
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
                    # ArXiv는 줄바꿈이 포함된 초록을 주므로 공백으로 치환
                    "abstract": result.summary.replace("\n", " ")
                })
        except Exception as e:
            print(f"[!] ArXiv 검색 경고: {e}")
        return results

    def search_semantic_scholar(self, query: str, max_results: int = 3) -> List[Dict]:
        print(f"[*] Semantic Scholar에서 '{query}' 정보 수집 중...")
        results = []
        try:
            url = "https://api.semanticscholar.org/graph/v1/paper/search"
            # [수정됨] fields에 'abstract'를 추가하여 초록을 요청함
            params = {
                "query": query, 
                "limit": max_results, 
                "fields": "title,authors,url,abstract,openAccessPdf"
            }
            response = requests.get(url, params=params, headers=self.headers)
            
            if response.status_code == 200:
                data = response.json().get("data", [])
                for item in data:
                    pdf_info = item.get('openAccessPdf')
                    final_url = item.get('url') # 기본 페이지 URL
                    
                    if pdf_info and pdf_info.get('url'):
                        final_url = pdf_info['url'] # PDF 링크가 있으면 우선 사용
                    
                    results.append({
                        "source": "Semantic Scholar",
                        "title": item.get("title"),
                        "authors": [a['name'] for a in item.get('authors', [])] if item.get('authors') else [],
                        "url": final_url,
                        "abstract": item.get('abstract') # API가 줄 수도 있고 안 줄 수도 있음 (None 처리 필요)
                    })
            elif response.status_code == 429:
                print("[!] Semantic Scholar 요청 제한. 대기합니다.")
                time.sleep(2)
        except Exception as e:
            print(f"[!] Semantic Scholar 검색 실패: {e}")
        return results

# --- 실행부 ---
if __name__ == "__main__":
    # 저장 경로를 'summaries' 폴더로 변경
    target_folder = "batcomputer_knowledge/summaries"
    alfred = AcademicSearchEngine(save_dir=target_folder)
    
    print(f"{'='*50}")
    print(f"   [Alfred Light Ingestion] - Metadata Only Mode")
    print(f"   Storage: {target_folder}")
    print(f"{'='*50}")

    while True:
        try:
            keyword = input("\n[?] 검색할 키워드 (종료: q): ").strip()
        except KeyboardInterrupt:
            break

        if keyword.lower() in ['q', 'quit', 'exit']:
            print("[*] 종료합니다.")
            break
        
        if not keyword: continue

        # 검색
        print("-" * 30)
        arxiv_papers = alfred.search_arxiv(keyword, max_results=3)
        sem_papers = alfred.search_semantic_scholar(keyword, max_results=3)
        
        all_papers = arxiv_papers + sem_papers
        
        # 중복 제거
        unique_papers = {p['title']: p for p in all_papers}.values()
        
        print("-" * 30)
        print(f"[*] 총 {len(unique_papers)}개의 문서를 식별했습니다. 텍스트 저장을 시작합니다.")

        # 텍스트 파일로 저장
        success_count = 0
        for paper in unique_papers:
            if alfred.save_summary_text(paper):
                success_count += 1
            # 텍스트 저장은 빠르므로 sleep을 줄여도 되지만, API 호출 빈도 때문에 유지
            time.sleep(0.5) 
                
        print(f"\n[Result] {success_count}건의 요약 정보를 저장했습니다.")