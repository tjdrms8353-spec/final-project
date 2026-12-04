# dayribbon 개발 진행 기록

> `docs/DEVELOPMENT_PLAN.md`의 20단계 계획을 추적합니다.
> 작업자는 매 단계 종료 시 이 문서를 즉시 갱신합니다.

## 전체 진행률

- 완료: 20 / 20단계 — 이후 Phase A~E(정식 전환)는 `DEVELOPMENT_PLAN.md` 참조

## 완료된 단계 (1~15)

| 단계 | 내용 | 검증 |
|---|---|---|
| 1 | 데모 프로젝트 구조·독립 환경 | 폴더/스크립트/문서 생성 완료 |
| 2 | DB 스키마·모델 | 18 테이블, startup create_all |
| 3 | 데모 데이터 시드 | 24개월 재무/시계열/뉴스/분석/보고서/결정·조치 |
| 4 | 인증·권한 | 로그인 토큰, 4역할, 쓰기 API 403 확인 |
| 5 | 조회 API | 대시보드·뉴스·금융·기업·사용자 정상 |
| 6 | 업로드 | CSV/Excel 검증·upsert·자동분석 트리거 |
| 7 | 규칙 분석 엔진 | 3영역 결과 생성·검토 상태·면책 명시 |
| 8 | 시뮬레이션 | 변수→영향·등급·가정 명시 실측 |
| 9 | 자동 분석·알림 | 업로드/이벤트/스케줄 트리거, 중복 알림 차단 |
| 10 | 의사결정·후속조치 | 생성/변경/이력/분석 상태 연동 |
| 11 | 보고서·PDF | 한글 PDF 생성·다운로드 실측 |
| 12 | 감사 로그 | 자동 기록·읽기 전용·필터 |
| 13 | 프론트엔드 | 13 라우트 전체 실데이터 렌더링 확인 |
| 14 | 스크립트·README | setup/start/stop ps1·sh, README |
| 15 | 통합 검증 | `fmtDate` 누락·`Card` props·`get_current_user` 누락 수정 |

## 진행 중 — 이번 세션 작업 범위 (16~19)

| 단계 | 항목 | 진행 |
|---|---|---|
| 16 | AGENTS.md, DEVELOPMENT_PLAN.md, 본 문서 | ✅ 완료 |
| 17 | pytest API 테스트 코드 22건 (전체 통과) | ✅ 완료 |
| 18 | 토큰 해시 저장, 로그인 실패 잠금, 업로드 용량 제한 | ✅ 완료 |
| 19 | "분석 완료"·주간 요약 알림 발행, 제품/거래처/원자재 CRUD | ✅ 완료 (업로드 미리보기 2단계는 단계 20으로 이월) |

## 미완료·알려진 한계 (정식 전환 대상)

- 실제 뉴스·금융 데이터 수집(외부 API) — 시드 데이터 사용 중
- LLM 기반 분석 — 규칙 기반 엔진으로 동작 중(화면에 명시)
- 실제 이메일/카카오 발송 — 발송 대기 큐만
- TiDB 전환 — SQLite 사용 중(ORM 분리로 대비)
- 온보딩(회원가입·기업생성·초대)
- ERP 연동 — 별도 프로젝트, 계약만 정의 예정
- PDF/OCR 업로드 — 미구현 명시
- 업로드 미리보기 2단계 플로우 — 단계 20으로 이월
- 멀티 워커 스케줄러 안전성(APScheduler/잡스토어)
- 배포 구성(Dockerfile/CI) — 없음

## 작업 이력

- 2026-11-25 (1차): 단계 1~15 완료 — 데모 전체 구현·검증·커밋
- 2026-11-25 (2차): 대시보드 `fmtDate` 누락·`Card` props·`demo_events` import 누락 수정 + `ErrorBoundary` 추가 + 전환 분석 보고서 작성
- 2026-11-25 (3차): 단계 16~19 진행 — 개발 문서 체계·테스트·보안·기능 보완

---

## 2026-11-25 (3차) 작업 상세 — 단계 16~19

### 완료 사항
- **문서 체계(16)**: `AGENTS.md`, `docs/DEVELOPMENT_PLAN.md`(20단계), `DEVELOPMENT_PROGRESS.md` 신설
- **테스트(17)**: `backend/tests/` pytest 22건 구축 — 인증/권한/재무CRUD/제품·거래처·원자재CRUD/업로드(검증·용량제한)/대시보드/알림설정/주간요약/감사로그/시뮬레이션. **전체 통과(22/22)**
- **보안(18)**:
  - 토큰 해시 저장(`hash_token` — DB 유출 시 원문 복원 불가), 로그인·me·logout 모두 해시 조회로 전환
  - 로그인 실패 5회 → 15분 잠금(429, 인메모리)
  - 업로드 20MB 용량 제한(413)
- **기능(19)**:
  - 알림 설정 게이팅 실제 적용: `risk_alert`/`important_news`/`kpi_change`/`analysis_done` 플래그가 알림 발행을 제어
  - "분석 완료" 알림 발행(`run_pipeline`), "주간 요약" 알림(`weekly_summary` + 스케줄러 연동, 7일 중복 차단)
  - 제품/거래처/원자재 CRUD API(`/api/financial/records/{kind}` 목록·upsert·삭제)
  - 프론트엔드 `InternalData` 페이지에 "제품·거래처·원자재" 탭 신설(직접 입력·목록·삭제)
- 프론트엔드 빌드 검증 통과(646 모듈, dist-verify 출력)

### 주의/미해결
- `frontend/dist` 폴더에 ACL 손상(삭제 불가) — 빌드 산출물이라 동작 무관, `--outDir`로 우회 검증. 환경 문제로 추후 OS 재부팅/관리자 권한 필요 가능성 있음
- `requirements.txt`에 pytest·httpx 추가됨 (테스트 의존성)
- 기존 세션 토큰은 해시 적용으로 무효화 — 재로그인 필요
- 업로드 "미리보기 2단계" 플로우는 다음 단계(20)로 이월

---

## 2026-11-25 (4차) 작업 상세 — 단계 20 (정식 전환 준비)

### 완료 사항
- **환경변수화**: `VITE_API_BASE`로 API 베이스 주소 분리(빌드 후 직접 호출 지원), `TOKEN_TTL_HOURS`·`DEMO_EVENTS_ENABLED` env화
- **보안 정리**: 미사용 하드코딩 `SECRET_KEY` 제거(코드에서 실제 미사용 확인 후 삭제)
- **데모 라우터 격리**: `demo_events` 라우터를 `DEMO_EVENTS_ENABLED` 플래그로 게이트 — 실서비스에서 0 설정 시 노출 차단
- **LLM 인터페이스**: `services/llm_provider.py` — `run_analysis()` 진입점(LLM 우선·실패 시 규칙 엔진 폴백), 파이프라인·스케줄러 모두 이 경로로 통일. env: `LLM_API_KEY`/`LLM_BASE_URL`/`LLM_MODEL`
- **수집 어댑터 골격**: `services/collectors/` — `Collector`/`CollectorResult` 공통 인터페이스 + EXIM 환율·ECOS 금리·뉴스 스텁(API 키 미설정 시 `enabled=False`, Phase B에서 실구현)
- **업로드 미리보기 2단계**: `POST /api/financial/upload/preview`(검증만, 저장 없음) + `_prepare_df`로 검증 로직 공유 + 프론트 "1.미리보기 → 2.업로드 확정" 플로우(상위 10행·경고 표시)
- **배포 구성**: `backend/Dockerfile`, `frontend/Dockerfile`(nginx + `/api` 프록시), `nginx.conf`, `docker-compose.yml`, `.dockerignore`
- **TiDB 대비**: `.env.example`에 `mysql+pymysql://` 예시·수집/LLM 키 문서화, requirements에 pymysql·alembic 주석 추가

### 검증
- pytest **23/23 통과** (미리보기 비저장 검증 테스트 추가)
- 프론트엔드 빌드 통과 (dist-verify 출력 후 삭제)

### 20단계 계획 전체 완료
- 1~15 데모 구현, 16 문서 체계, 17 테스트, 18 보안, 19 기능 보완, 20 전환 준비
- 이후 작업은 `DEVELOPMENT_PLAN.md`의 Phase A~E(정식 전환)로 진행

---

# 정식 전환 작업 기록 (dayribbon 정식 프로젝트)

> 원본 데모 `dayribbon-bi-demo` 보존, 정식 프로젝트 `dayribbon`에서 진행.
> 20단계 데모 계획과 별개 번호: 전환 단계 A~E (`PRODUCTION_PLAN_A.md`)

## 2026-11-25 — 전환 단계 A: 기반 시스템 구축 [완료]

### 환경 분리
- 정식 프로젝트: `E:\송성근(심화)\dayribbon\dayribbon` (독립 git, main 브랜치)
- 원본 데모 `dayribbon-bi-demo` 미수정 보존, ERP 프로젝트 무수정
- E: 드라이브 여유공간 0으로 백엔드 venv는 `C:\venvs\dayribbon`에 설치
  (테스트 명령: `C:/venvs/dayribbon/Scripts/python.exe -m pytest tests`)
- 프론트 빌드 검증은 `C:\dayribbon-build` 작업공간(node_modules junction)에서 수행

### DB (TiDB 준비)
- `pymysql`·`alembic` 의존성 실제 추가(requirements.txt)
- `database.py`: 비-sqlite 시 pool_size/pool_recycle/pool_pre_ping, `DB_SSL_CA` TLS
- `GET /api/health/db` — SELECT 1 기반 연결 상태 API
- `APP_ENV=production` 시 DATABASE_URL 미설정·sqlite 지정이면 RuntimeError로 시작 거부
- production 기본값: SEED_DEMO·DEMO_EVENTS_ENABLED 자동 비활성
- Alembic 초기화 + 최초 마이그레이션 `033a6f74f669 initial schema` (22테이블)
  — upgrade→downgrade→upgrade SQLite 검증 통과. TiDB 실접속은 접속 정보 대기(외부 설정)
- 금액 컬럼 Float 유지 결정: float64 유효자릿수(~15자리)가 현재 규모(조 단위 원화)에 충분.
  Decimal(Numeric(20,2)) 전환은 데이터 규모 확대 시 별도 마이그레이션으로 검토

### 인증
- POST /api/auth/register (이메일 중복 409, 비밀번호 min 8, 기업 미소속 생성)
- POST /api/auth/change-password (현재 비밀번호 검증, 기존 세션 전체 무효화)
- POST /api/auth/password-reset/request + /confirm (해시 토큰·1회용·1시간 만료,
  이메일 미연동으로 데모 토큰 응답 포함 — 발송 연동 시 제거)
- 기존 유지: 토큰 해시 저장·만료·로그아웃 무효화·로그인 5회 잠금

### 워크스페이스·권한
- memberships 테이블 (user↔company M:N, 유니크 제약)
- users.company_id → 활성 기업 포인터(nullable, 회원가입 직후 NULL)
- Company 모델 데모 기본값 제거 — 신규 기업 빈 상태 시작
- POST /api/companies (기업 등록 → OWNER 소속·알림설정 생성, 데모 데이터 미생성)
- GET /api/companies/mine, POST /api/companies/select (소속 검증 필수)
- company_invites: 생성(ADMIN+, OWNER 초대 불가)·목록·취소·수락(이메일 일치 검증)·만료
- PUT /api/users/{id} OWNER 보호(OWNER 변경·부여는 OWNER만), DELETE 접근 해제
- require_write에 소속 기업 필수 가드, 감사로그 company_id NULL 안전 처리

### 프론트엔드
- Signup.jsx, Onboarding.jsx (기업 등록·초대 수락·소속 기업 선택)
- RequireAuth: company_id 없으면 /onboarding 리다이렉트
- Login: /api/health mode 기반 데모 계정 표시(운영에서 미노출), 회원가입 링크
- Settings 사용자 탭: 워크스페이스 전환·초대 생성/목록/취소·권한 변경·접근 해제

### 테스트·검증
- pytest 39/39 통과 (회귀 23 + 신규 16: 가입·중복·기업등록·OWNER·초대수락/만료/취소/
  이메일 불일치·ADMIN 상승 차단·교차기업 격리·접근해제·미소속 쓰기 차단·
  비밀번호 변경/재설정·health/db·소속검증)
- 프론트엔드 vite build 통과 (C: 작업공간에서 검증)
- 운영 안전장치 검증: prod+mysql → 데모 차단 / prod+URL 없음 → 시작 거부

### 미완료·외부 설정 대기
- TiDB 실제 접속 검증 — 접속 정보 필요 (DATABASE_URL, DB_SSL_CA)
- 이메일 발송 모듈 — 초대/재설정 토큰 현재 응답 반환 방식
- TiDB 타겟 마이그레이션 실환경 적용
- 프론트엔드 로컬 실행 — E: 드라이브 공간 확보 후 node_modules 설치 필요

---

