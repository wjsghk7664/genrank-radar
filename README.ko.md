# 마지막 한 모금 (`The Last Sip`) — GenRank.com API v2 기반 AI별 건강검진 물 마감 시계

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

- **실서비스 주소**: https://genrank-radar.onrender.com
- **데이터 출처**: `출처: GenRank.com` (공식 주간 실시간 API v2)
- **검증 증빙 문서**: [모바일·데스크톱 실기 뷰포트 검수 (`docs/device.md`)](docs/device.md) · [전 라우트·SEO 정합성 리포트 (`docs/url-check.json`)](docs/url-check.json)

> **의료 안전 고지**: 예약하신 병원의 공식 안내문이 항상 최우선입니다. 복용 중인 약물은 절대로 임의로 중단하거나 변경하지 마세요.

---

## 모바일(`360×740`) · 데스크톱(`1440×900`) 실기 캡처

실제 라이브 서비스(`https://genrank-radar.onrender.com`, 전국 `16`개 지역 · 유효 AI 답변 `96`건 · 고유 병원 페이지 `192`개 · 사이트맵 `248` URL)를 헤드리스 Google Chrome으로 `320×568`~`1440×900` 전 구간 계측했습니다(가로 넘침 `0 px`, 인터랙티브 터치 타깃 `54/54` 전수 `>= 44 px`, 콘솔 오류 `0건`, 라이브 `83/83` 라우트 HTTP `200` · JSON-LD · `<title>` · `<meta description>` · 실제 OG PNG SHA-256 바이트 고유성 통과 — 상세 표는 [`docs/device.md`](docs/device.md) 및 [`docs/url-check.json`](docs/url-check.json) 참조):

| 모바일 첫 화면 (`360×740`, 라이브) | 모바일 유리컵 시뮬레이터 (`360×740`, 라이브) | 모바일 4단계 검진 패스 (`360×740`, 라이브) |
| :---: | :---: | :---: |
| ![모바일 첫 화면 360x740](docs/screenshots/mobile-360x740-home.png) | ![모바일 유리컵 360x740](docs/screenshots/mobile-360x740-glass.png) | ![모바일 4단계 패스 360x740](docs/screenshots/mobile-360x740-return-pass.png) |

| 데스크톱 야간 시계 작업 공간 (`1440×900`, 라이브) | 데스크톱 전국 16개 지역 전수 리포트 (`1440×900`, 라이브) |
| :---: | :---: |
| ![데스크톱 첫 화면 1440x900](docs/screenshots/desktop-1440x900-home.png) | ![데스크톱 전국 실측 1440x900](docs/screenshots/desktop-1440x900-nationwide.png) |

---

## 문제 발견 — GenRank.com API v2 전국 16개 지역 실시간 전수 실측

**마지막 한 모금**은 아주 구체적이고 불안한 한 순간을 위해 만들었습니다. **건강검진 전날 저녁 8시**, 검진 대상자(또는 부모님 검진을 챙기는 자녀)가 *"내일 검진인데 물은 정확히 몇 시까지 한 모금 마셔도 될까?"*라고 묻는 바로 그 순간입니다.

**GenRank.com API v2**의 **전국 16개 지역 × 6개 AI 모델(`2026-12-27` 측정 주, 유효 응답 `96건`)** 건강검진 추천 데이터(`services-health-checkup--{region}`)를 전수 수집하고, 추천된 병원의 **1차 공식 검진 유의사항 원문**(`.or.kr`, `.ac.kr`, `.healthcare`, `.org`, `.com`)과 교차 검증한 결과, 실제 준비 행동을 바꾸는 두 가지 뚜렷한 공백이 확인되었습니다.

| 실시간 실측 지표 (`2026-12-27`, 전국 `16`개 지역 · 유효 AI 답변 `96`건) | 건수 | 비율 |
|---|---:|---:|
| **구체적인 물 마감 시각**을 안내한 답변 (`water_specific`) | **`1 / 96`** | **`1.0%`** |
| **복용 약물 주의**(혈압약·당뇨약·항혈전제)를 적은 답변 | **`1 / 96`** | **`1.0%`** |
| **금식·물 기준을 전혀 적지 않은** 답변 (`none`) | **`65 / 96`** | **`67.7%`** |
| **AI 모델 1순위 간 물 마감 시각 격차** (강남 `오전 9:00` 검진, AI만 바꿨을 때) | **`4.0시간`** | `21:00` ↔ `01:00` |
| **강남 추천 검진센터 전체 물 마감 격차** (강남 `오전 9:00` 공식 확인 기관 전체) | **`5.0시간`** | `20:00` ↔ `01:00` |

