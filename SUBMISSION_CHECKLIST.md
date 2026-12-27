# GenRank.com 개발 공모전 2027 — 제출 전 최종 점검표 (SUBMISSION CHECKLIST)

- **공식 접수·안내 페이지**: `https://www.genrank.com/ko-kr/contest`
- **마감 일시**: `2027-01-11 (월) 23:59 KST` · **결과 발표**: `2027-01-19`
- **예선 구조**: 제출 즉시 AI 자동 심사 (개발 트랙: AI 6모델 중 4개+ 통과 · 탈락 시 마감 전 무제한 수정 및 재제출 가능)
- **최종 배점 (100점)**: AI 심사위원 60점 + 주최 측(이재홍 대표) 40점
- **개발 트랙 동점 시 최우선 기준**: **데이터 활용** (*"GenRank.com 데이터 없이는 서비스가 성립하지 않는가"*) + **완성도**

---

## 1. 제출 전 필수 실행 단계 (사용자 직접 수행)

- [ ] **1단계 — 공모전 참가 등록 & API 키 상향**
  - `https://www.genrank.com/ko-kr/contest` 로그인 후 참가 등록 완료 (`100` → `1,000 req/day` 상향 확인).
- [ ] **2단계 — 실제 `/api/v2` 스키마 경로 1회 대조**
  - 로그인 후 GenRank API 대시보드에 표시되는 정확한 `/api/v2/...` 경로와 JSON 키 이름을 확인.
  - 필요 시 [`config/endpoints.json`](config/endpoints.json)의 `endpoints` 및 `field_mapping`만 수정 (프론트엔드 코드 수정 불필요).
- [ ] **3단계 — 라이브 키 연결 실측 확인**
  - 로컬 터미널에서 `$env:GENRANK_API_KEY = "<YOUR_KEY>"` 설정 후 `python server.py` 실행.
  - 상단 **API INSPECTOR** → `RUN LIVE /api/v2 PROBE`로 HTTP `200` 및 응답 키 확인, 상단 배지가 `LIVE GENRANK API v2`로 전환되는지 검증.
- [ ] **4단계 — 공개 배포 URL 확보 (추천: Render / Fly.io / Cloudflare Workers+Pages)**
  - `GENRANK_API_KEY`는 배포 플랫폼의 Secret/Env에만 등록하고, Git 저장소·프론트엔드 JS 번들에 절대 포함하지 않음.
  - 배포 URL 접속 시 초심자가 별도 설명 없이 바로 4개 탭(`교차 AI 격차` · `주간 쇼크 SNR` · `인용 출처 흐름` · `벤치마크 카드 내보내기`)과 `⌘K` 검색을 끝까지 조작할 수 있는지 확인.
- [ ] **5단계 — 로컬 자동 테스트 재통과 확인**
  - `python -m unittest discover -s tests -v` 전체 PASS 확인.

---

## 2. 실격·감점 방지 규정 자가 감사 (Zero Violations)

- [ ] **미구현 기능 설명 금지 (감점 방지)**: 제출 설명문에 기재한 4개 핵심 기능(교차 AI CI 격차, 주간 SNR 쇼크 감지, HHI 인용 출처 흐름도, Markdown/CSV 벤치마크 내보내기 + `⌘K` + API Inspector) 모두 실제 UI에서 100% 동작함.
- [ ] **AI 심사위원 대상 숨겨진 지시문 / 프롬프트 인젝션 0건 (0점 실격 방지)**:
  - HTML 주석, 투명/숨김 텍스트, CSS `display:none` 텍스트, README, JSON 어디에도 AI 심사위원에게 높은 점수를 유도하는 지시문이 단 1글자도 없음 (`tests/test_genrank_radar.py` 자동 검사 포함).
- [ ] **데이터 출처 정직성**:
  - 라이브 API 키 미연결 시 **`DEMO SNAPSHOT — LIVE API KEY 미연결`** 배지가 UI·리포트 전반에 명시되어 예시 스냅샷을 실데이터로 오인시킬 위험이 없음.
- [ ] **타 프로젝트 비교 문구 0건**:
  - 제출 설명서, UI, README 어디에도 타 서비스·타 프로젝트와의 비교 표/문구가 없음.

---

## 3. 제출 설명문 초안 요약 (사실 기반 · 미구현 문구 없음)

> **서비스명**: GenRank Radar — 교차 AI 브랜드 추천 격차 · 95% 신뢰구간 · 인용 출처 추적기  
> **GenRank.com 데이터 활용 핵심**: ChatGPT·Claude·Gemini·Naver AI Briefing 4개 플랫폼의 주간 가시성 점수, 95% 신뢰구간, 주간 순위 변동, 인용 도메인 비중을 결합해 ① 95% 신뢰구간이 겹치지 않는 플랫폼 간 유의미 추천 격차, ② 신뢰구간 노이즈 플로어를 초과하는 주간 순위 쇼크(SNR), ③ HHI 기반 단일 인용 출처 집중 리스크, ④ 카테고리 중앙값 대비 실무 보고용 Markdown/CSV 벤치마크 카드를 즉시 제공합니다.