## 복구·다중 PC 환경 구축 (전환 A 이후 점검 작업)

- E: 드라이브 용량 부족(0바이트)으로 C:에서 수행했던 작업물과 USB 원본을 전수 비교
- `diff -r` 결과 C:\dayribbon-build 소스 = USB 소스 완전 동일 → 누락 소스 없음
- git 이력 2커밋(bfa3b78, 7c77401) 및 전환 A 산출물 전체 USB 보존 확인
- C:에만 있던 인증 정보·중요 파일 없음 확인
- `.gitignore`에 `.env`·`*.pem`·`*.key`·`secrets/` 추가 (인증 정보는 USB 보관·Git 미포함)
- 개발용 `.env`를 프로젝트 루트에 생성 — 실제 키 확보 시 여기에만 기록
- 다중 PC 규칙 확정: USB=소스·git·문서·인증파일, 각 PC=venv·node_modules·빌드 산출물
- 재검증: pytest 39/39 통과, vite build 통과, uvicorn 실기동 + 회원가입/로그인/health-db 실API 확인, vite dev 서빙 + /api 프록시 확인
- 주의: 이 PC의 venv는 `C:\venvs\dayribbon`, 프론트 빌드 작업공간은 `C:\dayribbon-build` (node_modules junction). 다른 PC에서는 각자 `python -m venv` + `npm install` 수행

---

## 정식 전환 단계 B — 실제 데이터 수집 (완료)

### 환경 보완 (전환 B 사전 작업)
- `scripts/sync-local.ps1`/`sync-local.sh`: USB→PC 로컬 작업공간 미러링 (robocopy/rsync).
  .env·*.pem·*.key·secrets/·.git·node_modules·venv·dist·runtime·data 제외 — 민감정보 로컬 복제 차단
- `scripts/check-secrets.ps1`/`.sh`: 민감정보 Git 추적 검사 (git ls-files 스캔)
- `setup.ps1`/`setup.sh`: 동기화→로컬 venv 생성→pip install→npm install 자동화
- `start.ps1`/`stop.ps1`/`start.sh`/`stop.sh`: 로컬 작업공간(`DAYRIBBON_LOCAL`, 기본 C:\dayribbon-build / ~/dayribbon-local)에서 실행하도록 갱신 — 드라이브 문자 무의존(스크립트 위치 기준)
- `.env` USB 보관·Git 미추적·동기화 제외 확인

### 수집기 실구현 (services/collectors/)
- `base.py`: `get_json`/`get_text` HTTP 헬퍼(httpx, 타임아웃·에러 래핑) + Collector 프로토콜
- `EximFxCollector`: 수출입은행 환율 API 실호출 — USD/JPY(100)/EUR/CNH → USD_KRW 등 시계열. EXIM_API_KEY 필요
- `EcosRateCollector`: 한국은행 ECOS StatisticSearch — 기준금리(722Y001/010100000) 월 시계열. ECOS_API_KEY 필요
- `NewsCollector`(news_stub.py): RSS 피드 수집 — API 키 불필요, NEWS_RSS_URLS 다중 피드, xml.etree 파싱, 제목·요약·링크만 저장(원문 전재 없음)

### 수집 서비스 (services/collection_service.py)
- 기업별 저장: 수집 1회 → 모든 기업에 복제 저장(기존 company_id 조회 모델 유지)
- 중복 차단: MarketSeries (company_id, series_key, month) 유니크 upsert, NewsItem link/제목 dedup
- 뉴스 분류: 키워드 기반 카테고리(환율/금리/공급망/원자재/수출입)·감성·기업 프로필 관련도 점수
- 출처 표기: source 필드 + link, 실수집은 is_demo=False — 감사로그 collection.run 기록

### 연동
- `GET /api/collection/status`, `POST /api/collection/run` (ADMIN+) — routers/collection.py
- 스케줄러: COLLECT_INTERVAL_SEC(기본 6h)마다 활성 수집기 전 기업 수집
- 프론트: Settings "데이터 수집" 탭(수집기 상태·수집 현황·수동 실행), 뉴스 상세에 실수집 배지+원문 링크
- 모델: NewsItem.link 추가, MarketSeries 유니크 제약 — 마이그레이션 9a0e03dfc4e4 (upgrade/downgrade 검증)

### 검증
- pytest 52/52 통과 (신규 13: EXIM/ECOS/RSS 파싱·비활성·upsert·dedup·격리·API 권한)
- 실기동 검증: RSS 뉴스 30건 실수집(is_demo=False, 실제 언론사 출처), 재실행 중복 0건

### 외부 설정 대기
- EXIM_API_KEY — 환율 실수집 (구현 완료·키 대기)
- ECOS_API_KEY — 기준금리 실수집 (구현 완료·키 대기)
- NEWS_API_KEY — 검색 API 뉴스 보강 (RSS로 기본 동작 중)

---

## 정식 전환 단계 B 보완 — 공통 데이터·공급처·스케줄 (완료)

### 공통 외부 데이터 저장 구조 (§2)
- `market_series`·`news_items` 공통 데이터를 `company_id=NULL`로 1회 저장 — 기업 수만큼 복제 금지
- `company_news_scores` 테이블 신설: 기업별 뉴스 관련도·중요도·영향 점수 분리 저장
- `utils.company_or_common()` 헬퍼로 기업+공통 범위 쿼리 통일, 소비자(뉴스/대시보드/금융/분석/보고서) 전부 갱신
- 뉴스 API는 공통 뉴스 + 기업 점수를 outerjoin/coalesce로 병합 — 중요도 점수 테이블에서 조회
- 수집 후 생성된 기업도 기존 공통 뉴스 점수가 채워지도록 `run_collector` 보완

### 수집기별 스케줄·이력 (§5)
- `collector_states`: 수집기별 주기(`interval_sec`)·활성화·`last_run_at`/`last_success_at`/`next_run_at`/`cursor`·`last_error`
- `collection_runs`: 수집 이력 (시작/종료·처리·신규·오류·상태)
- `due_collectors()`/`run_due_collectors()` — 스케줄러가 60초마다 기한 도래 수집기만 실행
- 기업 관리자 수동 실행 제한: 기업당 1시간 1회 (`manual_run_allowed`/`mark_manual_run`, 초과 시 429)
- 운영 게이팅: `IS_PROD` + `ALLOW_UNVERIFIED_SOURCES`로 미검증 공급처(RSS) 운영 기본 비활성
- 실패 시 마지막 정상 데이터 유지 + `stale` 최신성 표시

### 신규 데이터 공급처 (§3) — `services/collectors/global_sources.py`
- `GdeltCollector`: 키 불필요 실구현 (DOC 2.0 artlist, 한국어 경제 뉴스 → 공통 뉴스)
- `FredCollector`: `FRED_API_KEY` — 원/달러·미 금리·WTI → 시계열
- `EiaCollector`: `EIA_API_KEY` — WTI 월 시계열
- `DartCollector`: `DART_API_KEY`+`DART_CORP_CODES` — 공시 → 뉴스 매핑
- 공식 문서 기반 어댑터 + Mock 테스트 검증. 키 없으면 `enabled=False` — 스텁이 아닌 실구현

### 이용 조건 문서화 (§4) — `docs/DATA_LICENSES.md`
- 공급처별 상업적 이용·저장·가공·AI 분석·재배포·출처 표시·호출 제한·공식 URL·검토일 기록
- Google 뉴스 RSS: 조건 미확정 → 운영 기본 비활성 + 명시적 플래그로만 활성화

---

## 정식 전환 단계 C — BI·AI 경영 분석 (완료)

### 기업 내부 데이터 확장 (§8)
- `FinancialMonthly`에 `net_income`·`assets`·`liabilities`·`inventory`·`borrowings`·`current_assets`·`current_liabilities` 추가 — nullable로 "미입력"과 "0" 구분
- 재무 입력 API·스키마·CSV 템플릿·한글 컬럼 별칭 확장, 업로드 미리보기/검증 재사용
- 기업 내부 데이터를 가상 값으로 자동 보완하지 않음 (미입력은 NULL 유지)

### KPI 계산 (§9) — `services/kpi_service.py` + `GET /api/kpi`
- 16개 지표 (매출/영업이익/순이익/이익률/성장률/비용증가율/부채비율/유동비율/제조원가/원자재비/재고회전율/제품수익성/거래처의존도/수출입비중/외화결제비중)
- Decimal 기반, 각 지표 `ok`/`insufficient_data`/`not_computable` 상태 + 계산식·기준일·단위 메타
- 데이터 없으면 0 대체 금지, 분모 0은 not_computable

### 기업 맞춤 위험 평가 (§10·§15) — `services/risk_service.py`
- 8개 위험 카테고리, 수출입 구조(수출 중심/수입 중심)에 따라 환율 변동 해석이 상반되게 적용
- 등급: 정상/관심/주의/위험/심각 + `판단 보류`(데이터 부족) — 산정 기준 `ANALYSIS_MODEL.md` 문서화
- 위험 근거·확인 가능 수치를 결과에 포함

### 실제 LLM 모듈 (§11·§12·§21·§22) — `services/llm_provider.py`
- OpenAI 호환 `chat/completions` 실호출 — 공급처 교체 가능 어댑터
- Pydantic `LlmAnalysisResponse`로 구조화 JSON 검증, 타임아웃·429/5xx 지수 백오프 재시도
- `llm_calls` 기록: 토큰·지연·상태. `LLM_MONTHLY_TOKEN_BUDGET` 초과 시 자동 폴백
- 기업 옵트인(`allow_external_ai`) 없으면 호출 차단 — 미승인 기업 데이터 외부 전송 없음
- 인젝션 가드: 외부 데이터 `untrusted_data` 격리 + 지시형 패턴 제거, 최소 데이터만 전송
- LLM 실패/미설정 시 규칙 기반 폴백 — `engine` 필드로 LLM/규칙 엔진 구분 표시

### 자동 분석 (§18) — `analysis_jobs`
- 트리거: 내부 데이터 업로드·프로필 변경·중요 수집 데이터(신규 시계열/고관련 뉴스)·24h 스케줄
- 데이터 내용 해시 서명 `dedup_key`로 중복 분석 방지 (건수만 비교해 값 변경을 놓치던 문제 수정)
- 작업 상태·실패 이력 저장, 결과는 기존 알림 센터 연동

### 프론트엔드 (§20)
- `pages/Kpi.jsx` 신설: KPI 값 + `insufficient_data` 배지, `/app/kpi` 라우트·네비 추가
- Settings: `allow_external_ai` 옵트인 토글, 신규 수집기 상태 표시
- InternalData: 신규 7개 재무 필드 입력 폼·테이블
- 분석 결과의 LLM/규칙 엔진 구분 표시 유지

### 검증
- pytest **94/94 통과** (USB 소스에서 직접 실행 — `docs/TEST_REPORT.md`)
- 마이그레이션 `8d32133b9658`(공통 데이터·수집 작업)·`e6b6ad5682bd`(재무 확장) upgrade/downgrade/upgrade 검증
- 실기동 확인: `/api/kpi` 16개 지표(미입력은 insufficient_data), 위험 API 관심 27.1(수출 기업), 수집 상태 7개 수집기
- 프론트엔드 vite build 통과

### 발생한 오류·해결 (§31)
- 로컬 dev DB가 create_all 생성으로 alembic 버전 없음 → `alembic stamp 8d32133b9658` 후 `upgrade head` 적용
- `run_collection`이 수집기 상태 행을 생성하지 않아 수동 실행이 차단됨 → `ensure_collector_states` 호출 추가
- 분석 중복 서명이 건수만 비교해 값 변경을 놓침 → 데이터 내용 해시로 서명 변경
- `_data_signature`가 `scalar()`로 리스트를 받아 오류 → `first()` 사용으로 수정
- GDELT 실호출: 200 응답·기사 수신 확인했으나 이후 공급처 레이트리밋(429·타임아웃) — 오류 경로 정상 기록 확인, 저장 경로 재검증 대기

### 외부 설정 대기
- LLM Render 환경변수 등록 — Gemini 연동 로컬 실검증 완료(2026-11-30, 아래 섹션), Render 미적용
- EXIM_API_KEY·ECOS_API_KEY·FRED_API_KEY·EIA_API_KEY·DART_API_KEY+DART_CORP_CODES — 실수집
- KAKAO_API_URL/API_KEY/SENDER_KEY — 카카오 알림톡 실발송 (사업자등록·건당 과금 필요 — 후속 개발 대상)
- Resend 도메인 인증 — 임의 수신자 발송용 (`RESEND_FROM`, `docs/API_SETUP_GUIDE.md` §D)
- 관세청·KOSIS — 수집기 미구현 (키 발급 후 구현 예정 — `API_SETUP_GUIDE.md` §B·C)
- GDELT 저장 경로 — ✅ 2026-11-30 실검증 완료: `news_items` 실수집 11,245건(공통)·실제 외부 링크·`company_news_scores` 22,490건 기업별 관련성 저장 확인. 금일 실행은 공급처 응답 공란(기사 없음) — 저장 경로 문제 아님