- **어제 어떤 AI에게 물었는지만 달라도 오늘 밤 물 마감 시각이 4시간(전체 추천 병원 기준 5시간) 차이 납니다**: `2026-12-27` 강남 실시간 측정에서 똑같은 `오전 9:00` 검진인데도 `GPT-6 Luna`와 `Google AI Overviews` 1순위인 **서울대병원 강남센터(`당일 01:00`, 8시간 전)**, `Naver AI Briefing` 1순위인 **삼성서울병원(`전날 23:00`, `min(24:00, 검진-10h)`)**, `Claude Haiku 5.5` 1순위인 **강남세브란스(`전날 21:00`)**까지 AI 1순위 선택만으로 **4.0시간**의 물 마감 격차가 벌어집니다(`Gemini 3.5 Flash-Lite`·`Naver AI Tab`의 1순위 미등록 기관은 차순위로 대체하지 않고 원문 확인으로 정직 표기하며, 강남 추천 병원 전체 기준으로는 `KMI 20:00` ↔ `서울대 01:00` **5.0시간** 격차).
- **AI 모델별 금식·물 완전 미언급 현황 (`2026-12-27`, 16개 지역 기준)**: `GPT-6 Luna` `14/16`, `Claude Haiku 5.5` `13/16`, `Gemini 3.5 Flash-Lite` `13/16`, `Naver AI Briefing` `9/16`, `Naver AI Tab` `9/16`, `Google AI Overviews` `7/16`.
- **엄격한 의료 정직성 (`identity_verified` vs `has_numeric_cutoff`)**: 분원·지역 범위 매칭(`allowed_regions` + `exclude_keywords`)으로 타 분원 오매칭(예: 분당서울대병원 ≠ 서울대병원 강남센터)을 원천 차단합니다. 조건형 안내(예: *"취침 전까지"*, 또는 공식 오후 지침이 없는 오후 검진)나 미확인 기관은 **절대 추정 숫자를 표시하지 않고** 병원 공식 안내문 링크로 직접 연결합니다.

---

## 핵심 기능

1. **AI 모델별 유리컵 수위 비교 & 실제 응답 엑스레이 (`/` · `/r/{region}` · `/m/{model_slug}`)**: 어제 검색했던 AI(`GPT-6 Luna`, `Claude Haiku 5.5`, `Gemini 3.5 Flash-Lite`, `Google AI Overviews`, `Naver AI Briefing`, `Naver AI Tab`)를 탭하면 해당 AI의 1순위 병원 기준에 맞춰 유리컵 수위가 즉시 오르내리며, **실제 응답 엑스레이**가 누락 항목(`물 마감 시각 미명시`, `복용 약물 주의 미언급`)을 GenRank 원문 발췌와 나란히 보여 줍니다.
2. **촉각적 야간 유리컵 시계 (기울기·한 모금·드래그·선택형 물소리)**:
   - **자연 중력 수면 물리**: `18:00`~검진 시각의 단일 하단 기준 시간축 위에서 유리컵 바닥부터 수면이 차오르며, 살아 움직이는 SVG 곡면 수면(`#glass-wave-path`)과 드래그 좌표가 1:1로 일치하는 주황색 마감 경계선을 표현합니다.
   - **한 모금(`-25mL`) 체험 시뮬레이터**: `한 모금 마셔보기 (-25mL)`를 누르면 남은 물 허용량이 실제로 한 모금씩 줄어들며 잔물결과 선택형 Web Audio API 물방울 소리(기본 꺼짐)가 반응합니다.
   - **스마트폰 기울기 & 드래그 찰랑임**: 사용자가 켠 경우에만 `DeviceOrientationEvent`(모바일) 또는 가로 포인터 드래그(데스크톱)로 수면이 기울어지며, 세로 드래그·키보드 슬라이더로 `18:00`부터 검진 시각까지 탐색할 때 마감선 통과 순간 짧은 진동(`navigator.vibrate`)을 제공합니다. `prefers-reduced-motion`을 완전 준수합니다.
3. **전국 16개 지역 × 6개 AI 모델 실측 & Tufte 헤어라인 매트릭스 (`/nationwide` · `/api/nationwide` · `/m/{model_slug}` · `/q/{slug}` · `/evidence/{region}`)**: 실시간 GenRank API v2에서 16개 지역을 병렬 집계하며, 명시적으로 `status == "ok"`이고 비어 있지 않은 문자열 답변만 유효 분모에 포함해 4단계(`water_specific`, `fasting_specific`, `generic`, `none`)로 분류합니다. 모바일에서도 `<details class="mobile-excerpt">`로 판정 근거 문장을 100% 공개하고 `GenRank.com` 원문과 직결합니다.
4. **D-7 → D-3 → D-1 → D-Day 4단계 재방문 검진 패스 & 일괄 `.ics` (`/calendar/last-sip.ics?stages=1` · `/card`)**: 검진 일주일 전부터 당일 새벽까지 다시 열어 볼 이유를 제공합니다 — **D-7** 항혈전제 주치의 확인, **D-3** 대장내시경 저잔사 식이 전환, **D-1** 마지막 물 마감 카운트다운, **D-Day** 혈압약·당뇨약 경계 점검 — 저장 시점의 GenRank 측정 주 변동 감시(`savedWeekStart`), 예약별 로컬 체크리스트, RFC 5545 UTC `Z` `<=75` 옥텟 UTF-8 `.ics` 캘린더, 그리고 `noindex` / `private, no-store` 부모님 공유 카드(만료된 병원은 타 병원으로 대체하지 않고 `404` 반환)를 제공합니다.
5. **장애 격리·보안·완전한 SEO 구조**: 단조 증가 주차 감지 캐시, 스키마 검증 후 캐시 교체, 원자적 임시 파일 저장, 엄격한 CSP 헤더, 명시적 상태 배너 및 정직한 HTTP 상태 코드(`200`, `400`, `404`, `503`), 그리고 활성 색인 라우트 전수의 `<title>`, `<meta name="description">`, canonical, JSON-LD, 실제 `/og/glass.png` PNG 바이트 고유성을 자동 검증했습니다([`docs/url-check.json`](docs/url-check.json)).

