# 살까 말까 (Salkka-Malkka) — 결제 직전 블라인드 판독기 (GenRank.com API v2)

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**라이브 배포**: https://genrank-radar.onrender.com  
**데이터 출처**: `출처: GenRank.com` (공식 주간 라이브 API v2)

## 어떤 서비스인가요?

**《살까 말까 — 결제 직전 블라인드 판독기》**는 **오늘 밤 쇼핑몰에서 결제 버튼을 누르기 직전**, 블로그 체험단·협찬 후기에 속는 건 아닐지 망설이는 실제 소비자를 위해 만든 결제 전 의사결정 도구입니다.

단순한 순위 대시보드나 브랜드 리포트 대신, 실시간 **GenRank.com API v2** 주간 데이터를 세 가지 소비자 행동 흐름으로 엮었습니다:

1. **브랜드 이름 가림 블라인드 2지선다 대결 (`/`, `/c/{category_key}`)**: 두 실존 제품의 브랜드 이름을 가린 채 6개 AI 추천 격차와 95% Wilson 신뢰구간, 최근 11주 추천 추이, AI가 참고한 후기 출처 비중(블로그·커뮤니티 / 영상 / 쇼핑몰)만 보고 직접 고릅니다. 선택 즉시 실제 브랜드와 숨은 플랫폼 편차가 공개됩니다.
2. **예산·1일 사용 단가 1분 결제 판정 & 7일 충동구매 보류 흐름 (`/vs/{category_key}/{slug_a}/{slug_b}`, `/calendar/cooling-off.ics`)**: 실시간 GenRank 데이터에 사용자가 입력한 예상 결제 금액(원)·사용 기간(하루 사용 단가)·구매 목적(`내돈내산 가성비` / `선물용` / `오래 쓸 물건`)을 결합해 구체적 판정을 내리고, 화면에서 바로 이어서 실행할 수 있습니다:
   - 다음 주 월요일 GenRank 새 측정 주에 맞춘 **7일 보류 캘린더(`.ics`) 파일 저장**
   - 브라우저 **7일 보류함 저장** (다음 측정 주에 다시 열면 저장 당시 순위·추천률 대비 최신 변화를 자동 대조)
   - 가족·친구에게 보내는 **2지선다 투표 공유 링크** (`navigator.share` 및 클립보드 복사)
   - 네이버 쇼핑 최저가·유튜브 내돈내산 단점 후기 원클릭 교차 확인
3. **100% 서버 렌더링(SSR) 카테고리·브랜드·질문별 개별 페이지 (`/c/{key}`, `/e/{key}/{slug}`, `/q/{key}/{question_slug}`)**: 첫 HTML 안에 실시간 GenRank 데이터, 페이지별 `<title>`·`<meta name="description">`·동적 `1200×630` PNG `og:image`(`/og/card.png`)·JSON-LD·`/robots.txt`·`/sitemap.xml`·`측정 주` 표기 및 공식 `GenRank.com` 카테고리(`/ko-kr/c/...`, `/ko-kr/w/.../c/...`)·브랜드(`/ko-kr/e/...`)·질문(`/ko-kr/q/...`)·출처(`/ko-kr/sources`) 딥링크를 모두 포함합니다.

## 호출하는 GenRank.com API v2 경로

모든 API 호출은 서버 측에서 `Authorization: Bearer <GENRANK_API_KEY>` 환경변수로만 수행하며 브라우저나 저장소에 키를 노출하지 않습니다:

- `GET /api/v2/runs?language=ko&weeks=4` — 최신 완료 측정 주(`week_start`) 확인 및 **새 주 측정이 올라오면 저장된 캐시를 자동 무효화·재조회**
- `GET /api/v2/categories?language=ko&limit=200` — 실시간 한국어 쇼핑 카테고리 목록
- `GET /api/v2/categories/{key}/rankings?language=ko&limit=25` — 최신 및 전주 브랜드 순위
- `GET /api/v2/categories/{key}/matrix?language=ko&limit=20` — 6개 AI 모델별 시행·언급 횟수 기반 Wilson 95% 신뢰구간 계산
- `GET /api/v2/categories/{key}/history?language=ko&weeks=12&top=20` — 주간 복합 점수 추이 및 노이즈 플로어 대비 SNR 급등·급락 판정
- `GET /api/v2/categories/{key}/citations?language=ko&limit=25&urls=3` — 인용 도메인 비중 및 후기 채널 생태계 분류
- `GET /api/v2/categories/{key}/questions?language=ko&limit=15` — 실제 소비자가 묻는 구매 질문 목록
- `GET /api/v2/questions/{slug}/results?language=ko` — 질문별 개별 페이지(`/q/{key}/{slug}`)의 추천 브랜드 조회

## 로컬 실행 및 테스트

외부 파이썬 패키지 의존성 없이 Python 3.10+ 표준 라이브러리만으로 실행됩니다:

```bash
export GENRANK_API_KEY="발급받은_GenRank_API_v2_키"
python server.py
# 브라우저에서 http://127.0.0.1:8787 열기
```

자동화 테스트 실행(통계·블라인드 대결·`.ics` 캘린더·PNG OG·주차 변경 캐시 갱신·SSR/SEO 경로·보안 점검):

```bash
python -m unittest discover -s tests -v
```

## 출처 및 라이선스

- 데이터 출처: **출처: GenRank.com** (https://www.genrank.com)
- MIT License.