### 다음 단계
- 단계 E(UI/UX 고도화) — 디자인 토큰 기반 화면 전면 개편 (기능 완료 후 별도 지시로 시작)

---

## 정식 전환 단계 D 마무리 (2026-11-30 완료)

### 이메일 실발송 (Resend)
- Render 무료 플랜의 아웃바운드 SMTP 포트 차단(`Network is unreachable`) 확인 → SMTP 대신 HTTPS API 방식의 **Resend 어댑터** 도입 (`_send_email_resend`, `send_email`이 Resend 우선)
- html+text 본문 전송, base64 첨부, 수신자 폴백(`email_address` 미설정 시 OWNER/ADMIN 계정 메일)
- 운영 실발송 검증: 테스트 발송 `sent` + 실제 메일 수신 확인. 테스트 발신자 `onboarding@resend.dev`는 가입 이메일로만 발송 가능 — 임의 수신자는 도메인 인증 필요 (`API_SETUP_GUIDE.md` §D)
- 알림 연동: 위험 알림·주간 요약→이메일 큐, `dispatch_monthly_reports`로 월간 보고서 자동 생성 + 요약 본문 + PDF 첨부 발송, 초대·비밀번호 재설정도 큐 발송
- `NotificationDelivery.attachment_path` 컬럼 추가 (migration `d8f3a1c5e210`, TiDB 적용)
- 테스트 발송을 실제 월간 보고서 형식(요약 본문+PDF 첨부)으로 변경 — 형식 검증 가능
- SMTP_*는 폴백으로 유지 (Render 무료 플랜에서는 차단됨)

### 한글 PDF
- `backend/Dockerfile`에 `fonts-nanum` 설치 → 운영 Linux 컨테이너에서 `/usr/share/fonts/truetype/nanum/NanumGothic.ttf` 확보
- 운영 검증: 보고서 PDF 실생성·첨부 발송 확인 (`report_0_2026-11.pdf`)
- 나눔고딕 라이선스: SIL OFL 1.1 — 상업적 이용·번들·재배포 가능 (폰트 자체 단독 판매만 금지)

### 좀비 트랜잭션 근본 대응 (`main.py` 스케줄러 재구성)
- 원인: 스케줄러가 틱 전체를 하나의 미커밋 트랜잭션으로 유지 + 배포 시 구/신 컨테이너 동시 스케줄러
- 작업 단위(수집·발송·기업 분석·월간 보고서)별 개별 commit/rollback — 장시간 미커밋 트랜잭션 제거
- 단위별 예외 격리 — 한 단위 실패가 전체 틱을 중단시키지 않음
- `stop` 요청 시 현재 단위까지만 완료하고 즉시 중단 — 종료 지연 없음
- `GET_LOCK`(MySQL advisory lock)으로 인스턴스 중복 스케줄러 차단 — 컨테이너 사망 시 자동 해제
- `database.py`는 이미 `pool_pre_ping`·`pool_recycle(300)`·`get_db` finally-close 적용됨

### 안정성 테스트 (tests/test_stability.py — 11건)
- 세션: `get_db` 종료 시 close 호출, SQL 오류 후 rollback 복구, FK 위반 rollback
- 중복 방지: sent 발송 재처리 안 함, Resend 첨부 base64 페이로드, 스케줄러 락 로컬 모드
- 기업 격리: 타 기업 보고서 조회·PDF 다운로드 404, 발송 이력 스코핑
- PDF: 한글 폰트 존재 시 생성·다운로드 `%PDF` 검증 (폰트 없는 환경은 skip)
- 운영 보안: `APP_ENV=production` 시 SEED_DEMO·DEMO_EVENTS_ENABLED 강제 OFF (서브프로세스 검증)

### 기업 격리 검증 완료
- 보고서 조회·PDF·발송 이력 모두 `company_id` 스코핑 — 404 처리로 존재 여부도 미노출
- demo_events 라우터는 `DEMO_EVENTS_ENABLED` + 비운영 환경에서만 등록

### 외부 연동 실상태 (운영 `/api/ops/status` 실검증)
- ✅ 실연동: TiDB, GDELT(실행 확인), Resend 이메일, 월간 보고서 자동 발행, 운영 화면, CI
- ⏳ 키 대기: EXIM/ECOS/FRED/EIA/DART (코드 완성, 키 등록 시 자동 수집), LLM(규칙 기반 폴백 중)
- ⛔ 설계상 차단: news_rss(Google RSS 상업적 이용 불명확), kakao(사업자등록 필요)

테스트 **120/120 통과** · 프론트 빌드 성공

---

## Gemini LLM 실연동 (2026-12-01, 로컬 검증)

- OpenAI 호환 엔드포인트 재사용 — `LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/` 그대로 적용, 코드 구조 변경 없음
- **모델 선택 실검증**: `gemini-3.8-flash`·`gemini-3.7-flash` 503(수요 폭주), `gemini-2.5-flash`·`2.5-flash-lite` 404(신규 계정 미지원) → **`gemini-3.5-flash` 채택** (대안: 3.5-flash-lite·3.6-flash 정상)
- **실제 분석 검증**: 격리 sqlite DB + 가상 데모 기업으로 growth/direction/risk 3개 생성 — `engine=llm:gemini-3.5-flash`, 한국어, 제공된 KPI 수치만 인용(임의 수치 생성 없음), 토큰 pt 3,687/ct 989, ~30s
- **파싱 견고화** (`llm_provider._parse_response`): Gemini 실응답 3가지 형태 대응 — 최상위 배열 `[{...}]`, 텍스트 필드 배열(`suggestions:[...]`)→문자열 결합, 응답 뒤 JSON 덧붙임(연속 객체) → 첫 완결 JSON만 raw_decode 추출
- `LLM_TIMEOUT_SEC` 기본 30→90 (실측 분석 호출 30~70s)
- **보안**: `allow_external_ai` 옵트인 없는 기업은 호출 자체 차단(테스트 검증), 컨텍스트는 검증된 KPI·위험 평가·프로필 라벨뿐(자격증명 미포함), 프롬프트 인젝션 가드·토큰 예산·429 재시도·규칙 엔진 폴백 기존 유지
- 신규 테스트 3건(배열 응답·배열 필드·연속 JSON) — 테스트 **123/123 통과**, 프론트 빌드 성공
- **Render 적용 방법**: `dayribbon-api` Environment에 `LLM_API_KEY`·`LLM_BASE_URL`·`LLM_MODEL` 등록만 하면 즉시 활성화 — 별도 승인 필요(이번 작업 범위 밖)

---

## Render 배포 (2026-11-26 완료)

- **dayribbon-api** (Docker, free): https://dayribbon-api.onrender.com — `APP_ENV=production`, 헬스체크·DB 연결 실검증 (`{"ok":true,"dialect":"mysql"}`)
- **dayribbon-web** (Static): https://dayribbon-web.onrender.com — `VITE_API_BASE` 빌드 주입
- **DB**: TiDB Cloud Serverless `final-dayribbon` (TLSv1.3, `DB_SSL_REQUIRED=1` 시스템 CA) — `alembic upgrade head`로 스키마 생성, 전용 버전 테이블 `dayribbon_alembic_version`
- 레거시 news_articles 11,245건 이관 완료 (공통 뉴스, is_demo=False, dedup 0건)
- Blueprint: `render.yaml` — 정적 사이트 `plan` 필드 제거로 오류 해결
- IP 허용: TiDB 허용 목록은 현재 0.0.0.0/0 — 보안 강화 시 Render outbound 범위(74.220.48.0/24, 74.220.58.0/24)+개인 IP로 축소 가능
- 주의: 무료 플랜 슬립(첫 요청 ~50초 지연), 운영에서 데모 시드·이벤트 자동 비활성

---

## 정식 전환 단계 D (2026-11-26 진행 중) — 발송·운영

### 알림 실발송 큐
- `NotificationDelivery` 테이블 — channel(email/kakao)·status(pending/sent/failed/skipped)·attempts·last_error·sent_at. 마이그레이션 `32f91f6f7a5d` (sqlite upgrade/downgrade 검증 완료)
- `services/delivery_service.py` — SMTP 이메일 어댑터(STARTTLS/SSL 포트 분기)·카카오 알림톡 어댑터(벤더 REST API, KAKAO_API_URL 주입)·큐 워커 `process_pending_deliveries`(재시도 `DELIVERY_MAX_ATTEMPTS`회, 미설정 채널은 시도 소비 없이 pending 유지 → 설정 후 자동 발송)
- `analysis_engine`의 가짜 "[발송 대기]" 알림을 실제 큐 등록(`queue_company_notifications`)으로 교체 — NotificationSetting의 email_enabled/kakao_enabled 토글·수신 주소 반영
- `NotificationSetting.kakao_phone` 컬럼 + 설정 API·Settings.jsx에 수신 번호 입력 추가
- 스케줄러 루프에서 매 틱 발송 큐 처리 (AUTO_ANALYSIS_INTERVAL_SEC 주기)

### 운영 상태 API
- `GET /api/ops/status` (관리자 전용) — 발송 큐 상태별 집계·SMTP/카카오 설정 여부·수집기 현황·최근 수집 오류·월간 LLM 호출/토큰·분석 작업 상태
- `GET /api/deliveries` — 기업별 발송 이력 조회 (status 필터 지원)
- 알림 설정 안내 문구를 "미연결 데모"에서 실제 발송 동작 설명으로 교체

### 배포 파이프라인
- `.github/workflows/ci.yml` — develop/final-pj push 시 백엔드 pytest + 프론트 vite build 자동 실행

### 검증
- 테스트 8건 신규 (`test_delivery.py`): 큐 등록·채널 토글·주소 없음 skipped·미설정 pending·모의 SMTP 성공·재시도→failed·카카오 미설정·deliveries API·ops 권한 — **전체 102/102 통과**
- 프론트 vite build 통과

### 운영 버그 수정 (2026-11-26) — 회원가입/로그인 500
- 증상: 배포 사이트 회원가입 `Failed to fetch` — 실제로는 500(500 응답엔 CORS 헤더가 없어 브라우저에 네트워크 오류로 표시)
- 원인: `audit()`이 기업 미등록 사용자에게 `company_id=0`을 기록 → `audit_logs.company_id` FK(companies.id) 위반으로 commit 실패. TiDB는 FK를 검사하고 sqlite는 기본 미검사라 로컬·테스트에서 잡히지 않았음. `collection_service`의 공통 수집기 로그도 동일 버그(운영 스케줄러에서 동일하게 실패했을 코드)
- 수정: `AuditLog.company_id` nullable화 + `audit()`·수집기 로그가 NULL 기록, 마이그레이션 `a1c8e3f9d204` (sqlite·TiDB 모두 적용 검증)
- 재발 방지: sqlite 커넥션에 `PRAGMA foreign_keys=ON` 적용 — 테스트 DB도 FK를 검사하도록 변경, 이 조치로 `collection_service`의 동일 버그를 추가로 발견·수정
- TiDB 실검증: 기업 미등록 사용자 register+audit 커밋 성공, company_id=NULL 확인

