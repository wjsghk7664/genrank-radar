# GenRank Radar — 교차 AI 브랜드 추천 격차 · 신뢰구간 · 인용 출처 추적기

**언어**: [English](README.md) | **한국어** | [简体中文](README.zh-CN.md) | [日本語](README.ja.md)

**GenRank Radar**는 **GenRank.com 개발 공모전 2027**을 위해 제작된 무의존성(Zero-dependency) 텔레메트리 웹 애플리케이션입니다. 모든 핵심 분석 모듈이 GenRank.com 고유의 주간 다중 AI 측정 구조(`ChatGPT`, `Claude`, `Gemini`, `Naver AI Briefing` 가시성 점수, 95% 신뢰구간, 주간 순위 시계열, 인용 출처 비중)를 필수 입력으로 설계되어, GenRank.com 데이터로부터 직접적인 실무 인사이트를 도출합니다.

---

## 핵심 구현 기능 (100% 실제 동작)

1. **01 // 교차 AI 가시성 격차 매트릭스 (Cross-LLM Divergence Matrix)**
   - 4개 AI 플랫폼의 가시성 점수와 **95% 신뢰구간(CI) 오차 막대**를 Tufte 인라인 SVG 차트로 시각화합니다.
   - 최고 점수 AI 플랫폼과 최저 점수 AI 플랫폼의 **95% 신뢰구간이 서로 겹치지 않는 통계적 유의 격차**($\text{CI}_{\text{low}}(\max) > \text{CI}_{\text{high}}(\min)$)를 자동 탐지합니다.
2. **02 // 주간 순위 쇼크 · 모멘텀 감지기 (Weekly Rank Shock & SNR)**
   - 전주 대비 점수 변동폭($\Delta s$)을 결합 95% CI 노이즈 플로어($\sqrt{\text{hw}_t^2 + \text{hw}_{t-1}^2}$)와 비교합니다.
   - 통계적으로 유의미한 **`BREAKOUT`(급등)**·**`SHOCK_DROP`(급락)**과 단순 샘플링 오차 범위 내 **`WITHIN_CI_NOISE`**를 구분하며, 6주 추세선 + 95% CI 밴드 차트를 제공합니다.
3. **03 // 인용 출처 의존성 그래프 (Citation Source Dependency Graph)**
   - 웹 도메인에서 각 AI 플랫폼으로 이어지는 인용 비중을 이분(Bipartite) SVG 흐름도로 시각화하고, **허핀달-허쉬만 지수(`HHI`)** 기반으로 단일 출처 집중 리스크(`LOW` / `ELEVATED` / `CRITICAL`)를 진단합니다.
4. **04 // 브랜드 대 카테고리 벤치마크 카드 내보내기 & `⌘K` 명령 팔레트**
   - 선택 브랜드와 카테고리 중앙값·상위 75%·1위 점수를 4개 플랫폼별로 비교하고 **Markdown 복사**, **`.md` 다운로드**, UTF-8 BOM **`.csv` 다운로드**를 원클릭 제공합니다.
   - `⌘K`(`Ctrl+K`) 즉시 검색 팔레트, 라이트/다크 듀얼 모드(`ATELIER SILICON`), 전체 운영 상태(`LIVE/DEMO`, `LOADING`, `EMPTY`, `ERROR`), 실시간 **API Connection & Schema Inspector** 드로어를 내장했습니다.

---

## 빠른 실행 (외부 패키지 설치 불필요)

**Python 3.10+** 표준 라이브러리만으로 동작합니다(`pip install` 0개).

```bash
cd contests/genrank2027/app
python server.py
```

브라우저에서 `http://127.0.0.1:8787`에 접속합니다.

### 실시간 `GENRANK_API_KEY` 연동 방법 (공식 GenRank API v2)

1. `https://www.genrank.com/ko-kr/contest`에서 참가 등록(`분당 30 / 일 1,000 / 월 10,000건`, `2027-01-19`까지) 후 `https://www.genrank.com/api-key`에서 `grk_...` 키를 발급받습니다.
2. 소스 코드에 키를 절대 하드코딩하지 말고 환경 변수로 주입합니다:
   ```powershell
   $env:GENRANK_API_KEY = "grk_발급받은_실제_키"
   python server.py
   ```
3. `GENRANK_API_KEY`가 설정되면 백엔드가 공식 GenRank API v2(`GET /categories`, `/categories/{key}/rankings`, `/categories/{key}/matrix` 기반 `mentions`/`trials` 정확 Wilson 95% CI 산출, `/categories/{key}/history`, `/categories/{key}/citations`)를 `Authorization: Bearer`, `language=ko`, `ETag`(`If-None-Match`) 및 `600초` 서버 TTL 캐시로 자동 연동하고 화면 전역에 **`출처: GenRank.com`** 을 명시합니다.
4. 클라우드 배포용 `Dockerfile`과 `render.yaml`(`PORT` 자동 바인딩 + `GENRANK_API_KEY` 시크릿 환경 변수)이 포함되어 있으며, `14/14` 단위·모의 v2·HTTP E2E 테스트를 통과합니다.

> **데이터 출처 투명성 안내**: `GENRANK_API_KEY`가 미연결된 상태에서는 상단 바·배너·내보내기 리포트 전체에 **`DEMO SNAPSHOT — LIVE API KEY 미연결`** 배지를 명확히 표기하여 예시 데이터와 실시간 API 응답을 혼동하지 않도록 설계했습니다.

---

## 정적 호스팅 지원

`static/` 폴더는 Cloudflare Pages, Vercel, GitHub Pages에 정적 파일만으로도 바로 배포할 수 있으며, 백엔드 프록시가 없을 때 자동으로 클라이언트 사이드 스냅샷 미리보기 및 Markdown/CSV 내보내기로 동작합니다.

---

## 자동화 테스트 및 검증

```bash
cd contests/genrank2027/app
python -m unittest discover -s tests -v
```

95% CI 비중첩 수학 검정, 주간 SNR 쇼크 판정, HHI 인용 집중도, Markdown/CSV 내보내기, 호스트 화이트리스트(`genrank.com` 전용), 로컬 HTTP 서버 E2E 응답, 보안·규정 준수 항목을 일괄 검증합니다.
