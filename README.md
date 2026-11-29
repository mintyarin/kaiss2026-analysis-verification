# KAISS 2026 논문 분석과 재현 코드

이 저장소는 KAISS 2026 논문의 교육자료 재분석, 교정용량 모형 및 570응답 재생실험에 사용한 코드와 실행 결과를 제공한다. 원자료의 출처, 실행 환경, 실험 조건, 난수 시드와 결과표를 함께 수록했다.

교육자료의 평균과 주요 회귀계수, 공개 응답 라벨의 집계는 원자료로 확인했다. 재생실험은 기존 원고의 99조건 명세와 시드가 확보되지 않아, 별도로 정의한 324개 후보 조건 중 실행 가능한 270개 조건을 분석했다. 기존 99조건과 이번 분석의 차이는 [설계 문서](docs/REPLAY_DESIGN.md)에 정리했다.

- 원자료: [GenAICanHarmLearning](https://github.com/obastani/GenAICanHarmLearning), 사용 커밋 `2f63dae1a01d51453826fe07ef5cf6678e339588`
- 실험 명세: 결과 확인 전에 기록한 커밋 `0a66b000862afd7faebb3f27120d2757447f8e8c`
- 분석일: 2026-11-27, Asia/Seoul 기준. 일부 로그의 UTC 날짜는 2026-11-26이다.
- 문서 개정일: 2026-11-29. 분석 조건과 수치 결과는 2026-11-27 실행을 기준으로 한다.

## 주요 결과

교육자료는 우등반을 제외한 2,899개 학생-세션, 839명, 44학급으로 구성된다. 회귀에는 결측값을 제외한 2,848행, 825명, 44학급을 사용했다. 평균과 주요 회귀계수는 기존 원고의 반올림값과 일치했다. 학급 군집 HC1 소표본 보정식은 `G/(G-1)*(N-1)/(N-K)`이며 K=35다. 추론에는 t(43)을 사용했고, 원 R 코드의 stargazer 기본 정규 기준에 대응하는 결과도 별도 열에 저장했다.

교정용량 모형에서 정책 우위가 바뀌는 양의 교차점은 1,000응답당 **177.692307692슬롯**이다. 이는 정책 A가 모든 경보를 검토하고 정책 B는 용량 제약을 받는 구간에서 나타나며, 해당 모형의 매개변수에 따른 결과다.

재생실험에는 57문항에 대한 응답 570개의 공개 라벨을 사용했다. 정답은 290개, 논리 오류는 237개, 산술 오류는 43개다. 324개 후보 중 270개 조건을 각각 3,000회 실행했고, 예산을 초과하는 54개 조건은 실행 불가로 기록했다. 대표 조건의 잔존 오류량은 다음과 같다.

| 총예산 | Rand. | Audit | Cost+ | Δ Cost+ − Rand. | 짝지은 MC 95% 구간 |
|---:|---:|---:|---:|---:|---|
| 120 | 238.840333 | 225.537667 | 257.172333 | +18.332000 | [18.093360, 18.570640] |
| 300 | 177.551333 | 128.189667 | 157.478333 | −20.073000 | [−20.441549, −19.704451] |

표는 개입 실현값의 평균이며 k=1, q=0.8, h=0.1, 오표기율=0인 조건이다. Rand.는 무작위 검토, Audit는 추가 감사비용 e=0, Cost+는 e=1인 감사 기반 검토다. Rand.와 Δ는 e=1 조건 ID 42/204의 동일 반복에서 계산했다. Audit는 별도의 e=0 조건 ID 36/198에 해당한다. 조건 간 난수는 독립이며, 같은 조건의 정책은 응답별 개입 난수와 선택 순서 난수를 공유한다. 실현값과 선택 조건부 기댓값은 CSV의 `estimator` 열로 구분한다.

무작위 검토의 이론 기댓값은 120슬롯에서 238.947368421, 300슬롯에서 177.368421053이다. 몬테카를로 표준오차와 이론값의 비교, Fraction 동적계획법으로 계산한 감사 정책의 정확 기댓값은 [검증보고서](docs/VERIFICATION_REPORT.md)에 제시했다.

270개 실행 조건 중 감사 기반 정책의 잔존 오류 평균이 낮은 조건은 188개, 높은 조건은 82개였다. 짝지은 MC 95% 구간은 187개 조건에서 0보다 작고, 82개에서 0보다 크며, 1개에서 0을 포함했다. 기존 원고의 73/26 집계와는 조건 구성이 다르다. 매 반복 정오 라벨을 새로 전역 순열한 음성대조(S=120, e=0)에서 Audit−Rand.의 실현 평균은 −0.106333, MC 95% 구간은 [−0.388855, 0.176188]이었다. 이 결과에서 명확한 차이는 확인되지 않았으며, 정책의 동등성 여부는 판단할 수 없다.

## 실행 방법

Python **3.12.14**와 Git을 사용한다. 먼저 `python --version`으로 버전을 확인하고, 다른 버전이 기본으로 설정되어 있으면 3.12.14 실행 파일의 전체 경로를 사용한다. 최초 분석과 별도 가상환경의 재실행은 Windows x64에서 수행했다. 직접 및 간접 의존성은 `requirements.txt`에 고정했다. 다른 OS나 BLAS 환경에서는 부동소수점 계산의 마지막 자릿수가 달라질 수 있다.

Windows PowerShell:

```powershell
git clone https://github.com/mintyarin/kaiss2026-analysis-verification.git
cd kaiss2026-analysis-verification
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/run_all.py
```

POSIX 환경에서는 다음 명령을 사용할 수 있다. POSIX에서의 실행은 이번 검증에 포함되지 않았다.

```bash
git clone https://github.com/mintyarin/kaiss2026-analysis-verification.git
cd kaiss2026-analysis-verification
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/run_all.py
```

`run_all.py`는 원자료 다운로드와 해시 검사, 회귀, 모형, 재생실험, 동적계획법 검산, 810,000행 재집계, 25개 테스트, 표와 그래프 및 보고서 생성을 순서대로 수행한다. 최초 실행에서 전체 재생실험에 걸린 시간은 약 46초였다. 다운로드와 환경 구축을 포함한 소요 시간은 장비와 네트워크에 따라 달라진다.

기존 결과로 보고서의 문장만 다시 생성할 때는 다음 명령을 사용한다. 이 옵션은 결과표와 그래프를 덮어쓰지 않는다.

```powershell
.\.venv\Scripts\python.exe scripts/build_report.py --report-only
```

Microsoft Word가 설치된 Windows에서는 개정 보고서를 PDF로 저장할 수 있다. Word는 수치 분석의 실행에 필요하지 않다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/render_report.ps1
```

## 파일 구성

| 경로 | 내용 |
|---|---|
| `scripts/` | 다운로드, 회귀, 모형, 재생실험, 검산, 보고서 및 패키징 코드 |
| `requirements.txt` | Python 패키지와 고정 버전 |
| `config/` | 실행 전에 기록한 324개 후보 조건, 실행 가능 여부, 시드와 반복 수 |
| `tests/` | 확률 경계, 예산, 비복원 추출, 정보 누출, 개입 및 평균과 분산 검사 |
| `docs/source_manifest.json` | 다운로드 URL, 원자료 커밋, 시각과 SHA-256 |
| `docs/VERIFICATION_REPORT.md` | 분석 방법과 결과를 정리한 검증보고서 |
| `docs/2026-11-29_KAISS2026_분석검증보고서_v02.docx` | 문장을 개정한 편집 가능 보고서 |
| `docs/2026-11-29_KAISS2026_분석검증보고서_v02.pdf` | 개정 보고서의 Word 저장본 |
| `docs/MANUSCRIPT_REVISIONS.md` | 2026-11-27 검토 원고와 재분석 결과의 비교 및 개정 기록 |
| `docs/REPLAY_DESIGN.md` | 감사비용, 동률 처리, 정보 사용, 난수와 추정량의 정의 |
| `docs/ORIGINAL_DESIGN_SEARCH.md` | 기존 코드 탐색 범위, NEW99와 원 99조건의 구분 및 원본 해시 |
| `results/regression/` | 표본 점검, 평균, 회귀계수, 표준오차, 구간과 공분산 비교 |
| `results/replay/` | 조건별 평균, SD, MCSE, MC 95% 구간, 810,000회 반복 및 음성대조 3,000회 결과 |
| `results/independent/` | 기본 4개 감사 조건의 정확 기댓값과 MC 편차 |
| `results/tables/` | 대표 결과표, 회귀표와 2026-11-27 원고 비교표 39행 |
| `results/replay_verification.json` | 저장된 전체 반복의 재집계 검사 결과 |
| `figures/` | 그래프의 PNG, SVG 및 PDF 파일 |
| `logs/` | 실행 명령, 시각, 종료코드, 출력, 환경과 재실행 기록 |
| `manifests/` | 배포 파일과 핵심 수치 파일의 SHA-256 |

2026-11-27의 보고서 v01과 [최초 배포본](https://github.com/mintyarin/kaiss2026-analysis-verification/releases/tag/2026-11-27-v01)은 당시 기록으로 보존했다. 실행 전 명세와 원본 로그도 같은 시점의 기록이다. 현재 설명 문서와 보고서 v02에는 2026-11-29의 문장 개정과 도구 버전 확인 사항을 반영했다. `manuscript_comparison.csv`는 2026-11-27 검토 기록이므로, 모델 버전에 관한 당시의 미확인 메모가 포함되어 있다.

## 재현 검증

공개 커밋 `6918536f1c86cb934cb5444f01e3343ee989b89e`를 새 디렉터리에 clone하고 Python 3.12.14의 새 가상환경에서 원자료 다운로드부터 전체 분석과 25개 테스트까지 재실행했다. 270조건×3,000회와 음성대조 3,000회를 완료했으며, CSV/GZ 21개와 JSON 10개 등 31개 핵심 결과의 SHA-256이 일치했다. 실행 기록은 `logs/fresh_validation.json`, `logs/fresh_core_comparison.json`, `logs/fresh_run/`에 있다. 검증은 같은 Windows 컴퓨터의 별도 가상환경에서 수행했다.

2026-11-29 문서 개정 후에도 31개 핵심 결과의 해시가 일치했고 25개 테스트가 통과했다. 분석 소스, 설정, 결과, 원본 로그와 v01 보고서를 포함한 기존 142개 파일의 바이트를 대조했다. 개정 보고서는 Word에서 8쪽 PDF로 저장하고 전 페이지를 시각 점검했다. 확인 내용은 [문서 개정 검증 기록](logs/editorial_review_20261129.json)에 있다.

CSV/GZ 결과의 동일성은 다음 명령으로 확인한다.

```powershell
.\.venv\Scripts\python.exe scripts/verify_results.py --hash-root results --compare-hashes manifests/numerical_sha256.json --output logs/numerical_hash_check.json
```

JSON을 포함한 31개 핵심 결과는 다음 명령으로 확인한다.

```powershell
.\.venv\Scripts\python.exe scripts/compare_core_results.py --reference manifests/all_core_sha256.json --output logs/core_hash_check.json
```

## 자료 이용과 해석 범위

원자료 저장소의 해당 커밋에는 명시적인 LICENSE가 없었다. 이 저장소는 분석 코드와 식별자가 없는 파생 결과를 제공하며, 원 CSV, 원 R 코드와 저자 PDF는 원 출처에서 내려받도록 구성했다. 학생 식별자, 응답 텍스트, 원고 원본, 연락처와 인증정보는 공개 파일에서 제외했다. 제3자 자료의 권리는 원 권리자에게 있다.

분석에는 출판 본문과 표 1, 저자의 공식 68쪽 본문 및 부록을 대조했다. 출판 부록 PDF는 HTTP 403 및 다운로드 인증 화면으로 접근이 제한되어 저자본 부록을 사용했다. 자료의 열 대응, 결측값 처리와 통계 사양은 [출처 문서](docs/SOURCES.md)에 정리했다.

재생실험은 공개된 수작업 정오 라벨을 재사용한 분석이다. 새로운 GPT 응답 생성이나 독립 맹검 재채점은 포함하지 않았다. q와 h는 고정한 가정이며 현장 효과의 추정값은 아니다. MC 95% 구간은 고정된 자료와 가정 아래에서의 계산 오차를 나타낸다. 178슬롯의 교차점과 188/82 집계는 해당 모형과 조건 격자의 결과이며, 실제 서비스의 보편적 기준이나 성공확률로 일반화하기 어렵다. 기존 99조건 수치의 정확 재현 여부는 원 코드, 설정과 시드가 확보되어야 판단할 수 있다.

## 생성형 AI 사용

문헌 탐색, 코드 작성, 재현 검증과 문서 편집에 ChatGPT와 Codex(OpenAI)를 사용했다. 저자가 2026-11-29에 확인한 ChatGPT 모델명은 **GPT-6.1 Sol**이다. 원고 검토 당시의 버전 확인 기록과 이번 확인 사항은 날짜를 구분해 제시했다.

보고서와 그래프의 시각검사는 AI 보조 방식으로 수행했다. `logs/visual_qa.json`의 에이전트 및 모델 검토 기록은 이 검사 과정을 나타내며, 외부 인간 연구자의 독립 심사를 의미하지 않는다.

## 출처

Bastani et al. (2025). *Generative AI without guardrails can harm learning: Evidence from high school mathematics*. [출판 논문](https://doi.org/10.1073/pnas.2422633122), [공개 원자료 저장소](https://github.com/obastani/GenAICanHarmLearning), [저자본 본문과 부록](https://hamsabastani.github.io/education_llm.pdf).