### 추가 작업 (2026-11-26)
- 운영 데모 워크스페이스: TiDB에 `(데모) 한빛세미텍` 시드 — 체험 계정 4개(owner/admin/member/viewer@dayribbon.demo), 24개월 데이터. README에 계정 안내
- 운영 상태 화면: `Ops.jsx` — 발송 큐·스케줄러·수집기·LLM 사용량 카드 + 발송 이력 테이블. 관리자 전용 네비(OWNER/ADMIN)
- 사업자 유형 분류: `companies.business_type` (corporation|sole_proprietor) — 온보딩「새 기업 등록」폼 + 기업 설정에서 선택/수정, Literal 검증. 마이그레이션 `b7d2e5a1f903` (기존 기업 corporation 기본값)
- TiDB 좀비 트랜잭션 사건: 유휴 트랜잭션이 `audit_logs` 락을 점유해 로그인 500(락 대기 타임아웃 1205). `KILL TIDB`로 해제 + `tidb_idle_transaction_timeout=300` 전역 설정으로 재발 방지
- 초대·비밀번호 재설정 이메일 발송 큐 연동: `create_invite`/`password_reset_request`가 `enqueue_delivery` 호출 — 큐 발송으로 전환됐으나 SMTP 미설정이라 응답의 invite_token/demo_reset_token은 유지(연동 시 제거)
- `NotificationDelivery.company_id` nullable화 — 기업 미소속 사용자(비번 재설정 등)의 발송 건 지원, 마이그레이션 `c4e9a1b7f208`
- ops API 확장: `POST /api/ops/test-delivery`(관리자 테스트 발송 — 큐 적재 후 즉시 워커 처리로 결과 바로 확인), 수집기 상세 목록(`collectors` — 이름·마지막 성공/다음 실행/오류), 발송 집계를 사용자 기업 → 전사 범위로 확장
- Ops.jsx 확장: 수집기 상세 테이블 + 발송 큐 카드에 테스트 발송 폼(채널·주소 입력 → 등록/발송)
- 테스트 3건 신규(초대 큐·재설정 큐(company_id NULL)·테스트 발송) — **전체 106/106 통과**, 프론트 빌드 통과
- Render 무료 플랜 SMTP 차단 확인(아웃바운드 25/465/587, Network unreachable) → **Resend HTTPS API 어댑터 추가** — `RESEND_API_KEY` 설정 시 SMTP 우선 사용, `RESEND_FROM` 미설정 시 onboarding@resend.dev 테스트 발신자. 운영 실발송 검증 완료(테스트 메일 수신)
- Resend 페이로드에 html 본문 추가(일부 클라이언트에서 본문 미표시 대응) + 첨부파일 지원(`attachment_path` 컬럼, Resend base64/SMTP add_attachment, 파일 없으면 본문만) — 마이그레이션 `d8f3a1c5e210`
- 이메일 수신자 폴백: `email_address` 미설정 시 기업 OWNER/ADMIN 계정 메일로 발송
- 주간 요약 알림 → 이메일 큐 연동; 월간 보고서 자동 발행·발송(`dispatch_monthly_reports` — 이전 달 보고서 자동 생성 + PDF 첨부 이메일, 기업·기간별 중복 차단, email_enabled off면 생성만)
- `SCHEDULER_ENABLED=0` env 추가 — 테스트에서 스케줄러 비활성화(첫 틱이 테스트 데이터와 경쟁하던 문제 해소)
- 테스트 3건 신규(주간 요약 큐·월간 보고서·Resend 발송) — **전체 109/109 통과**
- 테스트 발송을 실제 월간 보고서 형식(요약 본문+PDF 첨부)으로 변경 — 실제 결과물 검증 가능
- Dockerfile에 fonts-nanum 설치 추가 — 운영 컨테이너에서도 한글 PDF 생성·첨부 가능(기존엔 폰트 부재로 PDF 생략됨)

## 2026-11-30 — 내부 실적 입력·업로드 검증

- 미리보기와 확정에 같은 multipart 유형을 보내며 기존 쿼리 방식도 지원한다. 월별 재무, 제품·거래처 실적, 원자재 구매마다 필수 열 안내와 데모 예시가 든 Excel 양식을 제공한다.
- 직접 입력과 .xlsx·CSV(UTF-8/CP949) 업로드에 공통 연월·필수값·금액 검증을 적용한다. 미리보기에는 원본 행 번호, 신규·갱신·변경 없음·오류 건수와 예시를 표시한다. 확정에서 재검증하며 검증에 실패하면 실적을 저장하지 않고 업로드 이력과 감사 로그를 남긴다.
- 마이그레이션 `f325b8b31f4a`는 등록 출처와 업로드 처리 건수를 추가한다. 팀 develop의 확장 재무 항목 및 미입력 값과 기존 자동 분석 흐름도 유지한다.
- 팀 develop 기준 pytest 133개, Vite 운영 빌드, SQLite에서 마이그레이션 적용·되돌리기·재적용을 확인했다.
- 월별 재무 등록·업로드 후에는 기존 분석을 실행한다. 월별 삭제와 제품·거래처 변경은 다음 대시보드 조회에 반영된다. 변경 직후 저장된 분석 결과도 갱신할지는 분석 담당자와 협의한다.

## 2026-12-01 — 팀원 작업 병합 (develop → main 로컬)

- `origin/develop`의 팀원 커밋 `b0b4d68`(내부 실적 입력·업로드 검증 개선, LSH)을 로컬 main에 병합 — 병합 커밋 `54e5f35`, 충돌 없음(`.env.example`·PROGRESS 편집 영역 비중복으로 자동 병합)
- 마이그레이션 체인 정상: 팀원 `f325b8b31f4a`의 down_revision이 `d8f3a1c5e210` — 단일 head 유지, 운영 배포 시 `alembic upgrade head`로 자동 적용
- 팀원 신규 테스트 `test_internal_data_upload.py` 13건 포함 **전체 136/136 통과**, 프론트 빌드 성공(팀원 InternalData.jsx 포함)
- AGENTS.md에 Git 협업 규칙 등록 — fetch 선행·병합·충돌 시 양쪽 보존·Force Push 금지·main 별도 승인
- 미배포 상태: 팀원 코드는 main 반영 전 — 운영 배포는 별도 승인 후 진행

## 2026-12-01 — 통합 코드 운영 배포 + Gemini 운영 실연동 검증 완료
- main 배포 커밋 `9441125` (팀원 병합 포함) — Render 자동 배포·운영 커밋 확인
- 팀원 마이그레이션 `f325b8b31f4a` TiDB 적용 검증 — 기존 데이터 보존
- 팀원 업로드 기능 운영 검증: 미리보기·확정·저장·등록 메타데이터 정상 (가상 데이터, 테스트 후 정리)
- Gemini 운영 실연동 검증 완료: `engine=llm:gemini-3.5-flash` 분석 3건 생성·한국어·KPI 수치 정확·토큰 기록
- 무료 등급 429 한도 및 규칙 기반 폴백 운영 실증 확인

## 2026-12-01 — 전 브랜치 통합 기준점 확보 (bf70d4a)
- develop·final-pj·main 모두 bf70d4a로 통일 — 팀원 병합 기준 커밋
- Render 운영 커밋 9441125 → bf70d4a 반영 진행(문서 전용, 코드 동일)

### 기능 담당 분배
- 본인: Gemini LLM 연동(운영 검증 완료), Resend 이메일 발송(실발송 완료)
- 다른 팀원: GDELT·ECOS·FRED·관세청·KOSIS 수집기, 내부 데이터 관리(업로드 2단계 검증 — 운영 반영 완료)

### 남은 작업 (본인 담당)
- Gemini 429 백오프·분석 쿨다운·백그라운드 분석 전환 검토 (각각 별도 승인 필요)
- ECOS 등 타 수집기 연동은 팀원 담당 — 중복 개발 금지

## 2026-12-02 — 기업별 분석 Context 및 데이터 출처 계약
- `company_analysis_settings` 추가: 기업별 세부 업종, 산업 템플릿, KPI 목표, 위험 기준, 데이터 사용 범위 저장.
- 공통 Context API와 INTERNAL/ERP/EXTERNAL 출처 메타데이터·계산 provenance 계약 추가. ERP는 미연결 provider로 표시하고 시연 ERP provider는 생성 데이터로 명시.
- 한빛세미텍 시연 목표는 저장 설정이 없을 때만 Context에서 시연 기본값으로 제공하며 실제 사용자 설정을 덮어쓰지 않는다. 설정 저장은 규칙 분석 파이프라인을 실행하지 않는다.
- 마이그레이션 `c82a4e1b79d0`은 새 설정 테이블만 추가하며 현재 로컬 SQLite에는 적용하지 않았다. 목표·권한·출처 단위 테스트 3건과 프런트엔드 빌드 통과.

## 2026-12-02 — 한빛세미텍 ERP 시연 원천 데이터
- `demo_data/generate_hanbit_erp_demo.py`에 고정 시드·검증 기반 명시적 생성기를 추가하고 `--write`로 `hanbit_semiconductor/v1` 패키지를 생성했다. 주문·납품·현금/채권채무·구매/재고/BOM·생산/품질·인력/설비·외화노출 등 32 데이터셋. 기존 제품/거래처/원자재 명칭을 참조하고 기존 DB 행은 쓰지 않는다.
- manifest에 기간, 필드, 단위, 관계, 원천 `ERP/demo_erp/generated_data=true`, SHA-256을 기록. 저현금 시나리오는 원천 현금흐름 이벤트에서 검증하며 KPI 결과를 하드코딩하지 않는다. 미래 건은 확정/예정/계획 상태로 명시하고 외화 계약에 환율을 만들지 않는다.
- 읽기 전용 provider/API `GET /api/erp/demo/{area_key}` 추가. 인증된 활성 기업이 데모 한빛이고 `include_erp`와 `allow_generated_data`를 저장 설정에서 모두 켠 경우에만 반환한다. 운영 비활성, 기간·페이지 제한, 파일 무결성 검사 적용. Finance API·대시보드/KPI 계산은 변경하지 않음.
- `DEMO_DATA_INVENTORY.md`, `REQUIRED_REAL_DATA.md`, `ERP_DATA_MAPPING.md`, `DATA_REPLACEMENT_GUIDE.md` 작성.
- 기존 로컬 DB에는 Alembic revision 테이블이 없어 `c82a4e1b79d0` 및 다른 migration을 적용/강제 stamp하지 않았다. 사전 SQLite 백업은 `backend/data/dayribbon_backup_20261202_pre_erp_demo.db`에 보관(ignored). DB와 백업을 읽기 전용 대조해 financial_monthly 24, product_monthly 36, customer_monthly 60, material_purchases 36행과 행 해시가 서로 일치함을 확인했다.
- 드라이런 및 생성 후 manifest 검증, 생성 데이터 provider/설정·인증 테스트 포함 핵심 pytest 6건 통과. Python compile 및 `git diff --check` 통과. 로컬 DB에는 앱을 시작하지 않았고 migration/seed도 실행하지 않았다.

## 2026-12-02 — 4-A 검증 진행 중
- 생성 JSON의 파일별 데이터셋 건수를 확인하고 현금 이벤트를 독립 합산했다. 가용 현금 32억원, 이벤트 기준 최저 -30.82억원(2027-03-01), 10억원 미달 2027-01-18, 0원 미달 2027-01-25. 외화 미환산 및 제안 투자 포함이므로 확정 전망이 아니다.
- `VersionedDemoERPProvider.fetch()`는 직접 호출 시 기업 ID만 검사하고 생성 데이터 허용 설정과 운영 환경을 검사하지 않는다. API 라우터에는 검사 조건이 있으나 provider 직접 호출 차단 요구는 미충족이다.
- 4-A의 상세 정합성 검사, 로컬 DB 스키마 대조 및 임시 DB API 검증은 미완료다. 데이터나 DB는 수정하지 않았다.

## 2026-12-02 — 4-A 잔여 검증 및 접근 정책 보완
- VersionedDemoERPProvider의 fetch/availability가 서버 DB의 활성 사용자·기업 소속·데모 기업·기업 데이터 사용 설정 및 운영 모드를 공통 검사하도록 변경했다. API는 같은 provider 검사를 사용한다. 인증·설정·직접 호출·타 기업·운영 차단 및 격리 DB API 포함 핵심 테스트 6건 통과.
- 일말 현금흐름 3가지 시나리오와 수주·재고·생산 원천 일부를 [ERP_VALIDATION_4A.md](ERP_VALIDATION_4A.md)에 기록했다. 기존 일중 중간 잔액 -30.82억원과 일말 잔액 -29.32억원 차이를 명시했다.
- 외화 채권 FX-AR-DEMO-001과 SO-FUT-03의 고객/통화 불일치, BOM 소요량 정수 절삭 및 미래 주문 확정 시점 모호성을 발견하여 원천 데이터는 수정하지 않았다. 영역 간 전체 정합성 및 로컬 서버 API 실호출은 미완료다.
- 기존 SQLite와 사전 백업의 4개 테이블 행 전체가 일치한다. 임시 복제본에서 설정 테이블만 생성하고 기존 행 보존을 확인했으나 Alembic 버전 이력 부재로 기존 DB에는 적용하지 않았다. 테스트 API는 격리 SQLite에서 호출했다.

## 2026-12-02 — 4-A BOM·외화 참조 보완
- v3 시연 패키지 생성: BOM 소수 소비량과 구매 포장 단위 구분, 미래 확정일 구분, 생산 완료 예정일, 외화 채권과 USD 주문 참조 수정. v1/v2는 보존. provider는 v3 조회.
- 원화 수주잔고 42.9398억원, 30일 납기 18.47억원 재검증. 현재고 기반 계획 시뮬레이션의 동박 최초 부족은 2026-12-28 33 kg. 예약 연결 부재와 설비 능력 부재로 실제 납기 지연 확정 불가.
- 격리 테스트 5건 통과. 실제 로컬 서버는 포트 8000 PID 12832의 명령줄을 OS 권한으로 확인할 수 없어 실행하지 않았다. 기존 SQLite 및 Finance는 변경하지 않았다. 상세와 4-A 미완료 항목은 `ERP_VALIDATION_4A.md` 참조.

