"""Create manuscript comparisons, publication figures, and an editable Korean report."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import shutil
import numpy as np
import pandas as pd
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
REPO = 'https://github.com/mintyarin/kaiss2026-analysis-verification'
DOCNAME = '2026-11-29_KAISS2026_분석검증보고서_v02'


def readj(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8'))


def main(report_only=False):
    out = ROOT/'results/tables'
    out.mkdir(parents=True, exist_ok=True)
    docs = ROOT/'docs'
    figdir = ROOT/'figures'
    figdir.mkdir(exist_ok=True)
    means = pd.read_csv(ROOT/'results/regression/descriptive_by_arm.csv')
    reg = pd.read_csv(ROOT/'results/regression/regression_coefficients.csv')
    audit = readj('results/regression/data_audit.json')
    models = readj('results/regression/models.json')
    labels = readj('results/regression/gpt_label_audit.json')
    summary = pd.read_csv(ROOT/'results/replay/replay_summary.csv')
    diffs = pd.read_csv(ROOT/'results/replay/replay_paired_differences.csv')
    negative = pd.read_csv(ROOT/'results/replay/negative_control_paired.csv')
    counts = pd.read_csv(ROOT/'results/replay/sensitivity_counts.csv')
    exact = pd.read_csv(ROOT/'results/independent/baseline_exact_expectations.csv')
    msummary = readj('results/model/model_summary.json')
    if (ROOT/'data/source/source_manifest.json').exists():
        shutil.copyfile(ROOT/'data/source/source_manifest.json', docs/'source_manifest.json')
    def row(s, e, policy, estimator='realized'):
        mask = (summary.S==s)&(summary.k==1)&(summary.q==.8)&(summary.h==.1)&(summary.mislabel==0)&(summary.e==e)&(summary.policy==policy)&(summary.estimator==estimator)
        return summary.loc[mask].iloc[0]
    def delta(s, e, estimator='realized'):
        return diffs[(diffs.S==s)&(diffs.k==1)&(diffs.q==.8)&(diffs.h==.1)&(diffs.mislabel==0)&(diffs.e==e)&(diffs.estimator==estimator)].iloc[0]
    baseline = []
    for estimator in ['realized','conditional']:
        for s in [120,300]:
            r, a, c, d = row(s,1,'rand',estimator),row(s,0,'audit',estimator),row(s,1,'audit',estimator),delta(s,1,estimator)
            baseline.append(dict(S=s,estimator=estimator,Rand=r['mean'],Audit=a['mean'],Cost_plus=c['mean'],Delta_Cost_minus_Rand=d['mean'],Delta_mcse=d.mcse,Delta_mc95_low=d.mc95_low,Delta_mc95_high=d.mc95_high,Rand_condition_id=int(r.condition_id),Audit_condition_id=int(a.condition_id),Cost_condition_id=int(c.condition_id),Cost_unique_reviews=int(c.unique_interventions),Cost_extra_cost=c.audit_extra_cost))
    base = pd.DataFrame(baseline)
    if not report_only:
        base.to_csv(out/'baseline_table.csv',index=False,float_format='%.12g')
    regkey = reg[reg.term.isin(['GPTBase','GPTTutor'])].copy()
    if not report_only:
        regkey.to_csv(out/'regression_key_terms.csv',index=False,float_format='%.15g')
        means.to_csv(out/'group_means.csv',index=False,float_format='%.15g')

    # Preserve the dated 2026-11-27 comparison ledger, including its version notes.
    comparison = []
    def add(location, claim, original, calculated, status, cause, revision):
        diff = float(calculated)-float(original) if isinstance(original,(int,float)) and isinstance(calculated,(int,float,np.number)) else ''
        comparison.append(dict(location=location,claim=claim,manuscript_value=original,new_value=calculated,difference_new_minus_manuscript=diff,status=status,cause=cause,required_revision=revision))
    reproduced='원자료 및 원 사양으로 재현됨'
    mathstatus='수학적으로 검증됨'
    newstatus='새로 명세한 설계로 재실험됨'
    unknown='원 설계 미확보로 정확 재현 여부 판단 불가'
    add('p1 3.1','학생-세션',2899,audit['non_honors_rows'],reproduced,'Honors==0','유지; 고유 학생839명 병기')
    add('p1 3.1','학급',44,audit['non_honors_classes'],reproduced,'Class 고유값','유지')
    add('p1 3.1','회귀 완전자료',2848,audit['complete_both_outcomes_rows'],reproduced,'GPA50/채점자1 결측제외','유지; 일반적 중복행과 반복관측 구분')
    for i, arm in enumerate(['Control','GPT Base','GPT Tutor']):
        for field, claimed, label in [('practice_mean_percent',[28.38,47.37,66.90],'연습'),('exam_mean_percent',[32.14,28.69,31.52],'시험')]:
            add('p1 요약 3.1',f'{arm} {label} 평균 %',claimed[i],float(means.iloc[i][field]),reproduced,'소수 둘째 자리 반올림 일치','유지')
    for outcome, term, old in [('Part2Tot','GPTBase',.137),('Part2Tot','GPTTutor',.361),('Part3Tot','GPTBase',-.054),('Part3Tot','GPTTutor',-.004)]:
        value=reg[(reg.outcome==outcome)&(reg.term==term)].iloc[0].estimate
        add('p1 3.1',f'{outcome} {term} 계수',old,float(value),reproduced,'소수 셋째 자리 반올림 일치','군집 HC1 보정식과 추론 자유도 구분')
    add('p1-2 3.3','양의 교차점 슬롯/1000',178,msummary['positive_crossover_slots_per_1000'],mathstatus,'A 비제약/B제약의 혼합구간','177.6923; 보편적 임계값 아님')
    add('p2 3.3','총 응답',570,labels['total_responses'],reproduced,'57문항*10회','유지')
    add('p2 3.3','오류',280,labels['errors'],reproduced,'logical237+arithmetic43','유지; 새 채점 아님')
    for claim,old,key in [('오류 조건부 오류 %',72.46,'error_given_error'),('정답 조건부 오류 %',26.59,'error_given_correct')]:
        add('p2 3.3',claim,old,100*labels[key],reproduced,'같은 문항 서로 다른 응답의 순서쌍','선행 응답 표현 삭제; 시간·인과 해석 금지')
    originals={120:(238.70,225.57,257.14),300:(177.1,127.9,157.3)}
    for s in [120,300]:
        b=base[(base.S==s)&(base.estimator=='realized')].iloc[0]
        for key,old in zip(['Rand','Audit','Cost_plus'],originals[s]):
            location = 'p2 3.3 및 표1' if s==120 and key=='Rand' else ('p1 요약 p2 3.3 표1 p3 Abstract' if s==120 else 'p2 표1')
            add(location,f'{s}슬롯 {key}',old,float(b[key]),newstatus,'새324 정책/난수; 원99 코드와 시드 미확보',f'새 설계 실현평균 {b[key]:.3f}로 교체; 원 재현 주장 금지')
        add('p2 표1',f'{s}슬롯 Δ Cost+ - Rand',18.4 if s==120 else -19.8,float(b.Delta_Cost_minus_Rand),newstatus,'새324 같은 조건/반복의 짝지은 차이','새 Δ 점추정으로 교체')
        oldci='18.25~18.62' if s==120 else '-20.17~-19.42'
        add('p2 표1 주석',f'{s}슬롯 Cost+ - Rand MC95',oldci,f'{b.Delta_mc95_low:.6f}~{b.Delta_mc95_high:.6f}',newstatus,'짝지은 동일반복 차이; 원 난수공유 사양 미확보','새 MC 구간과 paired MCSE 보고')
        theory=280-.8*s*280/570+.1*s*290/570
        add('p2 표1 출처주',f'{s}슬롯 무작위 이론기댓값',238.95 if s==120 else 177.37,theory,mathstatus,'균등 비복원 검토; 원래 정오에만 개입','유지; MC 실현평균과 구별')
        for estimator, original_mcse in [('realized',.107 if s==120 else .148),('conditional',.080 if s==120 else .098)]:
            r=row(s,1,'rand',estimator)
            add('p2 표1 출처주',f'{s}슬롯 {estimator} 이론 MCSE',original_mcse,float(r.theory_mcse),mathstatus,'유한모집단 보정 및 베르누이 개입 분산/3000','반올림 일치; 실현·조건부 구분 유지')
    cc=counts[counts.estimator=='realized'].iloc[0]
    add('p2 3.3','73/26 조건 개선/악화','73/26',f'{int(cc.mean_improvement)}/{int(cc.mean_worsening)} (270유효;54불가)',unknown,'원99 전체목록 미확보; 새324와 직접 대응 불가','원73/26 삭제; 새324 중188/82로 명시')
    nr=negative[negative.estimator=='realized'].iloc[0]
    add('p2 3.3','음성대조 Audit - Rand 평균',-.02,float(nr['mean']),newstatus,'매 반복 새 전역순열; 원 순열 사양 미확보',f'{nr["mean"]:.6f}; 정책 동등성 입증 아님')
    add('p2 3.3','음성대조 MC95','-.25~.22',f'{nr.mc95_low:.6f}~{nr.mc95_high:.6f}',newstatus,'실현값 paired MC95','0포함; 명확한 차이 확인되지 않음')
    add('p1 3.1','점수 결측 없음','점수 결측0',0,reproduced,'결과변수0; 공변량 결측51 있음','점수와 보정변수 결측 구별')
    add('p2 생성형 AI 고지','GPT-6.2 사용','GPT-6.2','확인 불가',unknown,'현재 세션에서 해당 모델 버전 확인 근거 없음','검증 가능한 제품·도구와 수행일만 기재')
    comp=pd.DataFrame(comparison)
    if not report_only:
        comp.to_csv(out/'manuscript_comparison.csv',index=False,encoding='utf-8-sig')

    if not report_only:
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        fig, axes=plt.subplots(1,2,figsize=(9.5,4.1),constrained_layout=True)
        for ax,s in zip(axes,[120,300]):
            b=base[(base.S==s)&(base.estimator=='realized')].iloc[0]
            vals=[b.Rand,b.Audit,b.Cost_plus]
            errs=[row(s,1,'rand').mcse*1.96,row(s,0,'audit').mcse*1.96,row(s,1,'audit').mcse*1.96]
            ax.bar(['Rand.','Audit','Cost+'],vals,yerr=errs,color=['#748396','#287b8e','#c17639'],capsize=4)
            for x,v in enumerate(vals):ax.text(x,v+5,f'{v:.3f}',ha='center',fontsize=10)
            ax.set(title=f'{s} total budget slots',ylim=(0,300),ylabel='Residual error equivalents out of 570')
            ax.grid(axis='y',alpha=.18)
        fig.suptitle('New 324-condition design: baseline realized outcomes')
        fig.supxlabel('Error bars: 95% Monte Carlo intervals under fixed data and assumptions',fontsize=8)
        for ext in ['png','svg','pdf']:fig.savefig(figdir/f'replay_baseline.{ext}',dpi=180)
        plt.close(fig)
        fig,ax=plt.subplots(figsize=(9.3,4.3),constrained_layout=True)
        for s,col in [(120,'#287b8e'),(300,'#c17639')]:
            part=diffs[(diffs.S==s)&(diffs.estimator=='conditional')].sort_values('mean')
            x=np.linspace(0,1,len(part))
            ax.plot(x,part['mean'],color=col,label=f'S={s} ({len(part)} feasible conditions)')
            ax.fill_between(x,part.mc95_low,part.mc95_high,color=col,alpha=.18)
        ax.axhline(0,color='#444444',ls='--',lw=1)
        ax.set(xlabel='Within-budget rank of each condition (ordered by mean difference)',ylabel='Audit - Rand. conditional expected residual errors',title='Sensitivity across every feasible condition; lower is better')
        ax.legend(frameon=False);ax.grid(alpha=.15)
        for ext in ['png','svg','pdf']:fig.savefig(figdir/f'replay_sensitivity.{ext}',dpi=180)
        plt.close(fig)

    # One content model drives the editable DOCX and searchable Markdown report.
    document=Document()
    section=document.sections[0]
    section.page_width=Cm(21);section.page_height=Cm(29.7)
    section.top_margin=Cm(1.8);section.bottom_margin=Cm(1.8)
    section.left_margin=Cm(1.9);section.right_margin=Cm(1.9)
    for sty in ['Normal','Title','Subtitle','Heading 1','Heading 2','Caption']:
        style=document.styles[sty]
        style.font.name='맑은 고딕'
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'맑은 고딕')
    document.styles['Normal'].font.size=Pt(9.5)
    document.styles['Normal'].paragraph_format.space_after=Pt(6)
    document.styles['Normal'].paragraph_format.line_spacing=1.15
    document.styles['Title'].font.size=Pt(23)
    for border in document.styles['Title'].element.findall('.//' + qn('w:pBdr')):
        border.getparent().remove(border)
    document.styles['Heading 1'].font.size=Pt(16)
    document.styles['Heading 1'].font.color.rgb=RGBColor.from_string('214B60')
    document.core_properties.author='KAISS analysis verification'
    document.core_properties.title='KAISS 2026 논문 분석 검증'
    md=[]
    next_page=False
    def heading(text,level=1):
        nonlocal next_page
        p=document.add_heading(text,level)
        if next_page:
            p.paragraph_format.page_break_before=True
            next_page=False
        md.extend(['#'*level+' '+text,''])
    def para(text):
        text=text.replace('·', ', ')
        document.add_paragraph(text);md.extend([text,''])
    def table(headers,rows):
        t=document.add_table(rows=1,cols=len(headers));t.style='Light Shading Accent 1'
        for c,v in zip(t.rows[0].cells,headers):c.text=str(v)
        trpr=t.rows[0]._tr.get_or_add_trPr(); repeat=OxmlElement('w:tblHeader');trpr.append(repeat)
        for r in rows:
            cells=t.add_row().cells
            for c,v in zip(cells,r):
                c.text=str(v)
                for p in c.paragraphs:
                    p.paragraph_format.space_after=Pt(3)
                    for run in p.runs:run.font.size=Pt(8.2)
        md.append('| '+' | '.join(headers)+' |');md.append('| '+' | '.join(['---']*len(headers))+' |')
        md.extend('| '+' | '.join(str(v).replace('|','/') for v in r)+' |' for r in rows);md.append('')
    def picture(name,width=16.5):
        document.add_picture(str(figdir/name),width=Cm(width));md.extend([f'![{name}](../figures/{name})',''])
    def page():
        nonlocal next_page
        next_page=True

    document.add_heading('KAISS 2026 논문 분석 검증',0)
    md.extend(['# KAISS 2026 논문 분석 검증',''])
    para('분석일 2026년 11월 27일  |  문서 개정일 2026년 11월 29일  |  검증보고서 v02  |  Asia/Seoul')
    heading('검증 결과')
    para('교육자료의 평균과 회귀계수, 570응답의 공개 라벨 집계를 원자료로 재현했다. 교정용량 모형의 양의 교차점은 1,000건당 177.6923077슬롯이다. 재생실험은 기존 원고의 99조건 명세와 시드가 확보되지 않아, 별도로 정의한 324개 후보 중 실행 가능한 270개 조건을 각각 3,000회 분석했다.')
    para('검토 대상은 2026년 11월 27일의 KAISS2026_수정본_변경추적.docx이다. 변경 추적의 삽입을 반영하고 삭제를 제외한 본문을 사용했으며, Word 16.0에서 PDF로 저장한 원고는 3쪽이다. 이 보고서는 당시 분석의 방법과 결과를 정리한 문서로, v02에서는 설명 문장과 도구 사용 기록을 개정했다.')
    para('대상 SHA-256: c637bf8668607ec8d330100834bf4e0f6fc433b824d41fed0131f574a449a76f')
    table(['총예산','Rand.','Audit','Cost+','Δ Cost+ − Rand.','짝지은 MC95'],[[int(b.S),f'{b.Rand:.3f}',f'{b.Audit:.3f}',f'{b.Cost_plus:.3f}',f'{b.Delta_Cost_minus_Rand:+.3f}',f'[{b.Delta_mc95_low:.3f}, {b.Delta_mc95_high:.3f}]'] for b in base[base.estimator=='realized'].itertuples()])
    para('표는 베르누이 개입 실현값의 평균이다. Rand.는 무작위 검토이며 Cost+와 같은 조건 ID 42/204에 해당한다. Audit는 e=0인 별도 조건 ID 36/198의 결과다. Δ는 e=1 조건의 같은 반복에서 Cost+−Rand.로 계산했다. 조건 간 난수는 독립이고, 같은 조건의 정책은 선택 순서와 응답별 개입 난수를 공유한다.')
    para('Audit는 추가비용 e=0, Cost+는 e=1인 감사 기반 검토다. q=0.8, h=0.1, 문항당 감사 1개, 오표기율 0인 조건을 사용했다. Cost+의 고유 개입 수는 120슬롯에서 63개, 300슬롯에서 243개이며, 추가 감사비용은 각각 57슬롯이다.')
    para('공개 저장소는 '+REPO+' 이다. 분석 코드와 식별자가 없는 집계 및 반복별 성과를 제공한다. 원자료, 원 연구 코드와 저자 PDF는 원 출처에서 내려받도록 구성했으며, 학생별 행과 응답 텍스트, 원고 원본은 공개 파일에서 제외했다.')
    page()
    heading('원자료와 교육자료 재현')
    para('원자료는 obastani/GenAICanHarmLearning의 커밋 2f63dae1a01d51453826fe07ef5cf6678e339588을 사용했다. GitHub commit API와 원격 HEAD를 대조한 뒤 해당 커밋의 raw URL에서 파일을 내려받았다. 파일별 경로, URL, UTC와 한국 시각, SHA-256은 docs/source_manifest.json에 기록했다. Windows checkout의 개행 변환에 따른 해시 차이를 피하기 위해 raw 다운로드 바이트를 기준으로 삼았다.')
    table(['단계','학생-세션 행','고유 학생','학급'],[['전체',3255,943,50],['우등반356행 제외',2899,839,44],['GPA50/채점자1 결측 제외',2848,825,44]])
    para('학생×세션 복합키 중복과 전체 행 중복은 모두 0이다. 학생당 1~4회의 세션 관측은 반복 측정에 해당한다. 결과 점수의 결측은 없고 공변량 결측은 51행이다. 회귀에는 원 R 주분석과 같은 Honors==0 조건 및 모형별 완전사례 처리를 적용했다.')
    table(['집단','연습 평균 %','비보조 시험 평균 %','행 수'],[[r.arm,f'{r.practice_mean_percent:.6f}',f'{r.exam_mean_percent:.6f}',r.N_student_sessions] for r in means.itertuples()])
    para('결과변수와 이전 GPA는 0~1 척도다. 회귀식은 Outcome ~ GPTBase + GPTTutor + gpa_prev + factor(teacher) + factor(Session) + factor(Grader) + factor(Year)이다. Year는 학년을 뜻한다. 설문 미응답과 비순응 학급을 추가로 제외하는 민감도 사양은 이 주분석에 포함하지 않았다.')
    table(['결과','처치','계수','학급 군집 SE','t(43) 95% 구간'],[[r.outcome,r.term,f'{r.estimate:.6f}',f'{r.cluster_se_HC1:.6f}',f'[{r.ci95_low_t_cluster:.6f}, {r.ci95_high_t_cluster:.6f}]'] for r in regkey.itertuples()])
    para('N=2,848, G=44, K=35, rank=35이며 잔차 자유도는 2,813이다. 학급별 score 합의 외적으로 계산한 군집 sandwich 공분산에 HC1 소표본 보정인자 G/(G−1)×(N−1)/(N−K)=1.0356236411을 곱했다. 이는 관측 단위 HC1과 구분된다. statsmodels 군집 공분산과의 최대 절대차는 연습 2.14e−15, 시험 1.09e−15였다.')
    para('이 재분석의 기본 구간과 검정에는 군집 t(43)을 사용했다. 원 R 코드의 stargazer(se=...)는 기본값 p.auto=TRUE에서 표준정규 p값을 계산하므로, 이에 대응하는 정규 기준 p값과 구간을 CSV에 별도 저장했다. 출판 표 1의 GPA 포함 6개 계수와 표준오차는 소수 셋째 자리에서 일치했다.')
    page()
    heading('교정용량 모형 독립 검산')
    para('a=pd+(1−p)f 는 전체 응답 중 경보의 비율이다. 경보에서 균등하게 m=min(1,c/a)만 검토한다. 원래 오류 중 구제되는 비율은 mqpd, 원래 정답 중 피해로 전환되는 비율은 mh(1−p)f이므로 L=p−mqpd+mh(1−p)f이다. a=0은 관례적으로 m=1로 정의하지만 두 개입항은0이므로 L=p이다.')
    para('a>0,c=0이면 L=p이다. q=h=0이면 검토량과 무관하게 L=p이다. c≥a이면 L=p−qpd+h(1−p)f이다. c<a일 때 P=pd/a로 두면 L=p−c[(q+h)P−h]이다. 두 정책 모두 제약받고 p,q,h,c가 같으며 c>0,q+h>0이면 정밀도P가 높은 정책이 유리하다.')
    picture('model_policy_crossover.png')
    para('p=.1,q=.8,h=.1에서 A(d=.6,f=.02)는 a=.078,P=10/13,L의 제약구간 기울기=−77/130, 모든 경보 검토 시 L=.0538이다. B(d=.9,f=.15)는 a=.225,P=.4, 기울기=−.26, 모든 경보 검토 시 L=.0415이다. A의 정밀도는 더 높지만 충분한 예산에서는 B의 높은 탐지가 유리해진다.')
    para('양의 교차점은 c*=(.1−.0538)/.26=231/1300=.177692307692이다. c=0에서도 두 정책의 결과는 같다. 0<c<.078에서는 두 정책 모두 용량 제약을 받으며 A가 우세하다. .078<c<.225에서는 A가 모든 경보를 검토하고 B는 제약을 받으며, 양의 교차점은 이 구간에 있다. c≥.225에서는 두 정책 모두 제약을 받지 않고 B가 우세하다. 정수 단위로는 177슬롯에서 A, 178슬롯에서 B가 우세하다.')
    para('확률 경계와 내부값의 1,458개 조합, 정밀도 환원 684개 경우 및 작은 유한집단의 검토 부분집합 전수열거로 식을 검사했다. 모형은 동일한 피해 단위, 고정 q와 h, 응답당 최대 1회 개입을 가정한다. 178슬롯이라는 정수 교차점은 이 매개변수 설정에 해당한다.')
    page()
    heading('570응답과 새 재생실험 사양')
    para('57문항마다 응답 10개가 있고 라벨 결측은 없다. 공개 수작업 라벨 correct 290개, logical 237개, arithmetic 43개를 사용했다. 분석 범위는 공개 응답과 라벨의 재집계이며, 새로운 응답 생성과 독립 맹검 재채점은 포함하지 않았다.')
    para('문항 내 오류 조건부 오류율은 1,826/2,520=72.46031746%, 정답 조건부 오류율은 694/2,610=26.59003831%다. 같은 문항의 서로 다른 응답으로 구성한 57×10×9=5,130개의 순서쌍을 사용했다. 이 순서쌍은 시간적 선후를 나타내지 않는다.')
    para('2026-11-25 패키지에는 시드 20261125의 NEW99 코드, 명세, 결과와 로그가 보존되어 있다. NEW99는 기존 원고의 99조건과 별도로 정의한 실험이다. 동률 문항의 모든 미감사 응답을 함께 섞는 NEW99와 달리, 이번 설계는 동률 문항 순서를 무작위화한 뒤 한 문항의 응답을 검토하고 다음 문항으로 이동한다. 이는 새 설계에 따른 정책 차이다. k=1 기본 조건의 기댓값은 같지만 분산의 동치는 검증 범위에 포함하지 않았다.')
    para('전수격자는 S={120,300}, k={1,2}, q={.5,.8,1}, h={0,.1,.2}, e={0,.5,1}, 오표기율={0,.1,.2}로 구성했다. 결과 확인 전에 Git 커밋 0a66b000862afd7faebb3f27120d2757447f8e8c에 기록한 실행 명세이며 외부 사전등록은 아니다. 324개 후보 중 270개가 실행 가능하고 54개는 예산을 초과한다. 조건당 3,000회로 총 810,000회를 실행했으며, 별도로 음성대조 3,000회를 수행했다.')
    para('각 문항에서 k개 응답을 비복원 감사한다. 감사 응답은 기본 1슬롯과 추가비용 e를 사용하며, 실제 정오에 따라 q 또는 h의 개입을 한 번 받는다. 총 감사비용 57k(1+e)가 S를 초과하면 실행 불가로 분류한다. 남은 예산 floor(S−57k(1+e))개까지 미감사 응답을 검토한다. 오표기율은 초기 감사 라벨에만 적용하며, 관찰 오류율이 높은 문항부터 고정 순위로 검토한다. 미감사 응답의 참값은 성과 평가에만 사용한다.')
    para('마스터 시드 20261127과 조건 ID를 SeedSequence에 넣어 6개 PCG64 스트림을 생성했다. 감사 선택, 응답 순서, 문항 동률, 감사 오표기, 개입과 순열을 구분했다. 같은 반복의 정책은 응답 순서 난수와 응답별 개입 균등 난수를 공유한다. 반복 간에는 스트림의 비중첩 난수 구간을 사용하며 조건 간 스트림은 독립이다. 실행 순서에 관계없이 같은 조건과 시드에서 같은 결과를 얻는다.')
    para('구제는 원래 오류에, 오개입은 원래 정답에만 적용한다. 한 응답에는 최대 한 번 개입한다. 각 반복에서 선택된 오류와 정답 수, 구제와 피해 수, 실현 잔존량과 조건부 기대량을 저장한다. 비용은 검토 예산에서 차감하며 잔존 오류량에 가산하지 않는다. 총사용 슬롯, 추가비용, 고유 개입 수와 미사용 예산도 조건별로 기록한다.')
    page()
    heading('계산오차와 독립 기대값 검산')
    para('무작위 검토에서 선택 오류수 X는 Hypergeometric(N=570,E=280,S)이며 이 절의 p=280/570이다. E[R]=280−qS(280/570)+hS(290/570). Var(X)=S p(1−p)(570−S)/569. 조건부 기대량의 분산은(q+h)²Var(X), 실현량 분산은 여기에 q(1−q)Sp+h(1−h)S(1−p)를 더한다. MCSE는 반복표준편차/√3000이며 MC95는 평균±1.959964MCSE이다.')
    theoryrows=[]
    for s in [120,300]:
        for est in ['realized','conditional']:
            r=row(s,1,'rand',est)
            theoryrows.append([s,est,f'{r.theory_mean:.6f}',f'{r["mean"]:.6f}',f'{r.theory_mcse:.6f}',f'{r.mean_minus_theory_in_mcse:+.3f}'])
    table(['예산','계산방식','이론평균','실행평균','이론MCSE','편차/MCSE'],theoryrows)
    para('기존 원고의 무작위 검토 평균 238.70과 177.1은 이론 평균 238.947368과 177.368421과 차이가 있다. 원 시드와 집계 방식이 확보되지 않아 원인은 확인할 수 없다. 이번 실행은 결과 확인 전에 고정한 시드 20261127을 사용했으며, 이론값과 실행 평균의 차이는 표의 MCSE 단위로 제시했다.')
    table(['예산','추가비용','정확 Audit 기대량','실현평균','조건부평균'],[[s,e,f'{exact[(exact.S==s)&(exact.e==e)&(exact.policy=="audit")].iloc[0].exact_residual_mean:.6f}',f'{row(s,e,"audit")["mean"]:.6f}',f'{row(s,e,"audit","conditional")["mean"]:.6f}'] for s in [120,300] for e in [0,1]])
    para('Fraction 유리수 연산의 동적계획법으로 k=1, e=0 또는 1, q=.8, h=.1, 오표기율 0인 기본 조건의 감사 오류문항 수 분포와 미감사 오류 수의 비정규화 1차 모멘트를 계산했다. 작은 경우의 감사 선택, 문항 동률과 문항 내 응답 순서를 전수열거해 동적계획법을 검사했다. 무작위 및 감사 정책의 16개 비교에서 실현 평균과 조건부 평균의 정확 기댓값 대비 최대 절대편차는 1.612 MCSE였다. 정확 기댓값 검산의 범위는 이 기본 조건들이다.')
    table(['총예산','조건부 Rand.','조건부 Audit','조건부 Cost+','조건부 Δ MC95'],[[int(b.S),f'{b.Rand:.4f}',f'{b.Audit:.4f}',f'{b.Cost_plus:.4f}',f'{b.Delta_Cost_minus_Rand:+.4f} [{b.Delta_mc95_low:.4f}, {b.Delta_mc95_high:.4f}]'] for b in base[base.estimator=='conditional'].itertuples()])
    para('같은 선택에 대해 실현값과 조건부 기댓값을 모두 저장했으며 두 추정량의 MC 오차를 구분했다. 정책 차이의 MCSE는 동일 반복의 Audit−Rand. 차이를 구한 뒤 그 표준편차를 √3000으로 나누어 계산했다. 이 구간은 고정 자료에서의 몬테카를로 계산 오차를 나타낸다.')
    page()
    heading('민감도와 음성대조')
    picture('replay_sensitivity.png')
    para('실현값과 조건부 기댓값 모두 270개 실행 조건 중 188개에서 감사 기반 정책의 잔존 오류 평균이 낮고 82개에서 높았다. 짝지은 MC 95% 구간은 187개에서 0보다 작고, 82개에서 0보다 크며, 1개에서 0을 포함했다. 이 집계는 정의된 조건 격자에 대한 결과이며 실제 서비스 상황을 표집한 성공확률 추정치는 아니다. 예산을 초과한 54개 조건은 별도 CSV에 기록했다.')
    para('음성대조는 S=120, k=1, e=0, 오표기율 0, q=.8, h=.1에서 수행했다. 매 반복 570개 정오 라벨을 전체 슬롯 사이에서 새로 섞되, 문항별 10개 슬롯과 총오류 280개를 보존한다. 3,000회 재생에는 순열에 따른 변동도 포함된다. 아래 차이는 Audit−Rand.이며 대표표의 Cost+−Rand.와 구분된다.')
    table(['계산방식','Audit − Rand','SD','MCSE','MC95'],[[r.estimator,f'{r.mean:+.6f}',f'{r.sd:.6f}',f'{r.mcse:.6f}',f'[{r.mc95_low:.6f}, {r.mc95_high:.6f}]'] for r in negative.itertuples()])
    para('두 MC 구간은 모두 0을 포함하며 이번 실행에서 명확한 차이는 확인되지 않았다. 정책 동등성을 판단하거나 오류 군집성이 없는 실제 서비스 전체에 일반화하기에는 근거가 부족하다. 기존 원고의 −.02[−.25,.22]와 이번 결과는 구분되며, 원 절차가 확보되지 않아 정확 재현 여부는 판단할 수 없다.')
    para('전체 반복 저장자료를 다시 읽어 중복 반복ID, 선택수·구제/피해 경계, 실현값·조건부값 계산, 예산·추가비용·고유개입수·잔여예산, 정책별 평균·SD·MCSE·MC95와 짝지은 차이를 독립 재집계했다. 개별 응답ID는 개인정보·용량 최소화를 위해 저장하지 않았고 비복원·선택누출·순열 슬롯 구조는 구현 단언과 경계검사로 검증한다.')
    page()
    heading('검토 원고와 재분석 결과 비교')
    para('이 절은 2026년 11월 27일 검토 원고와 재분석 결과의 비교 기록이다. 전체 39행 비교표인 results/tables/manuscript_comparison.csv에는 원고 위치, 보고값, 계산값, 차이와 검증 상태를 기록했다. 원 설계가 미확보된 항목과 새 설계에서 값이 달라진 항목을 구분했다. 2026년 11월 29일에는 설명 문장과 도구 버전 확인 사항을 보완했다.')
    compact=[]
    for s in [120,300]:
        b=base[(base.S==s)&(base.estimator=='realized')].iloc[0]
        for key,old in zip(['Rand','Audit','Cost_plus'],originals[s]):compact.append([f'{s} {key}',old,f'{b[key]:.6f}',f'{b[key]-old:+.6f}','새 설계, 원99 미확인'])
    compact += [['120 Δ MC95','18.25~18.62','18.093360~18.570640','구간 변경','새 설계, 짝지은 차이'],['300 Δ MC95','−20.17~−19.42','−20.441549~−19.704451','구간 변경','새 설계, 짝지은 차이'],['개선/악화','73/26','188/82','직접 비교 불가','324개 중 270개 실행'],['음성대조','−.02[−.25,.22]',f'{nr["mean"]:+.4f}[{nr.mc95_low:.4f},{nr.mc95_high:.4f}]','원 설계 미확보','새 설계, 짝지은 차이']]
    table(['항목','원고','이번 실행','변경','상태'],compact)
    para('표본과 회귀  우등반을 제외한 2,899개 학생-세션은 839명, 44학급으로 구성된다. 학생-세션 복합키 중복과 점수 결측은 0이다. GPA 50행과 채점자 1행의 결측을 제외한 2,848행으로 회귀했으며, 학급 군집 HC1 공분산과 추론 자유도, 원 코드에 대응하는 정규 기준을 구분했다.')
    para('교정용량 모형  양의 교차점은 1,000건당 177.6923슬롯이다. 정책 A가 모든 경보를 검토하고 B가 용량 제약을 받는 구간에서 발생한다. 두 정책 모두 제약을 받는 구간에서는 같은 q와 h 아래 경보 정밀도가 높은 정책이 유리하다.')
    para('조건부 오류율  같은 문항의 서로 다른 응답 순서쌍에서 오류 조건부 오류율은 72.4603%, 정답 조건부 오류율은 26.5900%였다. 이 값은 문항 내 응답의 연관성을 나타내며 시간적 선후나 인과효과의 추정치는 아니다.')
    para('재생실험  원 99조건의 코드와 시드가 미확보되어 별도로 정의한 324개 후보 중 270개 실행 조건을 각각 3,000회 분석했다. 기본 조건의 120슬롯 실현 평균은 Rand. 238.840, Audit 225.538, Cost+ 257.172이며, Cost+−Rand.는 18.332 [18.093, 18.571]이다. 300슬롯은 각각 177.551, 128.190, 157.478이며 차이는 −20.073 [−20.442, −19.704]이다. 요약, 본문과 영문초록에서 새 설계의 결과와 기존 보고값을 구분할 필요가 있다.')
    para('민감도와 음성대조  270개 실행 조건 중 잔존 오류 평균이 낮은 조건은 188개, 높은 조건은 82개였다. 매 반복 라벨을 새로 전역 순열한 음성대조의 Audit−Rand. 실현 평균은 −.1063 [−.3889, .1762]였다. 명확한 차이는 확인되지 않았으며 정책의 동등성 여부는 판단할 수 없다.')
    tool_note='2026년 11월 27일 비교표의 GPT-6.2 항목은 당시 확인 자료가 부족했던 기록이다. 저자는 2026년 11월 29일 사용한 ChatGPT 모델명을 GPT-6.1 Sol로 확인했다. 문헌 탐색, 코드 작성, 재현 검증과 문서 편집에는 ChatGPT 및 Codex(OpenAI)를 사용했다. 시각검사 로그는 여러 에이전트가 나누어 수행한 AI 보조 점검의 기록이며 외부 인간 연구자의 독립 심사는 아니다.'
    page()
    heading('실행 기록과 재현 방법')
    para('Python 3.12.14와 requirements.txt의 고정 환경에서 python scripts/run_all.py를 실행한다. 원자료 다운로드와 해시 검사, 회귀, 모형, 324개 후보의 재생실험, 동적계획법, 저장 반복의 재집계, 테스트 및 표와 그래프, 보고서 생성을 순서대로 수행한다. 하위 프로세스의 명령, 시작과 종료 UTC, 종료코드, stdout과 stderr는 logs에 저장한다. 최초 실행과 새 환경 재실행의 범위는 logs/fresh_validation.json에 정리했다.')
    para('저장소 '+REPO+'.git 를 clone한 뒤 python -m venv .venv로 환경을 만들고, 해당 환경의 Python으로 pip install -r requirements.txt와 scripts/run_all.py를 실행한다. Windows PowerShell과 POSIX의 전체 명령은 README에 있다. 원자료는 고정 URL에서 내려받는다. 기존 결과로 설명 문서만 다시 생성할 때는 scripts/build_report.py --report-only를 사용한다.')
    para('저장소에는 scripts의 분석 소스, config의 324개 조건과 시드, tests의 검사 코드, docs/source_manifest.json의 출처 기록을 수록했다. results는 회귀, 재생실험 810,000회와 음성대조 3,000회, 정확 기댓값 및 결과표로 구성된다. figures에는 PNG, SVG, PDF를, logs에는 실행 기록을, manifests에는 배포 해시를 제공한다. scripts/package_release.py는 Git 추적 파일로 배포 ZIP을 만든다.')
    para('출판본 https://doi.org/10.1073/pnas.2422633122 와 PMC https://pmc.ncbi.nlm.nih.gov/articles/PMC12232635/ 에서 식 1, 표 1, GPT 오류분석과 자료 공개 항목을 확인했다. 저자의 공식 68쪽 PDF https://hamsabastani.github.io/education_llm.pdf 에서는 표 1과 부록 A.6, B.1~2, C.1을 대조했다. 출판 부록 PDF는 HTTP 403 및 다운로드 인증 화면으로 접근이 제한되어 저자본 부록을 사용했다.')
    para('공개 라벨에 대한 독립 재채점은 수행하지 않았으며, q와 h는 현장 추정값이 아닌 고정 가정이다. MC 95% 구간은 고정 자료와 가정 아래에서의 계산 오차를 나타낸다. 원 99조건의 목록, 시드와 코드가 미확보되어 225.57/257.14 등의 기존 보고값과 73/26 집계의 정확 재현 여부는 판단할 수 없다. 참고문헌 전체의 진위 감사와 학회 채택 가능성 평가는 검증 범위에 포함하지 않았다.')
    para('원자료 저장소의 해당 커밋에 명시적인 LICENSE가 없어 원자료, 원 R 코드와 저자 PDF는 원 출처에서 내려받도록 구성했다. 공개 파일에는 분석 코드와 식별자가 없는 파생 결과를 수록했으며 학생 식별자, 연락처, 인증정보와 원고 원본은 제외했다. 문서 개정 전의 보고서 v01, 실행 전 명세와 원본 로그는 당시 기록으로 보존했다.')
    para(tool_note)
    footer=section.footer.paragraphs[0]
    footer.alignment=2
    footer.add_run('KAISS 2026 분석 검증  |  ')
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
    document.save(docs/(DOCNAME+'.docx'))
    (docs/'VERIFICATION_REPORT.md').write_text('\n'.join(md),encoding='utf-8')
    revisions=md[md.index('# 검토 원고와 재분석 결과 비교'):md.index('# 실행 기록과 재현 방법')]
    revisions.extend(['## 자료 공개','',REPO,'','## 도구 사용 기록','',tool_note,''])
    (docs/'MANUSCRIPT_REVISIONS.md').write_text('\n'.join(revisions),encoding='utf-8')
    print(json.dumps({'report_docx':str(Path('docs')/(DOCNAME+'.docx')),'mode':'report_only' if report_only else 'full','comparison_rows':len(comp),'baseline_table_rows':len(base),'figures_regenerated':not report_only},ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report-only', action='store_true', help='Rebuild DOCX and Markdown from existing results without rewriting result tables or figures.')
    main(report_only=parser.parse_args().report_only)
