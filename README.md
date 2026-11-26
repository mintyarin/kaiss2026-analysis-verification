# KAISS 2026 분석 검증과 재현성 패키지

사용자가 지정한 **KAISS2026_수정본_변경추적.docx**의 교육자료 재분석, 수학 모형, 570응답 재생실험을 검증한 코드와 직접 실행 결과다. 원고 원본은 변경하거나 공개하지 않았다.

- 공개 저장소: https://github.com/mintyarin/kaiss2026-analysis-verification
- 원자료: https://github.com/obastani/GenAICanHarmLearning
- 실제 사용한 원자료 커밋: `2f63dae1a01d51453826fe07ef5cf6678e339588`
- 새 실험 명세 커밋: `0a66b000862afd7faebb3f27120d2757447f8e8c`
- 분석일: 2026-11-27 Asia/Seoul. UTC 실행시각은 일부 2026-11-26이다.

## 직접 확인한 결과

우등반 제외 2,899학생-세션(839명·44학급), 회귀 2,848행(825명·44학급), 평균과 주요 회귀계수는 원고 반올림값과 일치했다. 학급 군집 HC1 소표본 보정은 `G/(G-1)*(N-1)/(N-K)`이며 K=35다. 기본 추론은 t(43), 원 R의 stargazer 기본 정규 기준은 별도 열에 저장했다.

수학 모형의 양의 교차점은 1,000응답당 **177.692307692슬롯**이다. A 비제약·B 제약의 혼합구간에서 발생하는 매개변수별 결과다.

정오 라벨은 정답290·논리오류237·산술오류43이다. 원고 원99조건 목록과 원시드·원코드는 확보하지 못했다. 보존된 이전 패키지는 별도로 정의한 NEW99(seed20261125)다. 이번 분석은 **새324후보 격자**이며270조건을 각각3,000회 실행하고54조건을 예산상 불가로 기록했다. 새 결과를 원99조건의 정확 재현으로 부르지 않는다.

| 총예산 | Rand. | Audit | Cost+ | Δ Cost+ − Rand. | 짝지은 MC95 |
|---:|---:|---:|---:|---:|---|
| 120 | 238.840333 | 225.537667 | 257.172333 | +18.332000 | [18.093360,18.570640] |
| 300 | 177.551333 | 128.189667 | 157.478333 | −20.073000 | [−20.441549,−19.704451] |

위 표는 실현값 평균, k1/q.8/h.1/오표기0이다. Audit=e0, Cost+=e1이다. Rand.와 Δ는 e1 조건42/204 내부의 같은 반복에서 얻었다. Audit는 별도 e0 조건36/198이며 조건간 난수는 독립이다. 각 조건 내부의 정책은 응답별 개입uniform과 선택순서 난수를 공유한다. 실현값과 조건부기댓값은 CSV에서 별도 `estimator`로 구분한다.

무작위 이론기댓값은120슬롯238.947368421,300슬롯177.368421053이다. 실험평균이 이 값에 정확히 맞도록 시드를 바꾸지 않았다. 독립 Fraction DP의 감사정책 정확기댓값도 함께 제공한다.

새270유효조건 중 잔존량 평균188개선·82악화다. MC95는187개선·82악화·1개0포함이다. 원고73/26과 직접 대응하지 않는다. 매 반복 새 전역순열의 음성대조(S120/e0)의 Audit−Rand. 실현평균은−.106333, MC95[−.388855,.176188]이다. 명확한 차이를 확인하지 못했고 동등성을 입증하지 않는다.

## 한 번에 실행

Python **3.12.14**와 Git이 필요하다. 아래 python은 이 버전을 가리켜야 하며 먼저 python --version으로 확인한다. 다른 버전이 기본인 경우 3.12.14 실행파일의 전체 경로를 사용한다. 원 실행과 새 가상환경 검증은 Windows x64에서 수행했다. 의존성은 직접·간접 패키지를 모두 고정했다. 다른 OS/BLAS에서는 마지막 부동소수점 자리 차이가 있을 수 있다.

Windows PowerShell:

```powershell
git clone https://github.com/mintyarin/kaiss2026-analysis-verification.git
cd kaiss2026-analysis-verification
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe scripts/run_all.py
```

POSIX용 동등 명령(이번 Windows 세션에서 POSIX 실행은 검증하지 않음):

```bash
git clone https://github.com/mintyarin/kaiss2026-analysis-verification.git
cd kaiss2026-analysis-verification
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/run_all.py
```

단일 실행 명령은 원자료 다운로드와 해시검사→회귀→모형→전체재생→독립DP→810,000행 재검산→25개 테스트→원고 비교표·논문표·그래프·DOCX/Markdown 보고서 생성을 수행한다. 원 실행 전체재생은 약46초였으며 다운로드·환경구축·전체시간은 장비와 네트워크에 따라 다르다. 새 환경 검증의 실제 범위와 결과는 `logs/fresh_validation.json`을 확인한다.