## 2026-12-02 — 4-A 예약 및 HTTP 검증
- v4에서 예약을 생산 소요별로 배분하는 시연 가정과 인건비 상세 전용 표시를 추가했다. 현재고 기준과 가용재고 기준의 중복 차감 없는 계산 및 예약 합계를 확인했다.
- 8010 포트와 임시 SQLite 복제본으로 로그인, Context, 설정 저장, ERP 조회를 실제 HTTP 200으로 검증했다. 서버 종료 후 8010 LISTEN 없음. 임시 DB 파일 삭제는 Windows 파일 잠금으로 실패했다.
- 관련 핵심 pytest 6건 통과. 생산능력 부재로 정확한 지연일은 미산출이며 기존 DB migration은 보류한다. 4-B는 시작하지 않았다.

## 2026-12-02 — 4-B-1 공통 계산 진행 중
- `management_calculations.py`에 원화 현금흐름 세 시나리오와 확정 수주잔고 계산을 추가하고, v4 provider의 권한 검사 및 Context 설정을 사용하는 `GET /api/management-analysis/summary`를 추가했다. 외화 미환산 현금 전망은 partial로 표시한다.
- v4 기반 기본 전망 최저 -24.82억원과 확정 원화 수주잔고 42.9398억원을 독립 검증값과 비교했다. 해당 함수와 API·provider 테스트 4건 통과.
- 재무·제품·거래처·예약재고·생산·외화 계산 및 Finance 입력 인터페이스는 미구현이다. 기존 KPI 서비스는 최신 월을 사용해 기준일 중간 월 처리 차이가 있어 아직 재사용하지 않았다. 4-B-1은 미완료다.

## 2026-12-02 — 4-B-1-B 재무·영업 및 출처별 조회
- 공통 조회에서 활성 기업 소속을 확인하고 내부/ERP 데이터 사용 설정을 각각 적용한다. ERP 미허용·미연결 또는 조회 오류에도 내부 재무 결과를 별도 반환하며, 운영 시연 차단은 기존 provider 정책을 따른다.
- 기준일에 종료된 월만 내부 재무·제품·거래처 계산에 사용하고 현재 월 전체 입력은 별도 기간 자료로 표시한다. 기존 KPI 서비스의 Decimal 변환·나눗셈·전월/전년 증감 산식을 재사용한다. 일치하는 ERP 손익 보완이 허용된 경우에만 순이익을 보완하며 생성 출처를 전파하고 인건비를 중복 합산하지 않는다.
- 확정 월별 수주, 계획 주문, 30일 납기, 고객별 월간 변화, 실제 납품 납기 준수율을 통화별로 제공한다. ERP 수주잔량과 현금은 원천 스냅샷 기준일에만 계산한다.
- 격리 pytest 8건 통과: ERP 비허용·오류에도 내부 분석, 타 기업 분리, 0/결측 구분, 월 중간 기준일, 산식, 확정·계획 분리, 기존 현금·수주 기대값 및 출처 확인. 재고·생산·외화 공통 계산은 후속 작업이다.

## 2026-12-03 — 4-B-1-C 재고·생산·외화 계산
- 공통 서비스에 ERP 영역별 재고·발주·소요 및 확정/계획 시나리오, 제품 생산·품질 및 설비 가동률, 통화별 계약 노출·13주 결제 일정을 연결했다. 기존 provider 정책, 기준일 제한과 출처·생성 여부를 유지한다.
- v4 기준 계획 수요에서 M02 첫 부족 2026-12-28 33kg, 구매 포장 단위 올림 필요량 680kg. M01/M03은 해당 기간 실제 부족 없음. 이는 예약된 타 계획의 전용 제한과 생산능력을 반영하지 않은 부분 분석이다. M01 2 lot와 M02 20kg의 현재 안전재고 부족은 별도 표시한다.
- 생산계획 달성률 P01/P02/P03 약 91.75%, 수율 99.11%/98.92%/98.72%, 설비 가동률 84.94%. OEE와 지연일은 미산출. USD 계획 채권 1,425,500, 확정 구매 발주상 예정 지급 280,000을 구분한다. 발주는 회계상 확정 채무와 구별하며 환율·헤지 후 순액은 미산출이다.
- `ExchangeRateInput`은 값·통화쌍·기준일·관측 시각·출처·상태를 받는 4-B-2 연결용 구조이며 이 단계에서는 환산하지 않는다. v4의 M01 과거 기초재고가 음수인 점은 미해결 원천 품질 문제로 기록한다. 재고 전망은 현재 스냅샷 기준이며 과거 기초재고를 신뢰할 수 없다.
- 신규 핵심 pytest 3건: 예약·소수 BOM·입고·부족, 생산·외화 기대값, API 출처와 ERP 비허용 시 내부 결과 확인. Finance 실연동과 정확한 생산능력·납기 지연 계산은 후속 작업이다.

## 2026-12-03 — 4-B-1 최종 마무리
- 공통 API 현금 시나리오에 원천 대출 상환, 채권 회수, 채무 지급, 기타 지급 일정을 추가했다. 기존 일별·주별 잔액, 미달일, 부족일 및 추가 유동성 계산을 유지하고 외화 현금흐름 제외를 표시한다.
- M02 구매 필요량 근거를 응답에 기록: 최초 부족 33kg, 13주 내 최대 부족 679.5kg, 포장 단위 1kg, 부족 보충만 적용한 구매량 올림 680kg. 안전재고까지 회복하는 추가량 759.5kg은 별도이며 680kg에는 포함되지 않는다.
- 음수 M01 기초재고는 과거 재고 분석 제한으로 표시하고, 현재 스냅샷 계획은 유지한다. 예약 재고의 타 계획 전용 제한이 반영되지 않는 가정도 응답에 명시한다.
- 자금 일정 및 M02 산출 근거/재고 제한의 신규 핵심 테스트 3건 통과. 내부·ERP·Finance 연결 입력 및 외부 공급 데이터의 미확보로 일부 결과는 partial/unavailable이다. 4-B-1 구현 범위를 완료 처리; 미지원 분석은 생산능력 기반 지연일, 과거 재고회전, 환율 적용이다.

## 2026-12-03 — 4-B-2-A Finance 시장 데이터 연결
- 기존 Finance 공식 시장 API 프록시 계약을 재사용하는 `FinanceMarketProvider`를 추가했다. 지표 카탈로그·시계열·기준일 이하 최신값·USD/KRW 카탈로그 기반 시계열 조회, timeout/error/unavailable/stale 상태를 제공한다.
- 공통 summary에 전체 지표 카탈로그, 시점 기준 지표, 환율 입력값, 뉴스 미연결 상태를 추가했다. Finance 조회 실패는 내부·ERP 응답을 막지 않으며 환율은 노출 계산에 적용하지 않는다.
- Finance 저장소 API 규격은 읽기 확인했으나 로컬 실제 데이터 연결 상태와 대표 관측값은 검증 미완료다. Finance 설정/데이터 파일은 수정하지 않았다. 4-B-2-A 대표 지표 비교 테스트를 추가 검증할 필요가 있다.


## 2026-12-03 ? 4-B-2-A Finance ?? ??
- ???? ???? ???? ????? ?? `http://127.0.0.1:8002`??, Finance ??? ?? ???? ????. ?? ?? `/api/finance/official-events/indicators` ? `/market-history/catalog` ?? ?? ??(WinError 10061)? ????. ??? ??/?? ????, ?? ???, ?? ??? ?? ??? ???? ??? 4-B-2-A ???? ?? ??? ????. Finance ??? ?? ??? ???? ???.
- Provider ????? ?? ??? ????? ??? ?? ???? ????? ????? ????. ?? ???? ??? ???? ? ??? ?? ???? ?? ??? ?? ?? ?? ?? ??? ??? ????. ?? ?? ?? ????? ?? ??? ????, Company Context? ??/??/???/??/??? ?? ?????? ????????? ???? ????. ?? ??? ?? ???? ???? ?? ????? ????? ???.
- provider cutoff???/????? ?? ?? ? ?? ??? ?? ??? 4? ??. ?? Python ???? SQLAlchemy? ?? ?? ??? import ????, ???? `backend/.venv`?? ?? ???? ?? ??? ????.
- ???: Finance API ?? ???? ?? ???? ? ??/??/???/?? ?? ??? ??, ????? ?? ??? ???? ??. ?? ???? 4-B-2-A ??? ??? ? ??. ??? not_connected ??.

## 2026-12-03 — 4-B-2-A Finance 연동 최종 마무리
- `C:\ajb\git\finance\docs\FINANCE_API_INTEGRATION_GUIDE.md`와 Finance API 코드를 읽기 전용으로 확인하고, `/api/finance/official-events` 실 API를 조회했다. 실시간 응답은 지표 31개, 저장 시장 카탈로그 11개였다. KOSPI/KOSDAQ은 별도 `market-series/{market}` 응답으로 조회했다.
- USD/KRW는 `indicators/USD_KRW/series`로 연결했다. 2026-12-03 기준 1,331.1 KRW per USD, 관측일 2026-11-19, BOK_ECOS이며 14일 경과로 stale 표시한다. 금리 KR_GOV_3Y 3.736% (2026-11-18, BOK_ECOS), WTI_FRED 89.53 USD/barrel (2026-11-17, FRED/EIA), SP500 7,323.63 points (2026-11-18, FRED), KOSPI 5,137.89 및 KOSDAQ 684.81 (2026-11-19, KRX Open API), 제조업 생산지수 126.9 (2026-09-01, BOK_ECOS)를 원천 응답과 Provider에서 대조했다. 관측값은 최신 실시간값으로 간주하지 않는다.
- Provider에 요청 단위 응답 캐시, 주기별 데이터 경과일/상태, 원천 필드 보존, USD_KRW 단위 정규화, null/gap 제거 및 기간 필터를 반영했다. 요약 API의 불필요한 31개 시계열 호출을 제거하고 기준일보다 최신인 항목만 과거 시계열을 조회한다. KOSPI/KOSDAQ 별도 항목을 API 응답에 포함한다.
- 한빛세미텍 Context 기준 직접 관련 지표는 USD_KRW(외화 결제 비중 설정), 간접 참고는 제조업 생산·설비투자, 국가 수출입 총계, CPI/PPI/GDP, 금리와 대표 지수다. 국가/거시 지표를 기업 거래 실적으로 간주하지 않으며, 구리·동박 구매 가격에 대응하는 Finance 지표는 없다.
- 관측일은 발표일이 아니며 vintage도 없어 엄밀한 과거 시점 재현은 불가하다는 제한을 응답에 추가했다. 뉴스는 `not_connected` 유지, 환율 및 시장 영향 계산은 미구현이다.
- Provider 및 요약 API 오류 격리 관련 대상 테스트 6건 통과. Finance 파일/DB/설정, 기존 DB 및 TiDB는 변경하지 않았다. 4-B-2-A 실 API 연결 검증 완료; 최신 데이터 수집 및 종합 영향 계산은 후속 범위다.
## 2026-12-03 — 4-B-2-B 종합 계산 엔진
- `management_sensitivity.py`를 추가하고 `GET /api/management-analysis/summary`에 `integrated_impacts`를 연결했다. 기존 원화 cash forecast, foreign exposure, inventory, Finance related indicators를 재사용한다. 기존 `cash_flow` 응답은 유지한다.
- 관측 USD/KRW 1,331.1 (2026-11-19, stale)을 기준 환산 가정으로 표시했다. FX-AP-DEMO-001 USD 280,000은 372,708,000 KRW, FX-AR-DEMO-001 USD 1,425,500은 1,897,483,050 KRW다. 각각의 원천 ID·결제일·상태를 보존하고 -10/-5/0/+5/+10% 민감도와 확정/계획 분리 현금흐름을 반환한다. 기존 원화 이벤트 source와 중복되는 외화 exposure는 제외한다.
- v4 대출 LOAN-DEMO-001은 고정 시연금리 4.2%, 잔액 1,800,000,000 KRW, 기존 상환표 이자 18,000,000 KRW다. 고정 계약이므로 시장금리 충격의 계약 영향은 0으로 표시하며, 변동금리 계약 재산정은 계약 기준금리·가산금리·재산정 조건이 없어 미산출한다.
- 자재 민감도는 기존 구매 필요량과 최신 저장 구매단가 기준 ±10% 시나리오로 제공한다. 외부 유가/금속 지표를 실제 구매단가 변동으로 직접 적용하지 않는다. 현재 분석의 구매필요량이 0이면 비용 영향도 0이며, 가격 연동 계약/동박 전용 지표가 없는 제한을 명시한다.
- Finance 관련 지표는 관측 수준, 직전 관측 대비 수준 변화, 단위·주기·관측일·관련성·stale 상태로 제공한다. 지수 변화율을 기업 성장률로 해석하거나 매출/수주를 예측하지 않는다. USD 외 통화는 해당 통화쌍 환율 확보 전까지 미환산이다.
- 대상 테스트 6건 통과: API 연결 및 원화 분석 보존, USD 환산/민감도, 확정·계획 현금흐름 분리, 고정금리 처리, 구매 민감도, Finance 오류 시 내부 분석 유지. 전체 테스트는 수행하지 않았다. UI 및 Finance 프로젝트는 변경하지 않았다.
- 4-B-2-B 계산 기반 구현 완료. 제한: USD 외 환율, 변동금리 계약정보, 원자재 가격 연동 조건, 과거 Finance vintage는 미확보. 데이터가 있는 분석은 partial로 제공한다.- ERP v4 구매 필요량 재사용 확인: M02 680 kg × 최근 저장 매입단가 45,000 KRW/kg (PO-FUT-CU-KRW, 2026-12-01) = 기준 30,600,000 KRW. ±10% 단가 가정은 27,540,000~33,660,000 KRW이며 실제 시장가격 전망으로 해석하지 않는다.
## 2026-12-03 — 5-A 경영 대시보드 UI
- 기존 `/api/dashboard` 데모 응답 의존 화면을 공통 `/api/management-analysis/summary` 및 기업 `/api/company/analysis-context` 기반으로 교체했다. 기준일 조회, 새로고침, 8개 KPI와 설정 목표, 계산 결과 기반 브리핑, 13주 현금흐름의 확정/기본/투자/외화 포함 시나리오, 예상일·위험 근거 목록, 12개월 완료월 재무 추이 및 비용 구성을 연결했다.
- 데이터 상태, 생성 여부, Finance 관측일 안내, 원천 오류/미확보, 완료되지 않은 월 전체 자료 안내를 표시한다. 비어 있는 값은 0으로 대체하지 않으며 계산 엔진·백엔드 API는 변경하지 않았다.
- 대시보드 전용 반응형 스타일과 패널/KPI/상태/빈 상태/툴팁 컴포넌트를 구현하고, Power BI·Tableau·TradingView·Dataminr·AlphaSense 공개 기능 설명에서 KPI·분석 계층·기간/시나리오·위험 우선순위 원칙을 반영했다. 상세 규칙은 `docs/UI_DESIGN_GUIDE.md`에 기록했다.
- `frontend` `npm.cmd run build` 통과. Vite 청크 크기 500KB 초과 경고가 남음. localhost 실제 로그인 세션의 1440px 화면을 이 환경에서 확인하지 못해 브라우저 시각 검증은 미완료다. 기존 로컬 서버를 종료하거나 재시작하지 않았다.