---

## 라우트 및 API 구성

| 경로 | 역할 | SEO / 캐시 정책 |
|---|---|---|
| `/` | 야간 유리컵 시계, AI 모델별 수위 비교, 엑스레이, 전국 요약, 4단계 패스 | 색인 허용 SSR · 고유 OG PNG · JSON-LD `WebApplication` |
| `/nationwide` | 전국 16개 지역 × 6개 AI 모델 누락 스코어보드 및 지역별 검증표 | 색인 허용 SSR · 고유 OG PNG · JSON-LD `Dataset` |
| `/m/{model_slug}` | 개별 AI 모델의 전국 지역별 건강검진 준비 안내 실측 기록 | 색인 허용 SSR · 고유 OG PNG · JSON-LD `WebPage` |
| `/r/{region_slug}` | 전국 16개 지역별 건강검진 물 마감 시계 및 병원 격차 비교 | 색인 허용 SSR · 고유 OG PNG · JSON-LD `WebApplication` |
| `/e/{region_slug}/{center_slug}` | 개별 병원 공식 물 마감 시각, 1차 출처 원문, 약물 안전 안내 | 색인 허용 SSR · 고유 OG PNG · 없는 슬러그는 `404` |
| `/q/services-health-checkup--{region}` | 지역 질문별 AI 답변 판정 원장 (`GenRank.com` 직결) | 색인 허용 SSR · 고유 OG PNG · JSON-LD `Dataset` |
| `/evidence/{region_slug}` | 집계 기준, 제외 사유, JSON 원문, 1차 병원 출처 목록 | 색인 허용 SSR · 재현 가능한 검증 원장 |
| `/calendar/last-sip.ics` | RFC 5545 UTC `Z` 캘린더 (`?stages=1` 시 D-7·D-3 단계 알림 포함) | `private, no-store` · 없는 병원은 `404` |
| `/card` | 링크로 부모님·가족에게 전달하는 개인 시간표 공유 카드 | `noindex, nofollow` · `private, no-store` · 만료 시 `404` |
| `/api/nationwide` · `/api/evidence/{region}` · `/api/health` | 머신 리더블 JSON 실측 피드 및 헬스체크 | 서버 측 GenRank API v2 연동 (키 노출 0건) |
| `/sitemap.xml` · `/robots.txt` · `/og/glass.png` | 지역·모델·질문·근거·병원 동적 사이트맵 및 PNG OG 렌더러 | 실시간 `week_start` 기반 `lastmod` 반영 |

---

## 사용 중인 GenRank.com API v2 엔드포인트

모든 외부 API 호출은 서버 측에서만 `Authorization: Bearer <GENRANK_API_KEY>`로 실행하며 브라우저나 소스 코드에 키를 노출하지 않습니다.

- `GET /api/v2/runs?language=ko&weeks=4` — 새 주간 측정(`week_start`)을 단조 증가 방식으로 감지하고, 응답 스키마를 검증한 뒤에만 캐시를 교체하며 장애 시 이전 유효 데이터를 유지합니다.
- `GET /api/v2/questions/services-health-checkup--{region}/results?language=ko` — 전국 16개 지역의 실시간 AI 답변(`response_text`, `status`)과 추천 검진센터 목록을 조회합니다.

---

## 로컬 실행 및 자동 검증 테스트

외부 Python 패키지 의존성 0개(**Python 3.10+** 표준 라이브러리만 사용):

```bash
export GENRANK_API_KEY="your_genrank_api_v2_key"
python server.py
# http://127.0.0.1:8787 접속
```

자동 회귀 테스트 실행(총 `25`개 테스트 — 분원 오매칭 차단, `13:30` 오후 검진·대장내시경 안전성, 만료 센터 무대체 `404`, KST 자정·연도 경계, 정직한 분모·언급수 무조작, `429`/`500`/`404`/타임아웃/빈 응답/손상 JSON/`IncompleteRead` 장애 주입, 동시성 단조 주차 캐시, AI 모델 1순위 보존 5시간 격차, 동일 주차 전국 집계, 다단계 RFC 5545 안정 UID UTF-8 ICS 폴딩, 활성 라우트 고유 SEO·OG PNG 바이트, CSP, Python 3.10 AST 문법·비밀값 스캔):

```bash
python -m unittest discover -s tests -v
```

## 라이선스 및 출처

- 데이터 출처: **출처: GenRank.com** (https://www.genrank.com/ko-kr/c/services-health-checkup)
- MIT License.
