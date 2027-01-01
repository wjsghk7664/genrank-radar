# 마지막 한 모금 (`The Last Sip`) v7 — 「한 모금, 두 개의 결과」 동시 기울이기 유리컵 & 검진 전날 종이 금식 처방표 (GenRank.com API v2)

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **핵심 기능**: 페이지를 열자마자 한 번만 기울이면 — **「한 모금, 두 개의 결과」**가 **같은 `오전 9:00` 검진 · 같은 `오후 10:00` 시각**에 두 병원 유리컵을 나란히 기울입니다. 조기 마감 병원(`강남세브란스병원 헬스체크업`, 공식 `오후 9:00` 물 포함 금식)은 **`물 금지 봉인 (0mL)`** 붉은 인장과 빈 컵 노크음으로 막히고, 마감 여유가 남은 병원(`서울대학교병원 헬스케어시스템 강남센터`, 공식 8시간 물 금식 → `당일 오전 1:00`)은 **`-25mL`** 물줄기가 그대로 쏟아지며, **GenRank.com API v2** 실시간 AI 답변이 놓친 **같은 지역 4시간 물 마감 격차**를 10초 만에 체감할 수 있습니다. `내 병원 물 시계` 또는 예약 병원을 누르면 개인 실시간 1초 카운트다운, `+150mL` 수분 기록, 부모님 큰글씨 약봉투 PNG(`1080×1350`), 1페이지 냉장고 인쇄용 처방표(`static/print.css`), D-7→D-0 검진 패스, RFC 5545 `.ics` 캘린더 알림으로 바로 전환됩니다.
- **라이브 서비스**: https://genrank-radar.onrender.com · **출처 표기**: `출처: GenRank.com`
- **검증 문서**: [실제 Chrome 6-뷰포트 & 동시 기울이기 검증 (`docs/device.md`)](docs/device.md) · [Chrome 자동 검증 JSON (`docs/phone-audit.json`)](docs/phone-audit.json) · [81개 경로 SEO·OG PNG 검증 (`docs/url-check.json`)](docs/url-check.json)

> **의료 안전 고지**: 두 병원 동시 기울이기 비교는 **체험용 비교**이며 내 저장 예약·수분 기록·캘린더를 변경하지 않습니다. 실제 금식은 항상 예약 병원의 공식 안내문이 최우선이며, 복용 중인 약물은 임의로 중단·변경하지 마세요.

---

## 빠른 실행 및 검증 (외부 패키지 의존성 0개)

**Python 3.10+** 표준 라이브러리만으로 실행됩니다(`pip install` 불필요):

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # 선택: 미설정 시 강남 오프라인 데모(4건 응답) 실행
python server.py                                    # http://127.0.0.1:8787 SSR 서버 기동
python -m unittest discover -s tests -v             # 30개 단위·안전·정규식·SEO·장애주입 테스트 실행
python tests/phone_audit.py                         # 실제 헤드리스 Chrome 320/360/375/390/430/1440px 검증
```

---

## GenRank.com API v2 호출 경로 및 자료별 직접 원본 링크

모든 API 요청은 서버(`api/genrank_client.py`)에서만 `Authorization: Bearer <GENRANK_API_KEY>` 헤더로 실행됩니다(브라우저 JS 비노출 · 코드 미포함). 초기 SSR HTML 안의 모든 병원·지역 발견·AI 모델 행에는 실제 검증된 개별 `GenRank.com` 페이지 링크가 바로 붙습니다:

| GenRank.com API v2 / 공개 페이지 링크 | 호출·표시 위치 | 용도 및 캐시·링크 원칙 |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | 최신 공개 측정 주(`week_start`)를 단조 증가 방식으로 추적해 역행 덮어쓰기를 차단합니다. |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | 전국 16개 지역 건강검진 AI 추천 답변을 조회하며 스키마 검증 통과 시에만 캐시를 갱신하고 장애 시 기존 정상 캐시를 보존합니다. |
| `https://www.genrank.com/ko-kr/e/{entity_slug}` | `api/last_sip_pages.py` | 초기 HTML 6KB 이내 첫 화면, 동시 기울이기 두 컵 아래, 처방표 헤더, 병원 비교 목록에 병원명 링크(`강남세브란스병원 헬스체크업 · GenRank ↗`, `서울대병원 강남센터 · GenRank ↗`)를 직접 연결합니다. |
| `https://www.genrank.com/ko-kr/q/services-health-checkup--{region}` | `api/last_sip_pages.py` | 모든 실측 발견 카드, AI 모델별 행, 원문 판정표 행 옆에 해당 지역 질문 원문 링크를 직접 연결합니다. |
| `https://www.genrank.com/ko-kr/c/services-health-checkup/r/{region}` | `api/last_sip_pages.py` | 상단 출처 칩, 히어로 메타 스탬프, 지역 병원 목록에 지역 순위 페이지를 연결합니다. |

---

## 외부 분리 CSS 아키텍처 및 실제 브라우저 검증

거대한 인라인 `<style>` 블록을 제거하고 역할별 4개 외부 CSS를 `<head>`에 직접 연결해 `<body>`가 약 `2,500자` 부근에서 바로 시작하며 모바일 반응형 코드를 명확하게 검증할 수 있습니다:

- [`static/base.css`](static/base.css) — Editorial Monolith 종이 처방표 토큰(`#F6F2EA` 종이 바탕, `#FCFBF8` 처방지, `#181715` 잉크 대비 `16.04:1`~`17.31:1` WCAG AAA, `#1F6F7E` 물색, `#B83820` 마감 봉인, `#1D684A` 검증 배지), 동시 기울이기 2컵 레이아웃, 야간 저휘도 앰버 화면(`#141210` 바탕 · `#E5984B` 문자).
- [`static/phone.css`](static/phone.css) (`media="(max-width: 760px)"`) — 모바일 전용(`320px`, `360px`, `375px`, `390px`, `430px`): 42px 슬림 상단바, 설명 문단 없이 `360×740` 첫 화면 안에 두 컵 동시 기울이기와 실행 버튼 배치, 4열 줄바꿈 시각 선택기, 모든 버튼 `>= 44px` 터치 영역, `<details class="mobile-excerpt">` 모바일 근거 보존.
- [`static/wide.css`](static/wide.css) (`media="(min-width: 761px)"`) — 데스크톱 2단 비대칭 워크스페이스(`348px` 유리컵 체험 + 종이 처방표) 및 3열 실측 발견 그리드.
- [`static/print.css`](static/print.css) (`media="print"`) — 1페이지 냉장고·침대 머리맡 부착 인쇄용 처방표.

| 모바일 첫 화면 동시 기울이기 (`360×740`, 2×) | 모바일 기울임·봉인 체험 (`360×740`, 2×) | 모바일 내 병원 물 시계 (`360×740`, 2×) |
| :---: | :---: | :---: |
| ![모바일 첫 화면 동시 기울이기 360x740](docs/screenshots/mobile-360x740-home.png) | ![모바일 동시 기울이기 실행 360x740](docs/screenshots/mobile-360x740-split-2200.png) | ![모바일 내 병원 물 시계 360x740](docs/screenshots/mobile-360x740-glass.png) |

![데스크톱 동시 기울이기 워크스페이스 1440x900](docs/screenshots/desktop-1440x900-split-2200.png)

---

## 전국 실측 데이터 교차 발견 (`api/protocol_audit.py`)

`audit_nationwide_regions()`가 동일 측정 주의 실시간 `GenRank.com API v2` 답변과 1차 검증 병원 공식 안내문(`data/hospital_protocols.json`)을 실시간 교차 계산합니다:
- **범위 안내**: 로컬에서 `GENRANK_API_KEY` 미설정 시 강남 오프라인 데모 **4건 응답**(`seoul-gangnam`, `week_start: 2026-12-27`)으로 동작하며, 라이브 16개 지역(`week_start: 2026-12-27`, 6개 AI 모델, **유효 응답 96건**) 기준 아래 3대 발견을 산출합니다:
  1. **밤 10시 1순위 추천 사각지대**: AI가 1순위로 추천한 병원이 오후 8~9시 조기 마감 기관인데 물 마감 시각 경고를 누락해 밤 10시에 이미 금수 구간에 들어가는 사례를 모델·지역별로 집계하고 해당 `/ko-kr/q/...`·`/ko-kr/e/...` 링크를 연결합니다.
  2. **‘반쪽 금식’의 함정 (`30 / 31건` · `96.8%`, 라이브 16지역 기준)**: 금식·준비를 언급한 AI 답변조차 대부분 정작 물 마감 시각을 빠뜨립니다.
  3. **수도권 안내 역전 현상 (`+18.8%p`, 라이브 16지역 기준)**: 수도권 9개 지역(`75.9%` 완전 미언급)이 비수도권 7개 지역(`57.1%`)보다 준비 안내를 더 많이 누락했습니다.

---

## 경로별 동적 SEO · 안전장치 · 자동 검증 요약

- **색인 가능 SSR 경로**: `/`, `/nationwide`, `/m/{model_slug}`, `/r/{region_slug}`, `/e/{region_slug}/{center_slug}`, `/q/services-health-checkup--{region}`, `/evidence/{region_slug}` — 경로별 고유 `<title>`, `<meta description>`, `canonical`, JSON-LD, 고유 PNG OG 이미지(`/og/glass.png`) 동적 생성.
- **개인 유틸리티 경로**: `/calendar/last-sip.ics`(`?stages=1` D-7/D-3/D-1/D-0 UTC `Z` 75바이트 폴딩) 및 `/card`(`noindex, nofollow`, `private, no-store`, 만료 센터 `404`).
- **자동 검증**: **`30 / 30`** 단위·안전·정규식(`"건물 개방"`, `"음식물"`, `"약물"` 오탐 차단)·Python 3.10 AST 테스트(`tests/test_last_sip.py`) + **`tests/phone_audit.py`** 실제 Chrome 6-뷰포트 E2E 검증(`0px` 가로 넘침, 콘솔 오류 `0`건, 동시 비교 시 `localStorage` 격리, 센서 권한 거부 대응, `prefers-reduced-motion`).