## 2026-12-03 — 5-A 화면 품질 보완
- 브리핑 대비, KPI 숫자, 현금 핵심 수치, 위험 강조 및 비용 가독성을 개선했다. KPI 목표 대비 비율을 표시한다.
- 권한 검사를 통과한 ERP 시연 원천 메타데이터의 스냅샷 날짜를 기본 요청일로 사용한다. 수주 미확보를 0으로 표시하던 오류, 값 미확보 시 목표 미달 표시, 재무 추이 기간 오류를 수정했다.
- 프런트엔드 빌드 통과. 인증된 실제 화면 검증과 사용자 최종 디자인 평가는 아직 필요하다.

## 2026-12-03 — 대시보드 조회 분리 진행
- summary에 include_external=false 옵션을 추가하여 내부·ERP 응답에서 Finance 요청을 생략하고, UI가 해당 결과를 먼저 표시한 뒤 기존 전체 summary로 외부 결과를 별도 조회한다. 기준일 변경 시 이전 응답을 무시한다.
- 목표 미확보 판단, 납품 건수 미확보, 재무 추이 기간 및 깨진 추이 문자열을 수정했다. ERP 스냅샷은 기존 권한 확인 API를 통해 조회한다.
- 프런트엔드 빌드 통과. 외부 조회가 내부 계산을 다시 실행하며 요청 간 캐시, 응답 시간 및 인증된 화면 검증은 미완료다. 성능 목표 충족 여부는 확인되지 않았다.

## 2026-12-03 — 경영 분석 성능 계측 및 재사용
- 격리 SQLite + 인증 fixture에서 서비스 직접 호출을 계측했다. 변경 전 내부 0.0549초, Finance 포함 12.0543초. Finance 실제 HTTP 9회: indicators 0.962초, 과거 환율 시계열 5회 합계 약 5.07초, 시장 카탈로그 4.173초, KOSPI/KOSDAQ 합계 1.759초. summary는 매번 계산했으며 run_pipeline의 AnalysisJob 중복 방지는 이 경로와 별개였다.
- 내부 결과 및 ERP grouped 원천을 최대 8개/30초 메모리 캐시로 재사용한다. 키에 DB URL, SQLite 본체/WAL 변경 시각·크기, 기업·사용자·활성 상태, 현재 membership 검사, 기업 설정·프로필, 요청 기준일, ERP 파일 버전과 운영 정책을 포함한다. SQLite 변경은 즉시 키 무효화, 기타 DB는 최대 30초 TTL이다. refresh=true는 내부 재계산을 수행한다.
- 외부 조회에서 이미 계산된 내부 결과와 grouped 원천을 재사용한다. Finance HTTP는 최대 64개/분 단위 캐시(오류 상태 포함), 개별 timeout 2초, 독립 호출 최대 3개 병렬, 자동 재시도 없음. 관측일과 stale 상태는 그대로 보존한다. 전체 시계열의 과거 기준일 fallback은 유지되어 추가 지표 수에 따른 최초 비용 제한은 아직 남는다.
- 프런트 초기 ERP 별도 스냅샷 요청을 제거하고 서버 기본 기준일을 사용한다. 초기 분석 요청은 Context/내부 summary/외부 summary 3개(기존 스냅샷 포함 4개). 새로고침 시 내부 refresh=true, 요청 ID로 날짜 변경 응답 혼입 차단. 브라우저 실제 네트워크·렌더 시간은 미측정이다.
- 최종 서비스 직접 계측: 내부 최초 0.0877초, 반복 0.0200초, Finance 포함 최초 7.2072초, 반복 0.0965초. Finance 실제 HTTP 최초 9회, 반복 0회(Provider 함수는 캐시 접근). 카탈로그 타임아웃은 timeout 상태로 보존한다. 동일 서버 HTTP/브라우저 수치가 아니며 운영 성능으로 일반화하지 않는다.
- 핵심 기존 테스트 7건 통과, 마지막 오류 캐시 보완 후 실 Finance 계측 테스트 1건 통과. 프런트 build 통과(800KB 청크 경고). 정상화된 장기 실행 서버 검증은 재시작 승인 후 필요하며 서버를 종료하지 않았다.
- 제한: 구간별 SQL/직렬화 및 실제 브라우저 렌더 상세 계측, Finance 전체 시간 예산, 동시 동일 Finance 요청 single-flight, Render 다중 worker 캐시 공유는 미구현/미검증이다. 기존 DB 변경·TiDB·Finance 수정 없음.

## 2026-12-03 — 5-A-1 상단 코드 복구
- 손상된 브리핑 한글 문자열을 복구하고 직접 자식 3개 구조 및 콘텐츠 너비 기반 배치를 적용했다. 카드 상단 파란 테두리와 중복 콘텐츠 padding을 제거했다.
- Dashboard 문자열 확인 및 프런트 빌드 통과. 인증된 실제 브라우저 검증은 수행하지 못했다.

## 2026-12-03 — ERP 대시보드 스냅샷 확인
- v4 manifest와 원천 JSON 6개의 SHA-256 무결성 확인. 로컬 설정으로 읽은 SQLite에는 한빛세미텍 기업 ID 1이 있으나 company_analysis_settings 행이 없어 ERP 사용 허용이 기본 false이다. Provider는 시연 ERP 및 생성 데이터 허용을 요구하므로 설정이 없으면 403으로 차단된다. 실제 실행 프로세스의 환경은 확인하지 못해 화면 오류의 단일 원인으로 확정하지 않는다.
- 허용된 ERP 원천 기준일을 summary에 제공하고 사용자가 선택한 날짜와 다르면 해당 기준일을 유지하면서 원천 날짜와 미확보 이유를 표시한다. 데이터나 권한 설정을 자동 변경하지 않았다.
- 격리 인증 API 테스트 및 Provider 권한 테스트 4건 통과. 기본 스냅샷, 가용 현금 32억원, 원화 수주잔고 42.9398억원, 30일 납기 18.47억원, 생산계획 달성률 약 91.75%, 기본 현금 최저 -24.82억원 및 재고 존재를 확인했다. 실제 실행 서버 검증 및 설정 확인은 미완료.

## 2026-12-03 — 5-A-2 KPI 카드
- 기존 summary 응답을 사용해 KPI 8개에 선형 아이콘, 목표 진행률, 기간·원천·생성 상태와 영업이익 미니 차트를 적용했다. 월중 수주 목표는 진행 중으로 표시한다.
- 프런트엔드 빌드 통과. 인증된 실제 화면의 반응형 배치 및 수치 확인은 미수행이다.

## 2026-12-03 — 5-A-3 현금흐름 및 경영 이슈
- 현금 시나리오 선택, 일별 차트·최저점 및 4개 현금 수치와 실제 이슈 목록을 기존 summary 응답에 연결했다. 기존 API 호출 구조는 변경하지 않았다.
- 프런트 build 통과 및 격리 인증 ERP 스냅샷 테스트 1건 통과. 실제 브라우저 시나리오 전환과 화면 검증은 미완료다.

## 2026-12-03 — 5-A-4 재무 분석 화면
- 재무 추이를 매출 막대·영업이익 선과 좌우 축으로 표시하고 비용 도넛 및 제품·거래처 비교 막대를 추가했다. API 호출 및 백엔드는 변경하지 않았다.
- 프런트 build와 기존 완료 월 처리 테스트 1건 통과. 인증된 브라우저의 차트·탭·반응형 검증 및 실제 시연 수치 비교는 미완료다.

## 2026-12-03 — 5-A-5 최종 보정
- 금액 표시 정밀도, 실제 현금 위험 브리핑, 현금 차트 눈금, 재무 범례, 비용 도넛 배치 및 제품 수익률 범위를 보정했다. 기존 API 호출과 시나리오 데이터를 유지한다.
- 프런트 build와 격리 ERP 기준일·수치 및 외화 시나리오 테스트 2건 통과. 인증된 실제 화면과 1920/1440/1280 배치, 상호작용 실측은 미검증이다.

## 2026-12-03 — 5-A-5 헤더 및 상태바 마감
- 데이터 상태를 브리핑 아래로 이동하고 날짜 선택·새로고침을 36px로 정렬했다. 재무 수치와 도넛 범례, 하단 4개 카드의 스타일을 정돈했다.
- API 조회 구조 변경 없이 프런트 빌드 통과. 인증 브라우저의 실제 정렬 및 반응형 검증은 미수행이다.

## 2026-12-03 — 5-A-6 KPI 및 차트 라벨
- KPI progress와 미니 차트를 공통 행에 배치하고 출처는 두 줄로 제한했다. 수주 진행 문구와 100% 막대 상한을 유지하고 USD/KRW 단위를 원/USD로 명확히 했다.
- 현금 차트는 일별 실제값과 1·2·5 단위 눈금, 재무 차트는 월별 좌우 축 및 실제 범례, 비용·수익성은 기존 계산을 유지한다. build 통과. 인증된 브라우저의 픽셀 정렬과 실제 시연 데이터 시각 검증은 미수행이다.

## 2026-12-03 — 6-1 공통 KPI 종합 화면
- 5-B 내부 운영 상세와 6단계 KPI를 통합한다. KPI 페이지가 include_external=false summary와 기업 Context를 사용하며 URL tab/as_of, 기준일·목표 및 ERP 상태를 표시한다. 탭 전환은 조회하지 않는다.
- 기존 16개 KPI 보존 및 배치: 재무(매출·영업이익·순이익·영업이익률·순이익률·전월/전년 매출 성장·비용 증가·부채비율·유동비율·제조원가), 구매(원자재 구매비·재고회전), 판매(수출·수입 비중), 자금/외화(외화 결제 비중). 공통 엔진 제공 재무 수치를 연결하고 나머지는 기간 및 정의 확인 후 상세 탭에 연결한다. 기존 KPI API와 위험 점수 로직은 유지한다.
- 기존 KPI API는 최신 월 자동 선택으로 미완료 월을 포함할 수 있으며 외화 결제 비중은 구매 통화 또는 프로필 정의를 사용한다. 기존 위험 평가는 별도 점수·등급이며 이번 종합 화면 대표 위험으로 사용하지 않는다.
- 프런트 build 및 ERP 스냅샷·완료월 테스트 2건 통과. URL 탭·기준일, 브라우저 렌더 및 실제 화면 수치 비교는 미검증. 상세 5개 탭과 미연결 표준 KPI는 후속 단계로 남는다.

