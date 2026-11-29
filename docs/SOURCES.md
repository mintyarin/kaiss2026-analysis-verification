# 원자료와 분석 사양

자료 확인일은 2026년 11월 27일이다. 파일별 다운로드 시각은 `data/source/source_manifest.json`에 UTC와 Asia/Seoul 기준으로 기록되어 있다. 공개 패키지는 출처 명세 사본과 다운로드 코드, 파생 결과로 구성되며 원자료와 원 연구 코드는 원 출처에서 내려받는다.

## 원 연구

- 출판 논문: Bastani, H., Bastani, O., Sungu, A., Ge, H., Kabakcı, Ö., & Mariman, R. (2025). Generative AI without guardrails can harm learning: Evidence from high school mathematics. *PNAS, 122*(26), e2422633122. https://doi.org/10.1073/pnas.2422633122
- 출판 본문: https://pmc.ncbi.nlm.nih.gov/articles/PMC12232635/ . 식 1, 표 1, GPT Errors vs Student Performance, Data Materials and Software Availability를 확인했다.
- 저자 공식 PDF와 부록: https://hamsabastani.github.io/education_llm.pdf . 총 68쪽이며, PDF 10쪽 표 1, 34쪽 A.6, 35~39쪽 B.1~B.2, 44~46쪽 C.1의 분석과 정오 분류 설명을 대조했다. 이 파일은 출판 부록과 구분되는 저자본이다. 저자본 10쪽에는 설문 미응답 제외가 서술되어 있으나, 공개 `main_analysis.R`의 주분석은 `Honors == 0` 적용 후 모형별 완전자료 처리만 수행한다. 이번 계산은 공개 코드의 사양을 따른다.
- 출판 부록 URL: https://www.pnas.org/doi/suppl/10.1073/pnas.2422633122/suppl_file/pnas.2422633122.sapp.pdf . 다운로드 요청에 HTTP 403이 반환되었고, PMC 부록 링크도 PDF 대신 다운로드 확인용 challenge HTML을 반환했다. 따라서 부록 대조에는 위 저자본을 사용했으며, 출판 부록 PDF 자체는 확보하지 못했다.
- 저장소: https://github.com/obastani/GenAICanHarmLearning
- 원자료 기준 커밋: `2f63dae1a01d51453826fe07ef5cf6678e339588`. 로컬 checkout의 HEAD와 원격 `git ls-remote ... HEAD`가 일치했으며, 다운로드 스크립트는 GitHub commit API에서도 전체 SHA를 확인한다.

## 파일과 대응 관계

`scripts/fetch_sources.py`는 커밋을 고정한 raw URL에서 `README.md`, `main_regressions/final_data.csv`, `main_regressions/gpt_answers_full.csv`, `main_regressions/main_analysis.R`, `text_analysis/check_gpt_accuracy.py`를 다운로드하고 파일별 SHA-256을 검사한다. 저자 PDF도 별도 SHA-256으로 고정한다. 기존 clone의 일부 텍스트 파일은 Windows CRLF 변환으로 raw URL 파일과 바이트 해시가 달랐다. 분석 입력은 raw URL에서 다운로드한 바이트를 기준으로 하며, GPT 응답 CSV는 기존 clone과도 바이트가 일치했다.

`final_data.csv`의 열 이름은 `Student ID`, `Treatment arm`이며, 원 저장소 README의 `Student_ID`, `Treatment_arm` 표기와 차이가 있다. `Student ID`는 학생 키, `Session`은 반복 세션, `Class`는 무작위 배정과 표준오차의 군집 단위다. `Part2Tot`는 보조 연습, `Part3Tot`는 비보조 시험의 0~1 점수이며, `gpa_prev`는 이전 GPA를 0~1로 정규화한 변수다. `GPTBase`, `GPTTutor`는 처치 표시이고, `teacher`, `Session`, `Grader`, `Year`는 범주형 보정 변수다. 이 자료의 `Year`는 학년을 나타낸다.

