# 마지막 한 모금 (`The Last Sip`) v5 — GenRank.com API v2 기반 건강검진 물 마감 처방 시계

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **서비스 소개**: **GenRank.com API v2** 전국 16개 지역 건강검진 AI 추천 응답을 **검진 전날 밤 종이 금식 처방표**로 바꿔, 어제 물어본 AI에 따른 4시간 물 마감 격차와 누락된 금식·약물 경고를 붉은펜으로 대조하고, D-7~당일 재방문 패스·가족 카톡용 처방표 PNG·`.ics` 캘린더 알림까지 한 번에 제공합니다.
- **라이브 배포**: https://genrank-radar.onrender.com · **출처**: `출처: GenRank.com`
- **검증 증빙**: [모바일·데스크톱 화면 검증 (`docs/device.md`)](docs/device.md) · [경로·SEO 무결성 리포트 (`docs/url-check.json`)](docs/url-check.json)

> **의료 안전 고지**: 예약 병원에서 받은 공식 안내문이 최우선입니다. 복용 중인 처방약은 임의로 중단하거나 변경하지 마세요.

---

## 빠른 실행 및 자동 검증 (외부 패키지 설치 0개)

**Python 3.10+** 표준 라이브러리만으로 즉시 실행됩니다(`pip install` 불필요):

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"   # 선택: 미설정 시 오프라인 강남 데모 모드로 동작
python server.py                                    # http://127.0.0.1:8787 에서 SSR 서버 실행
python -m unittest discover -s tests -v             # 자동 회귀·보안·SEO 테스트 26건 전체 실행
```

---

## 호출하는 GenRank.com API v2 경로 목록 (서버 전용 호출)

모든 외부 API 호출은 브라우저에 키를 노출하지 않고 서버(`api/genrank_client.py`)에서만 `Authorization: Bearer <GENRANK_API_KEY>` 헤더로 수행합니다:

| GenRank.com API v2 경로 | 호출 위치 | 역할 및 캐시 동작 |
|---|---|---|
| `GET /api/v2/runs?language=ko&weeks=4` | `api/genrank_client.py` | 최신 발행 측정 주(`week_start`)를 단조 증가 방식으로 감지하고, 응답 스키마 검증 통과 시에만 캐시를 갱신합니다(장애 시 이전 정상 캐시 보존). |
| `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` | `api/genrank_client.py` | 전국 16개 지역 건강검진 질문의 실시간 AI 답변(`response_text`, `status`)과 추천 병원을 조회해 물 마감 시계·붉은펜 검수·전국 누락 집계를 생성합니다. |

---

## 주소별 동적 SEO · Open Graph 생성 구조

모든 색인 가능 경로는 [`api/last_sip_pages.py`](api/last_sip_pages.py)의 중앙 함수 **`build_route_seo_meta()`**와 [`api/og_png.py`](api/og_png.py)의 **`render_glass_og_png()`**를 통해 경로마다 서로 다른 `<title>`, `<meta name="description">`, `<link rel="canonical">`, JSON-LD, 동적 PNG OG 이미지를 생성합니다:

| 경로 | 기능 | SEO · 캐시 정책 |
|---|---|---|
| `/` | 검진 전날 금식 처방표, 내 검진표 고정 패스, 유리컵 시계, AI 붉은펜 검수 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/nationwide` | 전국 16개 지역 × 6개 AI 모델 준비 정보 누락 집계 및 지역별 표 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/m/{model_slug}` | AI 모델 1종별 전국 지역 실측 기록 전용 페이지 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/r/{region_slug}` | 전국 16개 지역별 건강검진 물 마감 시계 및 병원 격차 비교 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `WebApplication` JSON-LD |
| `/e/{region_slug}/{center_slug}` | 병원별 공식 물 마감 시각, 1차 출처 원문, 약물 안전 페이지 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · 미등록 슬러그 `404` |
| `/q/services-health-checkup--{region}` | 질문별 AI 답변 원문 판정표 (모든 행에 클릭 가능한 `GenRank.com` 링크 제공) | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `WebPage` JSON-LD |
| `/evidence/{region_slug}` | 판정 기준, JSON 원장, 1차 병원 공식 URL 목록 | 색인 가능 SSR · 고유 `<title>`/`meta`/OG PNG · `Dataset` JSON-LD |
| `/calendar/last-sip.ics` · `/card` | RFC 5545 UTC `Z` 4단계 `.ics` (`?stages=1`) 및 가족 링크 공유 카드 | `noindex, nofollow` · `private, no-store` · 만료 센터 `404` |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | 기계 판독용 JSON 집계 피드 및 헬스 체크 | 서버 프록시(API 키 비노출) |
| `/sitemap.xml` · `/robots.txt` · `/og/glass.png` | 주간 자동 갱신 사이트맵 및 표준 라이브러리 PNG OG 생성기 | 실시간 `week_start` 기준 `lastmod` 반영 |

---

## 에디토리얼 처방표 디자인 및 모바일(`320×568`~`1440×900`) 실측 검증