## 2026-12-03 — 6-2 재무·수익성 상세
- KPI financial 탭에 재무 KPI, 12개월 추이 및 현 목표 기준선, 비용과 전월 비교, 제품 수익성·거래처 집중도 및 표준 KPI를 연결했다. Finance 호출과 신규 API 요청은 없다.
- 공통 재무 응답에 직전 완료 월 원천 비용·매출·영업이익, 월별 영업이익률, 비용 성장률을 호환 방식으로 추가했다. 양쪽 월의 매출-비용과 실제 영업이익이 일치하고 시각화가 가능한 경우만 워터폴을 표시한다. 그 외 비용 비교 또는 미확보를 표시한다.
- 핵심 완료월·ERP 보완 테스트 2건과 프런트 build 통과. 인증된 브라우저의 차트, 정확한 시연 수치 및 레이아웃은 미검증. 백엔드 실행 프로세스가 자동 반영되지 않으면 재시작이 필요하다.

## 2026-12-03 — 6-2 재무 기준일 및 워터폴 확인
- 워터폴 각 막대와 tooltip에 실제 시작·종료 이익과 부호 있는 증감액을 억원으로 표시한다. 검증된 기존 회계 관계 및 fallback은 유지한다.
- 격리 인증 API 동일 기업·설정에서 2026-12-02와 2026-12-03 모두 2026-11 완료 월, 순이익 455,458,797원 및 순이익률 약 4.5587%였다. 월별 ERP 손익 보완은 원천 ID·매출·영업이익 일치 및 데이터 사용 정책에 의존한다. 사용자가 본 차이는 격리 조건에서 재현되지 않아 실제 기업 설정·서버 버전·응답 확인이 필요하다.
- 현금·수주·재고·생산 스냅샷은 원천일에만 계산하며, 완료 월 재무는 기준일까지 끝난 월을 사용한다. 시연 ERP 보완 원천이 스냅샷보다 이전 날짜에 사용되던 경로는 기준일 검사로 차단했다. 전월·당월의 매출-재료비-인건비-기타-영업이익 차이는 각각 0원이었다.
- 기업 설정의 산업·세부산업과 기존 템플릿을 활용하는 KPI Registry 및 산업별 KPI Template을 후속 설계에 반영한다. 지표 정의·단위·산식·기간·데이터 상태를 공통 등록하고 산업별 적용과 기업별 설정을 분리한다. 이번 단계에서 구현하지 않았다.
- 격리 API 기준일·미래 차단 테스트 및 내부 단독 테스트 2건, 프런트 build 통과. 실제 브라우저 워터폴 라벨과 실행 중 서버의 서로 다른 화면 상태는 미검증이다. 백엔드 재시작이 필요하며 기존 서버는 종료하지 않았다.


### 6-7 ?? UI ?? ??
- KPI ???, ?? ??, ? ?? ??, ?? ??, ?? ?? ???, ?? ??? ?? ??? ?? ? ??.

## 2026-12-04 — 6-2 ERP 로딩 장애 확인 및 회귀 검증

- 사용자가 확보한 기존 응답의 `erp_snapshot_as_of: null`과 전 영역 `error` 조합은 `management_analysis.py`의 ERP provider 초기화·가용성 검사 예외 처리 경로와 일치한다. 실제 예외 유형은 확인하지 못했다. 8000번 리스너는 Uvicorn PID 22860이며 가상환경 실행 PID 24244의 자식이다. 8000 직접 요청과 5174 프록시 요청은 같은 서버 로그에 기록되었으며 인증 없는 요청은 401이었다.
- 로컬 SQLite를 읽기 전용으로 열어 한빛세미텍의 ERP·생성 데이터 허용 상태를 확인했다. 기존 v4 원천 파일 6개의 해시가 manifest와 일치했고 모든 영역을 읽었다. 로컬 원천으로 장애가 재현되지 않아 서비스 코드는 변경하지 않았다.
- 실제 v4 파일을 사용하는 인증 summary 통합 테스트를 보강해 통과했다. 12월 2일 매출 99.91억원, 영업이익 5.99억원, 영업이익률 약 6%, 순이익 455,458,797원(4.56%), 현금 32억원, 신규 수주 18.47억원, 잔고 42.9398억원, 생산 달성률 약 91.75%, 납기 100%, 안전재고 미달 2개, 최저 현금 -24.82억원과 추가 유동성 34.82억원을 확인했다. 12월 1일은 순이익 보완 미적용, 12월 3일은 동일 완료 월의 순이익 보완 유지와 일별 ERP 스냅샷 미확보를 검증했다.
- 실행 서버의 인증된 ERP 응답과 기존 브라우저 오류의 traceback은 추가 확인이 필요하다. 이번 변경으로 인한 재시작은 필요하지 않다.

## 2026-12-04 — 6-3 판매·수주 분석
- 공통 summary 응답을 재사용하는 판매·수주 탭을 구현했다. 월별 KRW 확정 수주와 계획 수주, 설정 목표, 잔고 및 30일 납기 구성을 표시하며 확보되지 않은 실제 납품 금액과 제품별 수량은 미확보로 표시한다.
- 실제 v4 기반 2026-12-02 지표 및 2026-12-01/03 스냅샷 차이를 통합 회귀 테스트에서 확인했다. 회귀 테스트 1건과 프런트엔드 build 통과.

## 2026-12-04 — 6-3 판매·수주·납품 보완
- 기존 주문·라인·납품 원천을 이용해 summary 판매 값에 주차별 확정 납기 금액, 거래처명별 수주잔고, 제품별 확정액·잔고·납품 수량의 계약 단가 환산액, 월별 납품 환산액과 정상·지연 건수를 추가했다. 계획 주문은 확정 주문에 포함하지 않는다. 납품 환산액은 회계 매출로 표시하지 않는다.
- KPI 판매 탭에 목표 기준선, 주차별 납기 차트, 거래처·제품 상세와 납품 추이를 연결했다. v4 통합 회귀 테스트 1건 통과, 데이터 있음/없음 React SSR 확인, 프런트 build 통과. ERP 수주 원천에 제품별 남은 수량 및 개별 일정은 확보됐으나, 별도 인식 매출 금액은 원천에 없어 미확보다.
- 백엔드 summary 응답 변경으로 백엔드 재시작 필요.

## 2026-12-04 — 6-4 구매·재고 분석
- 기존 inventory/BOM 분석을 유지하고 summary에 원천 발주액·공급업체명·기준일 재고 평가액·확정 입고 주차별 금액을 추가했다. KPI 구매·재고 탭에 월별 구매, 공급업체, 품목별 현재·예약·가용·안전·입고 수량, 13주 확정/계획 수요 전환, 구매량·반올림·비용·리드타임 기반 권장 발주일을 연결했다. 통화 및 품목 단위는 분리했다.
- v4 통합 API 회귀 테스트 1건 통과. 확인값은 재고자산 578,600,000원, M01/M02 안전재고 미달 2 lot/20kg, M03 미달 없음. 동박 계획 수요 부족 2026-12-28 33kg, 최대 679.5kg, 포장 단위 구매 680kg. 확정 수요 기준 실제 부족 없음. 데이터 있음·없음 React SSR 및 프런트 build 통과.
- 구매액은 발주 원천 금액으로 실제 회계 매입 인식액과 다를 수 있다. 구매 계획 발주, 현재가 기반 비용, 확정 입고 지연은 원천 범위 부족으로 미확보한다. 백엔드 수정으로 서버 재시작이 필요하다.

## 2026-12-04 — 6-4 구매·재고 화면 필드 연결 보완
- 실제 summary 필드 확인에서 재고 응답에 `material_name`이 누락되어 표, 선택 목록, 구매 의사결정 품목명이 공란으로 렌더링되는 원인을 확인하고 inventory 결과에 원천 자재명을 포함했다. 구매 summary 필드(`purchasing.value.inventory_asset_krw`, 구매 실적, 입고일정, 공급업체별 금액)는 v4 원천 기반으로 정상 생성되며 화면의 동일 필드 참조를 확인했다.
- 재고 전망은 기존 계산을 유지한다. 총현재고에서 시작하고 예약량은 계획 수요로 한 번 반영한다. UI에 총현재고·예약·가용 수량을 함께 표시하고 전망선을 총재고로 명시했다. 구매 결정에는 부족 해소량, 안전재고 회복량, 리드타임·단가 출처와 기준일이 지난 권장 발주일 상태를 표시한다.
- ERP 연결 전 시연 provider 사용 및 운영에서 자동 대체 금지 정책을 UI_DESIGN_GUIDE.md에 명시했다. v4 통합 테스트 1건, 데이터 있음·없음 React SSR, frontend build 통과. 백엔드 재시작 필요.

## 2026-12-04 — Finance 로컬 API 연동 준비
- 최신 `FINANCE_API_INTEGRATION_GUIDE.md`의 분리된 `financial_economic`·`industry` 목록, 기준 시작일/종료일이 있는 지표 시계열, 선택적 관세 카탈로그 규격으로 client를 보완했다. Finance 프로젝트 파일이나 DB에는 접근·수정하지 않았다.
- 기존 timeout 2초가 직접 원인이었다. 로컬 8002 API에서 필터 없는 지표 목록(1.76MB, 약 4.1초)과 시장 카탈로그(약 3.4초)가 timeout보다 오래 걸렸고, 구 client의 시계열 요청에는 필수 `start`/`end`가 없었다. timeout 설정을 `FINANCE_API_TIMEOUT_SEC`로 분리(기본 15초)하고 외부 호출을 단계별로 제한해 동시 요청 경합을 줄였다.
- 기업 분석 설정의 업종·제품·원자재·외화/대출 관심·선택 indicator ID를 이용해 지표를 선택하고, 반도체는 산업 지표 및 HS 8542로 연결한다. 등록된 교역국만 관세 카탈로그에 전달하며 1,845개 시계열 전체 목록을 받지 않는다. 명시된 HS 코드가 있으면 해당 코드를 우선한다.
- 실제 8002 API 및 로컬 기업 설정을 사용한 검증: 경제 48개·산업 15개 카탈로그, 선택 지표 25개, 2026-12-02 기준 모든 관측일이 기준일 이하, 무역 카탈로그 16개 관련 옵션. USD/KRW 1,331.1원(관측일 2026-11-19, BOK_ECOS)은 기준일 시점에 오래된 자료로 `stale` 표시. 시장 카탈로그 17개는 응답 정상, KOSPI/KOSDAQ은 해당 기준일에서 오래된 관측으로 `stale`. Finance 상태 `partial`은 이 오래된 관측값을 나타내며 내부 KPI/ERP 계산은 유지된다. API에서 발표일·빈티지 자료는 제공하지 않아 과거 발표정보 재구성은 미지원.
- ERP 통합 회귀 및 Finance 내부 계산 연계 테스트 2건 통과, Python 문법 검사 통과. final-project 백엔드만 기존 run.py/가상환경으로 재시작했고 HTTP 200 및 Uvicorn 시작 로그를 확인했다(부모 PID 32148, 8000 listener PID 31752).

## 2026-12-04 — 6-5 생산·품질 분석
- 생산 분석에 완료 월별 계획·실적·달성률과 제품별 누계, 양품·불량·재작업·폐기 및 수율·불량률을 추가했다. 품질 수량은 같은 제품·월의 생산수량과 검사 분모가 일치하는 경우만 계산한다. 설비 그룹·월별 계획/가동/비가동 시간 및 가동률, 확정·계획 수요를 구분한 향후 계획을 제공한다.
- KPI 생산·품질 탭에 6개 핵심 KPI, 월별 계획 대 실적/달성률, 제품별 생산·수율 목표 비교, 수율·불량률 추이, 설비 가동 추이 및 자재 부족 영향 계획을 연결했다. 단위별 생산량을 분리했고 구매·재고 분석의 자재 부족 계산을 재사용했다. 진행 중인 월은 월말 실적에서 제외한다.
- 2026-12-02 한빛세미텍 ERP v4 검증: 완료 월은 2026-11, 계획 달성률 P01/P02/P03 각각 약 91.75%, 수율 99.11%/98.92%/98.72%, 설비 가동률 84.94%. 제품별 생산계획 부족과 BOM 자재 부족 영향 계획이 응답에 포함된다.
- 불량 원인 분류, 비가동 원인, 정비 일정, 생산능력 및 OEE 산출용 성능 자료는 ERP v4 원천에 없어 미확보로 표시한다. `people_capex.json`도 확인했으며 부서별 인원·근무시간 및 투자 계획만 있고 설비능력·정비일정은 없다. 진행 월 생산 실적도 미확보다.
- ERP 통합 회귀 테스트 1건 통과, 원천 기반 데이터 있음·미확보 ProductionAnalysis React SSR 통과, frontend build 성공(기존 대형 번들 경고). final-project 백엔드만 재시작했고 HTTP 200과 시작 로그를 확인했다. 새 8000 listener PID 9292; Finance 및 프런트엔드는 재시작하지 않았다.
## 2026-12-04 — 6-6 자금·유동성 분석
- 기존 현금흐름 시나리오 및 외화 민감도 계산을 재사용하고 13주 주별 유입·유출과 유동성 요약(채권·채무 일정, 연체 구간, 대출 상환)을 추가했다. KPI 탭은 확정/기본/투자/외화 시나리오 선택에 맞춰 6개 현금 KPI와 일별·주별 전망을 갱신한다.
- ERP v4 기준 2026-12-02: 현금 32억원, 최소 운영자금 10억원; 확정 최저 12.98억원, 기본 최저 -24.82억원/추가 필요 34.82억원/운영자금 미달 2027-01-25/현금 부족 2027-01-28; 투자 포함 최저 -29.32억원/추가 필요 39.32억원. 2027-02-10 상환 원금 18억원 및 이자 1,800만원. USD 계획 수취 1,425,500, 확정 지급 280,000.
- Finance USD/KRW 실제 응답은 1,331.1원(관측 2026-11-19, BOK_ECOS, 기준일 대비 오래된 관측)으로 표시한다. 장부 AR/AP 잔액과 계약 일정은 별도 범위로 구분한다. 당좌비율, 회수·지급 기간, 현금전환주기는 평균 잔액/매출·매입 원천 부족으로 미확보이며, 미제공 만기·상대처 데이터는 생성하지 않는다.
- ERP 통합 회귀 및 외화 계산 테스트 2건 통과, 정상/미확보 LiquidityAnalysis React SSR 통과, frontend build 성공(기존 번들 크기 경고). 백엔드 수정으로 final-project 8000 서버 재시작 필요하며 서버 반영 확인은 재시작 후 수행한다.
- 후속 반영: final-project 백엔드 재기동 완료(8000 listener PID 32152, HTTP 200). 로그: `%TEMP%\dayribbon-final-ajb\backend-6-6-20261204-141755-output.log`, `%TEMP%\dayribbon-final-ajb\backend-6-6-20261204-141755-error.log`. ERP 통합 및 외화 시나리오 핵심 테스트 2건 통과; LiquidityAnalysis 정상/미확보 SSR 및 frontend build 통과.


