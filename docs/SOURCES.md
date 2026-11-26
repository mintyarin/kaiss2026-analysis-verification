# 원자료와 분석 사양

확인일은 2026년 11월 27일이다. 실제 다운로드 시각은 `data/source/source_manifest.json`에 UTC와 Asia/Seoul로 기록한다. 공개 패키지에는 이 manifest 사본과 다운로드 코드를 포함하고 원자료와 원 연구 코드는 포함하지 않는다.

## 원 연구

- 출판 논문: Bastani, H., Bastani, O., Sungu, A., Ge, H., Kabakcı, Ö., & Mariman, R. (2025). Generative AI without guardrails can harm learning: Evidence from high school mathematics. *PNAS, 122*(26), e2422633122. https://doi.org/10.1073/pnas.2422633122
- 출판 본문 열람: https://pmc.ncbi.nlm.nih.gov/articles/PMC12232635/ . 식 1, 표 1, GPT Errors vs Student Performance, Data Materials and Software Availability를 직접 확인했다.
- 저자 공식 PDF와 부록: https://hamsabastani.github.io/education_llm.pdf . 총 68쪽. PDF 10쪽 표 1, 34쪽 A.6, 35~39쪽 B.1~B.2, 44~46쪽 C.1의 분석·정오 분류 설명을 대조했다. 저자본은 출판 부록과 구별한다. 저자본 10쪽은 설문 미응답 제외를 서술하지만, 공개 main_analysis.R의 주분석은 `Honors == 0` 뒤 모형별 완전자료 제거만 수행한다. 이번 계산은 공개 코드 사양을 따른다.
- 출판 부록 URL: https://www.pnas.org/doi/suppl/10.1073/pnas.2422633122/suppl_file/pnas.2422633122.sapp.pdf . 직접 다운로드가 HTTP 403을 반환했다. PMC 부록 직접 링크도 PDF 대신 다운로드 challenge HTML을 반환했다. 출판 부록 PDF를 확보했다고 주장하지 않는다.
- 저장소: https://github.com/obastani/GenAICanHarmLearning
- 실제 확인한 전체 커밋: `2f63dae1a01d51453826fe07ef5cf6678e339588`. 기존 로컬 checkout의 HEAD와 원격 `git ls-remote ... HEAD`가 일치했다. 다운로드 스크립트는 GitHub commit API에서도 전체 SHA를 확인한다.

## 파일과 대응 관계

`scripts/fetch_sources.py`는 커밋 고정 raw URL에서 `README.md`, `main_regressions/final_data.csv`, `main_regressions/gpt_answers_full.csv`, `main_regressions/main_analysis.R`, `text_analysis/check_gpt_accuracy.py`를 다운로드하고 파일별 SHA-256을 검사한다. 저자 PDF도 별도 SHA-256으로 고정한다. 기존 clone의 일부 텍스트 파일에는 Windows CRLF 변환이 있어 raw URL 파일과 바이트 해시가 다르다. 새 실행은 다운로드한 원래 바이트를 입력으로 쓴다. GPT 응답 CSV의 바이트는 기존 clone과 같다.

`final_data.csv`의 실제 열 이름은 `Student ID`, `Treatment arm`이다. README의 `Student_ID`, `Treatment_arm` 표기는 실제 CSV 열 이름과 다르다. `Student ID`는 학생 키, `Session`은 반복 세션, `Class`는 무작위 배정 및 표준오차 군집 단위다. `Part2Tot`는 보조 연습, `Part3Tot`는 비보조 시험의 0~1 점수이며 `gpa_prev`는 이전 GPA를 0~1로 정규화한 변수다. `GPTBase`, `GPTTutor`는 처치 표시, `teacher`, `Session`, `Grader`, `Year`는 범주형 보정 변수다. `Year`는 이 자료에서 학년이며 달력 연도나 시계열 고정효과가 아니다.