흔한 파란 물 그라데이션·유리 상자·숫자 카드 격자를 완전히 걷어내고, 실제 **한국 대학병원 검진 전날 금식 처방표** 톤(`static/styles.css` — 코튼 종이 `#F6F2EA`, 먹물 잉크 `#181715`, 단색 미네랄 틸 `#1F6F7E`, 주홍 마감선 `#B83820`, `2px` 인쇄 룰)으로 설계했습니다. 실제 헤드리스 Google Chrome CDP(`Emulation.setDeviceMetricsOverride`)로 `320×568`·`360×740`·`390×844`·`430×932`·`1440×900` 전 해상도를 검증해 **가로 넘침 `0 px` · 터치 타깃 `38/38` (`>= 44 px`) · 콘솔 오류 `0`건**을 확인했습니다(상세 표: [`docs/device.md`](docs/device.md)):

| 모바일 첫 화면 (`360×740`) | 모바일 잉크 유리컵 (`360×740`) | 모바일 처방표·액션 (`360×740`) |
| :---: | :---: | :---: |
| ![Mobile Home 360x740](docs/screenshots/mobile-360x740-home.png) | ![Mobile Glass 360x740](docs/screenshots/mobile-360x740-glass.png) | ![Mobile Return Pass 360x740](docs/screenshots/mobile-360x740-return-pass.png) |

| 데스크톱 금식 처방표 (`1440×900`) | 데스크톱 전국 집계 (`1440×900`) |
| :---: | :---: |
| ![Desktop Home 1440x900](docs/screenshots/desktop-1440x900-home.png) | ![Desktop Nationwide 1440x900](docs/screenshots/desktop-1440x900-nationwide.png) |

---

## GenRank.com API v2 전국 16개 지역 실측 발견

**GenRank.com API v2**의 전국 16개 지역 × 6개 AI 모델(**유효 응답 `96`건**, 측정 주 `2026-12-27`)을 병원 1차 공식 주의사항 원문과 전수 대조한 실측 결과입니다:

| 실측 지표 (`2026-12-27`, 전국 `16`개 지역 · 유효 AI 답변 `96`건) | 건수 | 비율 |
|---|---:|---:|
| 구체적 **물 마감 시각**을 안내한 답변 (`water_specific`) | **`1 / 96`** | **`1.0%`** |
| **복용 약물 주의**(혈압·당뇨·항혈전제)를 언급한 답변 | **`1 / 96`** | **`1.0%`** |
| 금식·물 안내가 **전혀 없는** 답변 (`none`) | **`65 / 96`** | **`67.7%`** |
| **AI 모델별 1순위 병원 물 마감 격차** (강남 오전 `9:00` 검진 기준) | **`4.0시간`** | `21:00` ↔ `01:00` |
| **지역 내 검증 병원 전체 물 마감 격차** (강남 오전 `9:00` 기준) | **`5.0시간`** | `20:00` ↔ `01:00` |

- **엄격한 의료 정직성 (`identity_verified` vs `has_numeric_cutoff`)**: 분원·지역 교차 오매칭을 원천 차단하며, 조건형 안내·대장내시경(`prep=colon`)·미검증 기관은 숫자 마감 시각을 절대 추정하지 않습니다.

---

## v5 핵심 기능

1. **첫 화면 즉시 사용 + 내 검진표 고정 패스 (`#saved-pass-bar`)**: 병원·시각·날짜를 바로 골라 물 마감 시각을 읽고, **내 검진표로 저장** 버튼 1번으로 기기에 고정합니다(재방문 시 자동 복원, D-Day 카운트다운, 체크리스트 진행률 `0/4`~`4/4`, GenRank 주차 변동 감시, 마감 60·15분 전 브라우저 알림 예약).
2. **가족 카톡용 처방표 이미지(`.png`) 원클릭 저장 & 4단계 `.ics` 캘린더**: 외부 서버 전송 없이 브라우저에서 `1080×1350` 종이 처방표 PNG를 즉시 생성해 부모님·가족에게 사진 1장으로 보낼 수 있으며, D-7·D-3·D-1·당일 4단계 RFC 5545 UTC `Z` `.ics` 알림과 `/card` 공유 링크를 제공합니다.
3. **AI 답변 붉은펜 검수 (`#ai-redline-section`)**: 어제 물어본 AI를 누르면 유리컵 수면이 해당 AI 추천 1순위 병원 시각으로 이동하며, 마크다운 기호를 정제한 실제 응답 발췌·누락 도장·모든 데이터 행 옆 클릭 가능한 `GenRank.com` 원문 링크를 제공합니다.
4. **감각 유리컵 & 예약 병원 즉시 검색 (`#hospital-search-input`)**: 단색 미네랄 틸 유리컵 드래그/기울기/`한 모금 마셔보기 (-25mL)` 체험(물소리 기본 꺼짐, `prefers-reduced-motion` 준수)과 병원명 즉시 검색 필터를 지원합니다.
5. **장애 복원력 및 자동 검증 (`26`건 테스트)**: 분원 오매칭 차단, 오후 `13:30`·대장내시경 안전, HTTP `200`/`400`/`404`/`503`, `429`/`500`/`404`/타임아웃/빈 응답/깨진 JSON/`IncompleteRead` 장애 주입, 동시 주차 캐시 단조성, CSP 헤더, 경로별 고유 SEO·OG PNG 바이트, Python 3.10 AST 문법·시크릿 검사를 모두 통과했습니다.

## 라이선스 및 출처

- 데이터 출처: **출처: GenRank.com** (https://www.genrank.com/ko-kr/c/services-health-checkup) · MIT License.
