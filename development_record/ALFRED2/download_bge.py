import os

# ==========================================
# [설정] 데이터 주권 확보: 사용자 지정 경로
# ==========================================
# r"..." (Raw String)을 사용하여 윈도우 경로 백슬래시(\) 오류를 방지합니다.
CUSTOM_DB_PATH = r"C:\Users\USER\Desktop\ALF\DB"

# 1. 환경 변수 강제 설정 (Hijacking Default Path)
# 라이브러리가 로드되기 전에 캐시 경로를 바꿔치기합니다.
os.environ['HF_HOME'] = CUSTOM_DB_PATH

# 폴더가 없으면 생성 (안전장치)
if not os.path.exists(CUSTOM_DB_PATH):
    os.makedirs(CUSTOM_DB_PATH)
    print(f"[시스템] 지정된 경로에 폴더를 생성했습니다: {CUSTOM_DB_PATH}")

print(f"[시스템] 타겟 저장소: {CUSTOM_DB_PATH}")
print("[시스템] BGE-M3 시신경(Embedding Model) 다운로드 시작...")

# 2. 라이브러리 임포트 (환경변수 설정 후 임포트해야 적용됨)
from FlagEmbedding import BGEM3FlagModel

# 3. 모델 로드 (이 시점에 지정된 폴더로 다운로드가 진행됩니다)
# use_fp16=True: 속도를 위해 16비트 모드로 로드 (메모리 절약)
try:
    model = BGEM3FlagModel('BAAI/bge-m3', use_fp16=True) 
    print("[시스템] 다운로드 완료. 지정된 로컬 폴더(ALF/DB)에 저장되었습니다.")
except Exception as e:
    print(f"\n[치명적 오류] 다운로드 실패: {e}")
    print("인터넷 연결을 확인하거나, 경로 권한을 확인하십시오.")
    exit()

# 4. 성능 테스트 (기존 로직 유지)
sentence_1 = "알프레드는 배트맨의 집사입니다."
sentence_2 = "Alfred is the butler of Batman."
sentence_3 = "오늘 점심 뭐 먹지?"

# 문장을 벡터(숫자)로 변환
# batch_size와 max_length는 Pro급 튜닝을 위해 명시적으로 지정
embeddings_1 = model.encode(sentence_1, batch_size=12, max_length=8192)['dense_vecs']
embeddings_2 = model.encode(sentence_2)['dense_vecs']
embeddings_3 = model.encode(sentence_3)['dense_vecs']

# 유사도 계산 (내적)
similarity_high = embeddings_1 @ embeddings_2.T 
similarity_low = embeddings_1 @ embeddings_3.T 

print(f"\n[성능 테스트]")
print(f"1. 한-영 유사도 (기대값: 높음): {similarity_high:.4f}")
print(f"2. 엉뚱한 문장 (기대값: 낮음): {similarity_low:.4f}")

if similarity_high > similarity_low:
    print("[결과] 모델 정상 작동. 알프레드가 이제 '의미'를 이해합니다.")
    print(f"      -> 저장 위치 확인: {CUSTOM_DB_PATH}")
else:
    print("[경고] 모델 연산 오류.")