`gpt_answers_full.csv`의 `problem`은 문항, `0`~`9`는 10회 응답 텍스트, `g0`~`g9`는 같은 위치의 공개 수작업 정오 라벨이다. 라벨 값은 `correct`, `logical`, `arithmetic`이며, 원 라벨을 보존한 상태에서 `logical`과 `arithmetic`을 오류로 통합한다. `total_correct`, `logical_errors`, `arithmetic_errors`는 문항별 집계 열이며 셀 라벨과 일치하는지 검사한다. 공개 결과에는 응답 텍스트와 학생 식별자가 포함되지 않는다. 분석 범위는 기존 응답과 라벨의 재분석이며, 새로운 API 호출과 독립 맹검 재채점은 포함하지 않는다.

문항 내 조건부 오류율은 같은 문항의 서로 다른 두 응답에 대한 **순서 있는 응답쌍**을 모두 사용한다. 문항별 오류 수를 E, 정답 수를 C라 하면 오류를 조건으로 한 오류율의 분자는 `sum E(E-1)`, 분모는 `sum 9E`이며, 정답을 조건으로 한 오류율의 분자는 `sum CE`, 분모는 `sum 9C`다. 열 번호에는 시간 정보가 없으므로 이 통계량은 시간적 선후나 인과적 재발이 아닌 조건부 연관성을 나타낸다.

## 회귀 및 불확실성

원 R 주분석은 `Honors == 0`을 유지하고 `Part2Tot` 또는 `Part3Tot`를 `GPTBase + GPTTutor + gpa_prev + teacher + Session + Grader + Year`에 회귀한다. 마지막 네 변수는 factor다. 비순응 학급과 세션 제외, 설문변수 추가는 원 코드의 별도 강건성 분석에 해당하며 이번 주회귀에는 적용하지 않았다. 학생-세션 반복관측은 유지하고 복합키 중복과 구분하여 검사한다. 회귀 표본은 결과변수, 해당 모형의 보정변수와 학급이 모두 관측된 완전사례로 구성한다. 집단별 평균은 우등반을 제외한 자료에서 결과변수가 관측된 행으로 계산한다.

표준오차는 학급별 score 합의 바깥곱으로 계산한 one-way 군집 sandwich를 사용한다. 보정 계수는 `G/(G-1) * (N-1)/(N-K)`이며, R `sandwich::vcovCL(lm, cluster=~Class)`의 HC1과 `cadjust=TRUE` 기본값에 대응한다. 이는 관측별 HC1과 구분되는 군집 보정이다. 공식 사양은 https://sandwich.r-forge.r-project.org/reference/vcovCL.html 에서 확인했다. 자체 행렬 계산은 statsmodels의 `cov_cluster(..., use_correction=True)` 결과와 대조한다.

회귀 CSV의 기본 95% 구간과 검정에는 군집 수 `G-1` 자유도의 t 기준을 사용한다. 원 `stargazer(..., se=...)` 코드의 `p.auto=TRUE` 기본값은 표준정규분포이므로, 원 코드에 대응하는 정규 기준 p값과 구간도 별도 열에 저장한다. t(G-1) 기준은 이번 재분석의 추론 사양이다. 원 코드의 근거는 공식 stargazer 5.2.3 매뉴얼 3쪽의 `p.auto` 설명이다: https://cran.r-project.org/web/packages/stargazer/stargazer.pdf . 관측 수, 군집 수, 모수 수, 행렬 rank, 잔차 자유도와 두 보정 인자를 모형별로 저장한다. 출판 표 1의 인쇄 계수와 표준오차는 계산 결과를 비교하는 검증 기준으로 사용한다.

## 재배포 조건

해당 커밋의 저장소에서는 명시적 LICENSE가 확인되지 않았다. README의 인용 요청, 원논문의 익명 자료 공개 안내와 출판 논문의 CC BY-NC-ND 4.0 고지만으로 자료 저장소 전체의 재배포 조건을 확정하기는 어렵다. 이 저장소의 배포 범위는 다운로드 코드, 고정 버전과 해시, 출처, 식별자 없는 집계 결과로 한정한다. 저자 PDF, 원 R 코드와 원 CSV는 로컬 `data/source`에만 보관한다.