Windows Word가 설치된 경우 보고서 PDF 변환도 다음 명령으로 수행한다. 이 명령은 실제 실행해 전 페이지 렌더를 검사했다. Word는 분석 코드의 수치 재현에 필요하지 않다.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/render_report.ps1
```

## 산출물

| 경로 | 내용 |
|---|---|
| `scripts/` | 다운로드, 회귀, 모형, 재생, 독립검산, 보고서, 패키징 전체 코드 |
| `requirements.txt` | 고정한 모든 Python 패키지 버전 |
| `config/` | 실행 전324후보 조건 목록·유효성·시드·3000반복 |
| `tests/` | 경계·예산·비복원·누출·원래 라벨 개입·순열·평균/분산 검증 |
| `docs/source_manifest.json` | 실제 다운로드 경로·출처URL·커밋·시각·SHA-256 |
| `docs/VERIFICATION_REPORT.md` | 검증 보고서 편집가능 텍스트 |
| `docs/2026-11-27_KAISS2026_분석검증보고서_v01.docx` | 편집가능 보고서 |
| `docs/2026-11-27_KAISS2026_분석검증보고서_v01.pdf` | 렌더·시각검사를 마친 배포본 |
| `docs/MANUSCRIPT_REVISIONS.md` | 원고에서 반드시 고쳐야 할 문장과 수치 |
| `docs/REPLAY_DESIGN.md` | 감사비용·동률·정보사용·난수·추정방식 사양 |
| `docs/ORIGINAL_DESIGN_SEARCH.md` | 기존코드 탐색과 NEW99 구분·원본해시 |
| `results/regression/` | 표본감사, 평균, 전체계수·SE·CI·N·G·K·df, 공분산 대조 |
| `results/replay/` | 조건별 평균·SD·MCSE·MC95, paired차이,810000반복, 음성대조3000반복 |
| `results/independent/` | 기본4조건 Fraction DP 정확기댓값과 MC편차 |
| `results/tables/` | 대표표·회귀표·원고비교39행 CSV |
| `results/replay_verification.json` | 전체 저장반복의 독립 재집계 검사 |
| `figures/` | 논문용 그래프 PNG/SVG/PDF |
| `logs/` | 실제 명령·시각·종료코드·stdout/stderr·환경·재실행 증거 |
| `manifests/` | 배포파일과 핵심 수치파일 SHA-256 |

수치파일 동일성 검증:

```powershell
.\.venv\Scripts\python.exe scripts/verify_results.py --hash-root results --compare-hashes manifests/numerical_sha256.json --output logs/numerical_hash_check.json
```

JSON까지 포함한 모든 핵심 결과의 동일성 검증:

```powershell
.\.venv\Scripts\python.exe scripts/compare_core_results.py --reference manifests/all_core_sha256.json --output logs/core_hash_check.json
```

실제 공개 원격 커밋 `6918536f1c86cb934cb5444f01e3343ee989b89e`를 새 디렉터리에 clone하고 Python3.12.14 새 가상환경에서 원자료를 다시 내려받아 **전체 분석과25개 테스트를 재실행했다**. 270조건×3000반복 및 음성대조3000회가 모두 끝났으며 CSV/GZ21개와 JSON10개, 총31개 핵심 결과의 SHA-256이 전부 일치했다. `logs/fresh_validation.json`, `logs/fresh_core_comparison.json`, `logs/fresh_run/`에 실제 증거가 있다. 그 이후 커밋은 이 검증 증거·해시검사 도구·배포 파일 목록을 추가한다. 분석식·조건·시드·분석 소스와 수치 결과는 변경하지 않았다. 같은 Windows 컴퓨터의 별도 가상환경 검증이며 외부 연구실/다른 OS 검증은 아니다.

## 자료 권리와 해석 한계

원 저장소 해당 커밋에 명시적 LICENSE가 없었다. 이 공개 패키지는 원 CSV·원 R코드·저자PDF를 재배포하지 않는다. 다운로드 코드는 원 출처에서 고정 바이트를 받는다. 학생 식별자·응답텍스트·사용자 원고원본·연락처·인증정보도 포함하지 않는다. 제3자 자료의 권리는 원 권리자에게 남는다.

원 출판본문과 표1을 확인했고, 출판 부록 PDF의403/challenge 때문에 저자 공식68쪽 본문·부록을 대조했다. 출판 부록 그 자체를 확보한 것으로 표현하지 않는다. 자세한 출처·열 대응·결측·통계사양은 `docs/SOURCES.md`에 있다.

이 분석은 공개 수작업 정오라벨의 재사용이다. 새 GPT 호출이나 독립 맹검 재채점이 아니다. q,h는 현장효과 추정치가 아닌 고정 가정이다. MC95는 고정자료와 가정에서의 계산오차이며 현장 인과효과의 신뢰구간이 아니다. 178슬롯·188/82조건을 보편적 기준이나 현실 성공확률로 해석하지 않는다. 원99코드·설정·원시드가 제공되어야 과거 수치의 정확재현 여부를 판단할 수 있다.

## 출처

Bastani et al. (2025), *Generative AI without guardrails can harm learning: Evidence from high school mathematics*. https://doi.org/10.1073/pnas.2422633122 . 공개 원자료 저장소와 저자본 부록: https://github.com/obastani/GenAICanHarmLearning , https://hamsabastani.github.io/education_llm.pdf .
