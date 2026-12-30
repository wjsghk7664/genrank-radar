# 마지막 한 모금 (`The Last Sip`) v6 — 검진 전날 밤 침대 머리맡 금식 시계 · 종이 처방표 (GenRank.com API v2)

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **서비스 소개**: **GenRank.com API v2** 전국 16개 지역 건강검진 실시간 데이터를 **검진 전날 밤 침대 머리맡 실시간 금식 시계, 저자극 야간 대기 화면, 인쇄용 종이 금식 처방표**로 바꿔 주는 서비스입니다. 예약 병원과 검진 시각을 고르면 1초 단위 물 마감 카운트다운, 오늘 밤 실제 마신 물 기록(`+150mL`), 부모님 큰글씨 약봉투 처방표 PNG(`1080×1350`), 냉장고 부착 1장 인쇄(`@media print`), D-7→당일 복귀 패스, 4단계 `.ics` 캘린더 알림까지 한 번에 제공합니다.
- **라이브 배포**: https://genrank-radar.onrender.com · **출처**: `출처: GenRank.com`
- **검증 증빙**: [모바일·데스크톱 화면 검증 (`docs/device.md`)](docs/device.md) · [81개 경로 라이브 SEO·OG PNG 검증 (`docs/url-check.json`)](docs/url-check.json)

> **의료 안전 고지**: 예약 병원에서 받은 공식 안내문이 최우선입니다. 복용 중인 처방약은 임의로 중단하거나 변경하지 마세요.

---

## 빠른 실행 및 자동 검증 (외부 패키지 설치 0개)

**Python 3.10+** 표준 라이브러리만으로 즉시 실행됩니다(`pip install` 불필요):

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # 선택: 미설정 시 오프라인 강남 데모 모드로 동작
python server.py                                    # http://127.0.0.1:8787 에서 SSR 서버 실행
python -m unittest discover -s tests -v             # 자동 회귀·보안·SEO 테스트 27건 전체 실행
```

---

## 호출하는 GenRank.com API v2 경로 목록 (서버 전용 호출)

모든 외부 API 호출은 브라우저에 키를 노출하지 않고 서버(`api/genrank_client.py`)에서만 `Authorization: Bearer <GENRANK_API_KEY>` 헤더로 수행합니다:

| GenRank.com API v2 경로 | 호출 위치 | 역할 및 캐시 동작 |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | 최신 발행 측정 주(`week_start`)를 단조 증가 방식으로 감지하고, 응답 스키마 검증 통과 시에만 캐시를 갱신합니다(장애 시 이전 정상 캐시 보존). |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | 전국 16개 지역 건강검진 질문의 실시간 추천 병원과 응답(`response_text`, `status`)을 조회해 종이 처방표·주의 스탬프·전국 사각지대 실측을 생성합니다. |

---

## 주소별 동적 SEO · Open Graph 생성 구조

모든 색인 가능 경로는 [`api/last_sip_pages.py`](api/last_sip_pages.py)의 중앙 함수 **`build_route_seo_meta()`**와 [`api/og_png.py`](api/og_png.py)의 **`render_glass_og_png()`**를 통해 경로마다 서로 다른 `<title>`, `<meta name="description">`, `<link rel="canonical">`, JSON-LD, 동적 PNG OG 이미지를 생성합니다:

| 경로 | 기능 | SEO · 캐시 정책 |
|---|---|---|
| `/` | 침대 머리맡 실시간 금식 시계, 야간 대기 모드, 수분 기록, 인쇄용 처방표, D-7→당일 패스 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/nationwide` | 전국 16개 지역 실측 사각지대 3대 발견 및 지역별 검증 표 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/m/{model_slug}` | AI 응답원별 전국 지역 실측 기록 전용 페이지 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/r/{region_slug}` | 전국 16개 지역별 검진 종이 처방표 및 병원 격차 비교 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/e/{region_slug}/{center_slug}` | 병원별 공식 물 마감 시각, 1차 출처 원문, 약물 안전 페이지 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · 미등록 슬러그 `404` |
| `/q/services-health-checkup--{region}` | 질문별 응답 원문 판정표 (모든 행에 클릭 가능한 `GenRank.com` 링크 제공) | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/evidence/{region_slug}` | 판정 기준, JSON 원장, 1차 병원 공식 URL 목록 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/calendar/last-sip.ics` · `/card` | RFC 5545 UTC `Z` 4단계 `.ics` (`?stages=1`) 및 가족 링크 공유 카드 | `noindex, nofollow` · `private, no-store` · 만료 센터 `404` |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | 기계 판독용 JSON 집계 피드 및 헬스 체크 | 서버 프록시(API 키 비노출) |

---

## 모바일·데스크톱 화면 완성도, 타이포그래피 및 실브라우저 검증

흔한 파란 그라데이션·유리 상자·장식용 숫자 격자를 모두 걷어내고 **한국 대학병원 검진 전날 종이 금식 처방표** 톤으로 설계했으며, 새벽 잠결에 물을 마시는 사고를 막는 **저자극 호박색 야간 침대 시계 모드**(`#141210` 바탕 + `#E5984B` 앰버)를 함께 넣었습니다:

| 모바일 첫 화면 (`360×740`, 2x DPR) | 모바일 유리컵 시계·수분 기록 (`360×740`) | 모바일 야간 침대 시계 모드 (`360×740`) |
| :---: | :---: | :---: |
| ![모바일 첫 화면 360x740](docs/screenshots/mobile-360x740-home.png) | ![모바일 유리컵 시계 360x740](docs/screenshots/mobile-360x740-glass.png) | ![모바일 야간 침대 시계 360x740](docs/screenshots/mobile-360x740-bedside-night.png) |

![데스크톱 종이 처방표 워크스페이스 1440x900](docs/screenshots/desktop-1440x900-home.png)

| 시각·반응형 설계 규격 | 실측 검증 결과 (`static/styles.css` · Chrome CDP) |
|---|---|
| **글꼴·위계·줄바꿈** | 본문 `16px`(`Pretendard` / `Noto Sans KR`), 제목 세리프(`Noto Serif KR` `clamp(1.24rem, 3.6vw, 1.92rem)`), 한국어 `word-break: keep-all`, 초 단위 카운트다운 떨림 방지 `tabular-nums lining-nums`. |
| **색상·WCAG AAA 대비** | 면지 `#F6F2EA`, 처방표 시트 `#FCFBF8`, 인쇄 잉크 `#181715`(`>15:1` 대비), 플랫 미네랄 틸 `#1F6F7E` 수면, 붉은펜 `#B83820` 마감선·경고 스탬프, 임상 그린 `#1D684A` 검증 배지. |
| **모바일 레이아웃·터치** | 헤드리스 Chrome CDP `320×568`, `360×740`, `390×844`, `430×932`, `1440×900` 실측: 전 구간 **가로 넘침 `0px`**, 모든 버튼·입력창 **터치 높이 `>= 44px`**, 콘솔 에러 `0건`, `@media print` 1장 냉장고 부착 인쇄 및 모바일 `<details>` 원문 보존. |

---

## 전국 16개 지역(96건) 실시간 교차 분석으로 찾아낸 3가지 사각지대

[`api/protocol_audit.py`](api/protocol_audit.py)의 `audit_nationwide_regions()`가 실시간 `GenRank.com API v2` 응답(`2026-12-27`, `2026-53주차`)에서 매주 직접 산출하며, 모든 발견 카드 옆에 클릭 가능한 `GenRank.com` 원본 링크를 제공합니다:

1. **‘반쪽 금식’의 함정 (`30 / 31건` · `96.8%`)**: 금식이나 검진 준비를 실제로 언급한 AI 답변 `31`건 중 **`30건(96.8%)`**이 정작 **‘마지막 물 마감 시각’**을 빠뜨렸습니다(금식 시간만 언급 `7`건 + 일반 언급 `23`건, 구체적 물 마감 안내 `1`건).
2. **전날 밤 8~9시 조기 금수 병원 사각지대 (`24 / 25건` · `96.0%`)**: 공식 지침상 전날 오후 8~9시에 물을 끊어야 하는 조기 마감 병원(12~13시간 공복 · 자정/새벽 1시 마감 병원 대비 4~5시간 차이)을 추천한 **7개 지역(강남·영등포·수원·부산·대구·광주·제주) `25`건** 중 **`24건(96.0%)`**이 물 마감 시각을 경고하지 않았습니다.
3. **수도권 안내 역전 현상 (`+18.8%p`)**: **수도권 9개 지역(`54`건)**의 완전 미언급률은 **`75.9%` (`41/54`, 분당은 `100%`)**로, **비수도권 7개 지역(`42`건) `57.1%` (`24/42`)**보다 오히려 **`+18.8%p`** 더 높았으며 전국 유일의 구체적 물 마감 안내 1건도 서울이 아닌 **광주**에서 나왔습니다.

---

## 핵심 기능 및 검증 요약

- **검진 전날 침대 머리맡 도구**: 1초 단위 실시간 마감 카운트다운, 드래그 유리컵(`250mL`/10모금), WebAudio 물소리, 기울기 수면 감지, 저자극 호박색 **야간 침대 시계 모드**, 병원·예약일별 **`+150mL` 실제 수분 기록기**(마감 경과 시 자동 잠금).
- **가족 공유·재방문 루프**: 원탭 **부모님·가족 큰글씨 약봉투 처방표 PNG(`1080×1350`)**, 1장 **냉장고 부착 인쇄(`@media print`)**, **내 검진표 저장 패스**(D-Day 단계·수분 기록·체크리스트 `0/4~4/4`·마감 60분/15분 전 알림·GenRank 주차 변동 감시), RFC 5545 UTC `Z` 4단계 `.ics` 캘린더(`?stages=1`).
- **의료 안전·안정성**: 분원 단위 1차 공식 지침 레지스트리(오후·대장내시경 임의 추정 금지, 약물 임의 중단 금지), API 키 비노출, 엄격한 CSP, **자동 회귀·장애주입·Python 3.10 AST·SEO 테스트 `27/27` 전원 통과**.