`gpt_answers_full.csv`의 `problem`은 문항, `0`~`9`는 10회 응답 텍스트, `g0`~`g9`는 같은 위치의 공개 수작업 정오 라벨이다. 값은 `correct`, `logical`, `arithmetic`다. `logical`과 `arithmetic`를 오류로 합치되 원 라벨은 변경하지 않는다. `total_correct`, `logical_errors`, `arithmetic_errors`는 문항별 집계 열이며 셀 라벨과 일치하는지 검사한다. 응답 텍스트와 학생 식별자는 결과 파일에 내보내지 않는다. 기존 응답과 라벨의 재분석이며 새로운 API 호출이나 독립 맹검 재채점이 아니다.

문항 내 조건부 오류율은 같은 문항의 서로 다른 두 응답에 대한 **순서 있는 응답쌍**을 모두 사용한다. 문항별 오류 수를 E, 정답 수를 C라 하면 오류 뒤 오류 분자는 `sum E(E-1)`, 분모는 `sum 9E`; 정답 뒤 오류 분자는 `sum CE`, 분모는 `sum 9C`다. 열 번호에는 시간 정보가 없으므로 조건부 연관성에 시간적 선후나 인과적 재발 해석을 부여하지 않는다.

## 회귀 및 불확실성

원 R 주분석은 `Honors == 0`을 유지하고 `Part2Tot` 또는 `Part3Tot`를 `GPTBase + GPTTutor + gpa_prev + teacher + Session + Grader + Year`에 회귀한다. 마지막 네 변수는 factor다. 비순응 학급·세션 제외와 설문변수 추가는 별도 강건성 분석이며 이번 주회귀에 임의로 적용하지 않는다. 학생-세션 반복은 삭제하지 않고 복합키 중복과 별개로 검사한다. 결측은 결과변수·해당 모형 보정변수·학급의 완전자료만 제외한다. 평균은 우등반 제외 자료에서 결과변수의 비결측 평균을 낸다.

표준오차는 학급별 score 합을 바깥곱한 one-way 군집 sandwich다. 보정 계수는 `G/(G-1) * (N-1)/(N-K)`다. R `sandwich::vcovCL(lm, cluster=~Class)`의 HC1 및 `cadjust=TRUE` 기본값과 대응한다. 일반 관측별 HC1과 다르다. 공식 사양은 https://sandwich.r-forge.r-project.org/reference/vcovCL.html 에서 확인했다. 자체 행렬 계산을 statsmodels `cov_cluster(..., use_correction=True)`와 독립 대조한다.

회귀 CSV의 기본 95% 구간과 검정은 군집수 `G-1` 자유도의 t 기준이다. 원 `stargazer(..., se=...)` 코드의 `p.auto=TRUE` 기본값은 표준정규분포를 사용한다. 따라서 원코드 대응 정규 기준 p·구간도 별도 열로 저장한다. 원본 코드가 t(G-1)를 사용했다고 소급 주장하지 않는다. 근거: 공식 stargazer 5.2.3 매뉴얼 3쪽 `p.auto`, https://cran.r-project.org/web/packages/stargazer/stargazer.pdf . 관측수, 군집수, 모수수, 행렬 rank, 잔차 자유도, 두 보정 인자를 모형별로 저장한다. 출판 표1의 인쇄 계수·표준오차는 계산 결과와 비교하는 검증 기준이며 계산 입력으로 쓰지 않는다.

## 재배포 조건

해당 커밋 저장소에는 명시적 LICENSE가 확인되지 않았다. README는 인용을 요청하고 원논문은 익명 자료의 공개를 안내하지만 이것만으로 새 공개 저장소에 원자료와 원 코드를 재배포할 권리가 명확해지지는 않는다. 출판 논문의 CC BY-NC-ND 4.0 고지를 자료 저장소 전체의 라이선스로 추정하지 않는다. 따라서 다운로드 코드, 고정 버전과 해시, 출처, 식별자 없는 집계 결과만 배포한다. 저자 PDF·원 R코드·원 CSV는 로컬 `data/source`에만 보관한다.