## 2026-12-04 — 6-7 KPI 통합 검증 및 완성도 개선
- 공통 KPI Registry를 analysis context에 추가했다. 각 정의에 ID/표시명/정의/계산 참조/단위/출처/기간/주기/목표 방향/경고 기준/분석 영역/적용 범위와 기업 설정 목표를 연결했다. GENERAL·MANUFACTURING·SEMICONDUCTOR_MANUFACTURING에서 기존 계산 엔진·목표 설정을 재사용하며 공통/제조업 지표를 구분했다.
- 공통 KPI 카드에 지표별 아이콘과 목표 방향 기반 상태 색을 적용했다. 목표가 없는 카드와 종합 목표 행의 빈 진행 막대를 제거하고, 미확보·일부 확보를 중립/주의 상태로 구분했다. 종합 현황에서 수주 감소, 생산·납기 목표 미달, 고객 집중도 기준 초과 등 확보된 비교 근거만 연결한다.
- 재무 거래처 월별 구성비와 평가 기간 집중도를 분리했다. 월별 구성비는 파란색으로 표시하며 상위 5개 표시는 전체 분모 집계와 분리했다. 3개월 평가는 2026-09-01~2026-11-30이고 원천 완전성 조건 미달로 위험 판단을 보류했다. 기업 매출 9,991,019,699원, 제품 매출 합계 9,438,345,480원(차이 552,674,219원), 거래처 매출 합계 9,497,915,170원(차이 493,104,529원)을 화면에 표시하고 보정하지 않았다. 정확한 차이 원인은 확인되지 않아 집계 범위 차이 가능성만 안내한다.
- 판매·수주에 월별 납품 계약 환산액과 준수율 추이, 거래처·제품 수평 비교 및 기간 범위 안내를 보완했다. 구매·재고는 부족일/구매량/단가·비용을 표로 정리하고 M02의 최대 부족 679.5kg, 부족 해소 발주 680kg, 안전재고 회복 총량 759.5kg이 서로 더하는 값이 아님을 명시했다. 생산 수율·불량률 축을 분리했고 설비 추이선 중첩을 안내한다. 유동성은 현금 0 미만/운영자금 미달 구간과 통화·확정/계획별 채권채무 만기·상대처 분포를 시각화했다. Finance 환율 안내를 실제 Finance 관측값 기반으로 수정했다.
- 실제 ERP v4 기준 2026-12-02 요약 검증: 매출 9,991,019,699원, 영업이익 599,458,797원, 순이익 455,458,797원, 확정 수주잔고 4,293,980,000원, 납기 준수율 100%, 재고자산 578,600,000원, 안전재고 미달 2개, 생산 달성률 약 91.75%, 설비 가동률 약 84.94%, 기본 현금전망 최저 -2,482,000,000원/추가 필요 3,482,000,000원.
- KPI Registry·ERP 핵심 테스트 2건 통과. 다섯 분석 컴포넌트 모두 실제 원천 응답 및 미확보 상태 React SSR 통과, 기본 전망→확정 거래 선택의 React 이벤트 전환 확인. frontend build 1회 성공(기존 500KB 초과 번들 경고). 인증된 브라우저 화면은 검증하지 않았다.

- 백엔드 반영: final-project 8000만 재시작, 새 listener PID 30764, HTTP 200. stdout/stderr 로그는 `%TEMP%\dayribbon-final-ajb\backend-6-7-20261204-151641-output.log`, `%TEMP%\dayribbon-final-ajb\backend-6-7-20261204-151641-error.log`. Finance(8002) 및 프런트엔드 서버는 재시작하지 않았다.

- 빌드 1회 후 적용한 거래처 확정 수주/잔고 차트 및 주차 범위 문구 보완은 Vite React 렌더링으로 추가 확인했다. DOM 이벤트 검증: 현금 시나리오 기본 전망→확정 거래, 재고 품목 M02 및 확정 수요 선택 통과(테스트 DOM은 차트 크기 0 경고를 출력하므로 실제 브라우저 시각 배치 검증과는 구분).

- 추가 확인: 거래처별 확정 수주 및 잔고 가로 차트, 주차 납기 집계 시작·종료 주 표시를 최종 Vite 렌더링에서 확인했다. React DOM 선택 동작도 기본 전망→확정 거래, M02, 확정 수요 전환을 통과했다.



## 2026-12-04 6-7 최종 핵심 오류 수정
- 수주 감소: 월별 확정 수주가 월 합계라 진행 중인 월과 완료 월의 동일 경과기간 비교가 불가능하다. 진행 중인 월의 감소 이슈는 만들지 않고 종합 현황에 당월 누계 수주를 표시한다. 기준월 이전의 완료 월끼리만 감소를 비교한다.
- 환율 민감도: 로컬 Finance API에서 USD/KRW 1,331.1원(관측일 2026-11-19, 출처 BOK_ECOS, 2026-12-02 기준 13일 경과)을 확인했다. 격리된 인증 summary 조회에도 -10%, -5%, 0%, +5%, +10% 시나리오가 반환됐고 React 필드 연결도 일치했다. 화면에 관측일·출처·경과일·참고 시나리오임을 표시한다. 실제 로그인 브라우저에서 미표시 현상을 재현하지는 못했다.
- KPI 색상: 확보 상태만으로 정상/주의 색을 부여하지 않도록 분리했다. 일반값과 일부 확보는 중립, 미확보/오류는 회색, 명시 목표 미달·안전재고 미달은 주의, 예상 자재 부족·현금 부족은 위험으로 표시한다.
- 검증: ERP 스냅샷 및 FX 민감도 테스트 2건 통과, KPI 색상/완료 월 비교 런타임 단언 10개 통과, 프런트엔드 빌드 통과. 백엔드 코드는 수정하지 않아 재시작이 필요 없다. 실제 브라우저 검증은 수행하지 않았다.


## 2026-12-04 6-7 delivery schedule chart
- The confirmed delivery chart now renders every calendar week intersecting the 30-day query window, keeps the existing 30-day backlog ratio unchanged, caps bars at 40px, and labels amounts in KRW (100 million KRW units).
- Missing weeks are shown as no scheduled delivery only when the sales result is available; otherwise they are labeled unavailable. No order rows or demo amounts are generated.
- Frontend build passed. Backend/API unchanged; no restart required.

## 2026-12-04 7-1 company external environment analysis
- Added an authenticated company external-environment endpoint and a company-oriented view reusing the shared Finance provider, cache, timeout and management summary. The page loads a limited set of profile-related indicator series and requests a trade series only after the user selects a catalog option; it does not bulk-load the 1,845 trade series.
- Profile selection now recognizes configured USD exposure, semiconductor industry, copper foil raw material and country context. HS 8542 is explicitly presented as a broad industry-level candidate, not an exact product/material mapping. Copper benchmark changes remain assumption scenarios separate from ERP purchase costs; fixed-rate loans remain unchanged and refinancing is separately labeled as a one-year reference scenario.
- Actual local Finance API plus Hanbit Semiconductor ERP v4 request for 2026-12-02 returned HTTP 200. Observed USD/KRW was 1,331.1 KRW/USD from BOK_ECOS on 2026-11-19 (13 days old at the analysis date; stale/reference only). The response included USD 280,000 confirmed payable and USD 1,425,500 planned receivable, with -10%, -5%, 0%, +5%, +10% sensitivity rows. Copper PCOPPUSDM was 14,507.9736 USD/metric ton at 2026-10-01; observed month-over-month change was +0.2413%, with 0/50/100% pass-through scenarios only. KR SME loan market rate was 4.65% (2026-10); KRW 1.8bn principal refinance sensitivity was ±KRW 18m annual interest per ±1 percentage point, without repricing the existing fixed-rate contract.
- Finance returned 63 economic/industry catalog indicators, selected 37 for this company and loaded 12 series for the page. The 12 observed series were all stale as of 2026-12-02; this is shown as freshness status, not as current data. Trade catalog returned 16 observed choices under broad HS 8542 and country filters; exact company item mapping remains unverified. Finance market-history catalog returned 17 assets; the guide lists 19 supported market series because KOSPI and KOSDAQ are direct-series IDs outside that catalog (both direct series endpoints returned HTTP 200). No Finance project files or database were changed.
- ERP dashboard snapshot regression and profile-indicator selection tests passed (2 tests). The new page rendered with the actual API payload and unavailable state under React SSR; frontend build passed once. An initial SSR assertion was too strict about response text and was corrected; final render checks passed. No authenticated real-browser validation was performed.
- Final SSR cell check confirmed the USD 1,425,500 planned receivable appears only under receipts and the USD 280,000 payable only under payments; missing-data rendering also passed. Final frontend build passed (Vite retained its existing >500 KB chunk warning).
- Backend code changed; final-project backend 8000 was restarted with its existing environment and the external-environment route/response will be checked on the listener. Finance 8002 and frontend server were not restarted.
- Required follow-up before final validation: improve realistic variation in the ERP demo data and consistency between demo management incidents and the underlying ERP events.


## 2026-12-04 7-1 ???? ?? ?? ?? ??
- ???? ???? ??, ??, ???, ?????, ?????, ???????, ?? ?? ?? ??? 7? ??? ????. ? ??? ?? ???? ?? ??? ????, ??? ?? ?? ???? ????. ?? ??? ??? ?? ??? ??? ?? ? ?? ??? ???. GDP??? ??? ??/??? ???? ???? ??? ??? ????. Finance ?? ??? ??? ?? ??? ?? ?? ???? 5? ?? ?? ??? ???, ???????? ????????? ??? ???? ??? ????. ?? ?? ????? ?? ????? ???? ?? ?? ???? ????. ?? ?? 3? ??? ?? ???? ?? ?? ???? ???.
- ?? ERP ???? ??? M01? ?? ?? PO-HIST? ?? ??? 30,000,000 KRW/lot??, ?? ?? ?? ?? PO-FUT-WAFER-USD? 8,000 USD/lot??. ??? ?? ??? ?? ?? ? ?? ?? ??? ????, ??? ??????????? ????. ??? ??? ?? ?? ??? ???? ?? ?? ????.
- ??: ?? `test_authorized_snapshot_default_and_explicit_date` 1? ??. 2026-12-02 ?? Finance ??(12? ???)? ??? ?? ? 5? ?? ? ?? ??? React StrictMode ??? ?? ??. ?? ??? ???????? ????, ?? ??? ?? 1?? ?? ?? 1???? ?? ?? ??? ???? ???. ????? build 1? ??(?? ?? ?? ??). ?? ???? ?? 53.2?, ?? 21.76??? ???? ?? ???? ???.
- ??? ??? ????. 8000 ??? PID 35832? ??? ? ?? ?? ??? ?? ? ?? ?????. ?? Uvicorn listener PID 17736(?? ?? ???? PID 22840), OpenAPI HTTP 200 ? ?? ? `group` ???? ??? ????. stdout/stderr? `%TEMP%\dayribbon-final-ajb\backend-7-1-final-20261204-175519-output.log` ? `backend-7-1-final-20261204-175519-error.log`? ????. ??? ?? ???? ???? ? ???? ???? ???.
