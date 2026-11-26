"""Create manuscript comparisons, publication figures, and an editable Korean report."""
from __future__ import annotations
import json
from pathlib import Path
import shutil
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
REPO = 'https://github.com/mintyarin/kaiss2026-analysis-verification'
DOCNAME = '2026-11-27_KAISS2026_분석검증보고서_v01'


def readj(path):
    return json.loads((ROOT/path).read_text(encoding='utf-8'))


def main():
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
    base.to_csv(out/'baseline_table.csv',index=False,float_format='%.12g')
    regkey = reg[reg.term.isin(['GPTBase','GPTTutor'])].copy()
    regkey.to_csv(out/'regression_key_terms.csv',index=False,float_format='%.15g')
    means.to_csv(out/'group_means.csv',index=False,float_format='%.15g')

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
    comp.to_csv(out/'manuscript_comparison.csv',index=False,encoding='utf-8-sig')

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
    document.core_properties.title='KAISS 2026 첨부 원고 분석 검증'
    md=[]
    def heading(text,level=1):
        document.add_heading(text,level);md.extend(['#'*level+' '+text,''])
    def para(text):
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
    def page():document.add_page_break()

    document.add_heading('KAISS 2026 첨부 원고 분석 검증',0)
    para('2026년 11월 27일  |  검증 보고서 v01  |  기준 시간대 Asia/Seoul')
    heading('검증 결과')
    para('교육자료의 평균·회귀계수와 570응답 라벨 집계는 실제 원자료로 재현했다. 수학 모형의 양의 교차점은 1,000건당 177.6923077슬롯이다. 원고의 원 99조건과 시드는 확보하지 못하여 정확 재현을 주장할 수 없다. 사용자 지정 전수격자 324후보 중 270유효조건을 각각 3,000회 새로 실행했다. 원고의 수학 모형과 재생실험은 삭제하지 않았다.')
    para('대상은 사용자가 최종 지정한 KAISS2026_수정본_변경추적.docx이며 Word 16.0 PDF 내보내기로 3쪽을 확인했다. 삽입 반영·삭제 제외의 현재 본문을 기준으로 한다. 원본은 변경하지 않았다. 다른 D–V–R–L 중심 4쪽 원고로 분석 대상을 바꾸지 않았다.')
    para('대상 SHA-256: c637bf8668607ec8d330100834bf4e0f6fc433b824d41fed0131f574a449a76f')
    table(['총예산','Rand.','Audit','Cost+','Δ Cost+ − Rand.','짝지은 MC95'],[[int(b.S),f'{b.Rand:.3f}',f'{b.Audit:.3f}',f'{b.Cost_plus:.3f}',f'{b.Delta_Cost_minus_Rand:+.3f}',f'[{b.Delta_mc95_low:.3f}, {b.Delta_mc95_high:.3f}]'] for b in base[base.estimator=='realized'].itertuples()])
    para('위 표는 베르누이 개입 실현값 평균이다. Rand.는 Cost+와 동일한 조건 ID 42/204의 무작위 정책이다. Audit는 e=0 조건 ID 36/198의 별도 실행이다. Δ는 반드시 e=1 조건 내부의 같은 반복에서 계산한다. 조건 사이 난수는 독립이고 같은 조건의 정책 사이에는 선택순서 및 응답별 개입 난수를 공유한다.')
    para('Audit는 추가비용 e=0, Cost+는 e=1이다. q=.8, h=.1, 문항당 감사1개, 오표기0이다. Cost+ 고유개입수는 120예산에서63개, 300예산에서243개이며 추가 감사비용은 각각57슬롯이다.')
    para('공개 저장소: '+REPO+' . 원자료·학생별 행·응답 텍스트·원고 원본·원 연구 코드·저자 PDF는 재배포하지 않는다. 새 코드와 식별자 없는 집계 및 반복별 성과만 포함한다.')
    page()
    heading('원자료와 교육자료 재현')
    para('원 저장소는 obastani/GenAICanHarmLearning이며 실제 사용 커밋은 2f63dae1a01d51453826fe07ef5cf6678e339588이다. commit API와 원격 HEAD를 확인하고 고정 raw URL을 다운로드했다. 파일별 경로·URL·UTC/한국시각·SHA-256은 docs/source_manifest.json에 보존했다. 기존 Windows clone의 CRLF 변환으로 일부 파일의 해시가 달라 새 다운로드 바이트를 사용했다.')
    table(['단계','학생-세션 행','고유 학생','학급'],[['전체',3255,943,50],['우등반356행 제외',2899,839,44],['GPA50/채점자1 결측 제외',2848,825,44]])
    para('학생×세션 복합키 중복과 전체행 중복은 모두0이다. 학생의 1~4세션 반복관측은 중복행이 아니다. 결과점수 결측은0이고 공변량 결측은51행이다. 회귀는 원 R 주분석의 모형별 완전사례 처리와 Honors==0 조건을 따른다.')
    table(['집단','연습 평균 %','비보조 시험 평균 %','행 수'],[[r.arm,f'{r.practice_mean_percent:.6f}',f'{r.exam_mean_percent:.6f}',r.N_student_sessions] for r in means.itertuples()])
    para('결과변수 및 이전 GPA는 0~1 척도이다. 회귀식은 Outcome ~ GPTBase + GPTTutor + gpa_prev + factor(teacher) + factor(Session) + factor(Grader) + factor(Year)이다. Year는 학년이다. 설문 미응답·비순응 학급 제외는 주분석에 임의 추가하지 않았다.')
    table(['결과','처치','계수','학급 군집 SE','t(43) 95% 구간'],[[r.outcome,r.term,f'{r.estimate:.6f}',f'{r.cluster_se_HC1:.6f}',f'[{r.ci95_low_t_cluster:.6f}, {r.ci95_high_t_cluster:.6f}]'] for r in regkey.itertuples()])
    para('N=2,848, G=44, K=35, rank=35, 잔차 자유도2,813이다. 학급별 score 합을 외적하여 계산한 군집 sandwich에 G/(G−1)×(N−1)/(N−K)=1.0356236411을 곱했다. 일반 관측별 HC1과 다르다. statsmodels 군집 공분산과 최대 절대차는 연습2.14e−15, 시험1.09e−15이다.')
    para('기본 구간과 검정은 군집 t(43)이다. 원 R의 stargazer(se=...) 기본 p.auto=TRUE는 표준정규 p값을 계산하므로 원코드 대응 정규 p·구간을 CSV에 별도 저장했다. 원 연구가 t(43)을 사용했다고 소급 서술하면 안 된다. 인쇄 표1의 GPA 포함6개 계수·SE는 소수 셋째 자리에서 일치한다.')
    page()
    heading('교정용량 모형 독립 검산')
    para('a=pd+(1−p)f 는 전체 응답 중 경보의 비율이다. 경보에서 균등하게 m=min(1,c/a)만 검토한다. 원래 오류 중 구제되는 비율은 mqpd, 원래 정답 중 피해로 전환되는 비율은 mh(1−p)f이므로 L=p−mqpd+mh(1−p)f이다. a=0은 관례적으로 m=1로 정의하지만 두 개입항은0이므로 L=p이다.')
    para('a>0,c=0이면 L=p이다. q=h=0이면 검토량과 무관하게 L=p이다. c≥a이면 L=p−qpd+h(1−p)f이다. c<a일 때 P=pd/a로 두면 L=p−c[(q+h)P−h]이다. 두 정책 모두 제약받고 p,q,h,c가 같으며 c>0,q+h>0이면 정밀도P가 높은 정책이 유리하다.')
    picture('model_policy_crossover.png')
    para('p=.1,q=.8,h=.1에서 A(d=.6,f=.02)는 a=.078,P=10/13,L의 제약구간 기울기=−77/130, 모든 경보 검토 시 L=.0538이다. B(d=.9,f=.15)는 a=.225,P=.4, 기울기=−.26, 모든 경보 검토 시 L=.0415이다. A의 정밀도는 더 높지만 충분한 예산에서는 B의 높은 탐지가 유리해진다.')
    para('양의 교차점 c*=(.1−.0538)/.26=231/1300=.177692307692이다. c=0도 두 정책이 같은 점이다. 0<c<.078에서는 둘 다 제약받고 A가 우세하다. .078<c<.225에서는 A 비제약/B제약이며 양의 교차점이 여기 속한다. c≥.225에서는 둘 다 비제약이며 B가 우세하다. 정수 단위로는177슬롯에서A,178슬롯에서B가 우세하다.')
    para('경계·내부확률 1,458조합, 정밀도 환원684경우와 작은 유한집단 경보 검토 전수열거로 검사했다. 동일 피해 단위, 고정 q/h, 한 응답당 최대1회 개입을 가정한다. 178슬롯은 이 가상 매개변수에만 해당한다.')
    page()
    heading('570응답과 새 재생실험 사양')
    para('57문항마다 응답10개가 실제로 존재하고 라벨이 누락되지 않았다. 공개 라벨 correct290, logical237, arithmetic43을 그대로 사용했다. 원문 응답 텍스트를 새로 생성하거나 가짜570개 응답으로 대체하지 않았다. 공개 수작업 라벨의 검산이며 독립 맹검 재채점은 아니다.')
    para('문항 내 오류 조건부 오류율은1,826/2,520=72.46031746%, 정답 조건부 오류율은694/2,610=26.59003831%다. 57×10×9=5,130개의 같은 문항 내 서로 다른 두 응답 순서쌍을 사용한다. 원고의 선행 응답 표현은 시간적 선후가 없는 이 자료에 맞지 않는다.')
    para('보존된 2026-11-25 패키지에는 seed20261125의 NEW99 코드·명세·결과·로그가 있었다. 이는 원고 원99조건의 복원이 아니라 별도로 정의한 실험이다. NEW99는 동률 문항의 모든 미감사 응답을 함께 섞었고 이번 설계는 동률 문항 순서를 먼저 무작위화한 뒤 문항 내부를 검토해 소진한다. 이는 버그수정이 아닌 명시적 새 정책 선택이다. k1 기본조건의 기대값은 같지만 분산이 같다는 주장은 하지 않는다.')
    para('전수격자 S={120,300}, k={1,2}, q={.5,.8,1}, h={0,.1,.2}, e={0,.5,1}, 오표기율={0,.1,.2}를 결과 확인 전에 저장하고 Git 커밋0a66b000862afd7faebb3f27120d2757447f8e8c에 기록했다. 외부 사전등록이 아니다. 324후보 중270유효,54불가이며 유효조건당3,000회, 총810,000반복 및 별도 음성대조3,000회다.')
    para('각 문항에서 k응답을 비복원 감사한다. 감사도 기본1슬롯과 추가비용e를 사용하고 q/h 개입을 한번 받는다. 감사 총비용57k(1+e)가 S를 넘으면 불가다. 남은 floor(S−57k(1+e))개까지 미감사 응답을 검토한다. 초기 감사 라벨만 오표기율로 뒤집고 해당 관찰 오류율이 높은 문항부터 고정 순위로 검토한다. 미감사 참값은 선택 함수에 전달하지 않는다.')
    para('마스터 시드20261127 및 조건ID를 SeedSequence에 넣어 6개 PCG64 스트림을 생성했다. 감사선택·응답순서·문항동률·감사오표기·개입·순열을 분리했다. 같은 반복의 정책은 응답순서 난수와 응답별 개입uniform을 공유한다. 반복 사이 스트림의 비중첩 난수 구간을 사용하고 조건 사이 스트림은 독립이다. 병렬 실행 순서로 결과가 바뀌지 않는다.')
    para('원래 오류에만 구제, 원래 정답에만 오개입을 적용한다. 성공 구제 뒤 오개입이나 중복 검토가 없다. 각 반복의 선택 오류/정답수·구제/피해수와 실현 잔존량·조건부 기대량을 저장한다. 비용은 잔존량에 더하지 않고 검토 예산에서 차감한다. 총사용슬롯·추가비용·고유개입수·미사용예산은 모든 조건별로 저장한다.')
    page()
    heading('계산오차와 독립 기대값 검산')
    para('무작위 검토에서 선택 오류수 X는 Hypergeometric(N=570,E=280,S)이며 이 절의 p=280/570이다. E[R]=280−qS(280/570)+hS(290/570). Var(X)=S p(1−p)(570−S)/569. 조건부 기대량의 분산은(q+h)²Var(X), 실현량 분산은 여기에 q(1−q)Sp+h(1−h)S(1−p)를 더한다. MCSE는 반복표준편차/√3000이며 MC95는 평균±1.959964MCSE이다.')
    theoryrows=[]
    for s in [120,300]:
        for est in ['realized','conditional']:
            r=row(s,1,'rand',est)
            theoryrows.append([s,est,f'{r.theory_mean:.6f}',f'{r["mean"]:.6f}',f'{r.theory_mcse:.6f}',f'{r.mean_minus_theory_in_mcse:+.3f}'])
    table(['예산','계산방식','이론평균','실행평균','이론MCSE','편차/MCSE'],theoryrows)
    para('원고의 무작위 보고평균238.70과177.1은 이론평균238.947368와177.368421와 다르지만, 원 시드·집계방식이 없어 그 차이 자체를 구현오류로 확정하지 않는다. 기대값에 정확히 맞추거나 원고에 가까워지도록 시드를 선택하지 않았다.')
    table(['예산','추가비용','정확 Audit 기대량','실현평균','조건부평균'],[[s,e,f'{exact[(exact.S==s)&(exact.e==e)&(exact.policy=="audit")].iloc[0].exact_residual_mean:.6f}',f'{row(s,e,"audit")["mean"]:.6f}',f'{row(s,e,"audit","conditional")["mean"]:.6f}'] for s in [120,300] for e in [0,1]])
    para('독립 Fraction 동적계획법으로 k1/e0·1/q.8/h.1/오표기0의 감사 오류문항수 분포와 미감사 오류수의 비정규화1차 모멘트를 계산했다. 감사·문항동률·문항내응답순서의 작은 경우 전수열거로 DP 자체를 검사했다. 무작위와 감사의 16개 비교에서 실현/조건부평균의 정확 기대값 대비 최대 절대편차는1.612MCSE다. 이는 전체 민감도 조건에 대한 정확기대값 검산으로 확대 해석하지 않는다.')
    table(['총예산','조건부 Rand.','조건부 Audit','조건부 Cost+','조건부 Δ MC95'],[[int(b.S),f'{b.Rand:.4f}',f'{b.Audit:.4f}',f'{b.Cost_plus:.4f}',f'{b.Delta_Cost_minus_Rand:+.4f} [{b.Delta_mc95_low:.4f}, {b.Delta_mc95_high:.4f}]'] for b in base[base.estimator=='conditional'].itertuples()])
    para('같은 선택에 대해 실현값과 조건부 기댓값을 모두 저장하지만 두 추정량의 MC 오차는 다르다. 정책 차이의 MCSE는 동일 반복에서 Audit−Rand를 먼저 구한 후 그 반복표준편차를 나누어 계산했다. MC 구간은 실제 서비스 효과의 신뢰구간이 아니다.')
    page()
    heading('민감도와 음성대조')
    picture('replay_sensitivity.png')
    para('실현값과 조건부기댓값 모두 270유효조건 중188조건에서 감사 기반 정책의 잔존 오류 평균이 낮고82조건에서 높았다. 짝지은 MC95가0 아래인 조건187개,0 위인 조건82개,0을 포함한 조건1개다. 조건은 독립적인 실제 서비스 상황의 표본이 아니므로188/270을 현실 성공확률로 해석하지 않는다. 54예산불가를 분석에서 사라지게 하지 않고 별도 CSV에 보존했다.')
    para('음성대조는 S120/k1/e0/오표기0/q.8/h.1에서 매 반복570개 정오 라벨을 전체 슬롯 사이에서 새로 섞는다. 문항별10개 슬롯과 총오류280개를 보존한다. 재생3000회에 순열 변동도 포함된다. 다음 차이는 Audit−Rand로 정의하며 Cost+−Rand인 대표표 Δ와 다르다.')
    table(['계산방식','Audit − Rand','SD','MCSE','MC95'],[[r.estimator,f'{r.mean:+.6f}',f'{r.sd:.6f}',f'{r.mcse:.6f}',f'[{r.mc95_low:.6f}, {r.mc95_high:.6f}]'] for r in negative.itertuples()])
    para('두 MC 구간 모두0을 포함한다. 이 실행에서는 명확한 차이가 확인되지 않았다. 정책 동등성이 입증됐다고 말할 수 없고, 원고의−.02[−.25,.22]를 재현한 값으로 옮겨 적을 수 없다. 또한 오류 군집성이 없는 실제 서비스 전체에 이 결과가 적용된다고 주장할 수 없다.')
    para('전체 반복 저장자료를 다시 읽어 중복 반복ID, 선택수·구제/피해 경계, 실현값·조건부값 계산, 예산·추가비용·고유개입수·잔여예산, 정책별 평균·SD·MCSE·MC95와 짝지은 차이를 독립 재집계했다. 개별 응답ID는 개인정보·용량 최소화를 위해 저장하지 않았고 비복원·선택누출·순열 슬롯 구조는 구현 단언과 경계검사로 검증한다.')
    page()
    heading('원고 수치 비교와 수정 지점')
    para('전체 비교표는 results/tables/manuscript_comparison.csv이다. 원고 위치, 원래값, 계산값, 차이, 검증상태, 확인된 원인과 필요한 수정 문장을 기록했다. 정확 재현의 판단불가와 새 설계의 결과 차이를 구현오류로 혼동하지 않는다.')
    compact=[]
    for s in [120,300]:
        b=base[(base.S==s)&(base.estimator=='realized')].iloc[0]
        for key,old in zip(['Rand','Audit','Cost_plus'],originals[s]):compact.append([f'{s} {key}',old,f'{b[key]:.6f}',f'{b[key]-old:+.6f}','새설계; 원99 판단불가'])
    compact += [['120 Δ MC95','18.25~18.62','18.093360~18.570640','구간변경','새설계 paired'],['300 Δ MC95','−20.17~−19.42','−20.441549~−19.704451','구간변경','새설계 paired'],['개선/악화','73/26','188/82','직접차이불가','324중270유효'],['음성대조','−.02[−.25,.22]',f'{nr["mean"]:+.4f}[{nr.mc95_low:.4f},{nr.mc95_high:.4f}]','설계미확보','새설계 paired']]
    table(['항목','원고','이번 실행','변경','상태'],compact)
    para('수정 문장 1  공개자료에서 우등반을 제외한2,899학생-세션은839명·44학급으로 구성된다. 학생-세션 복합키 중복과 점수 결측은0이며 GPA50행과 채점자1행을 제외한2,848행으로 회귀했다. 학급 군집 HC1 공분산을 사용하고 추론 자유도와 원코드의 정규 기준을 별도로 보고했다.')
    para('수정 문장 2  가상 매개변수에서 정책 우위의 양의 교차점은1,000건당177.6923슬롯이며 A가 모든 경보를 검토하고 B가 아직 용량제약을 받는 구간에서 발생한다. 두 정책이 모두 용량제약을 받는 구간에서는 동일 q,h하에 경보 정밀도가 높은 정책이 유리하다.')
    para('수정 문장 3  문항 내 조건부 오류율은 같은 문항의 서로 다른 응답에 대한 순서쌍에서72.4603%와26.5900%였으며 시간적 선후나 인과관계를 의미하지 않는다.')
    para('수정 문장 4  원99조건 코드와 시드를 확보하지 못하여 사용자 지정324후보 중270유효조건을 각각3,000회 새로 실행했다. 기본조건의120슬롯 실현평균은 Rand.238.840, Audit225.538, Cost+257.172이며 Cost+−Rand.=18.332[18.093,18.571]이다. 300슬롯은177.551,128.190,157.478이며 차이는−20.073[−20.442,−19.704]이다. 이는 과거 원99조건의 정확 재현이 아니다.')
    para('수정 문장 5  새270유효조건에서188조건의 평균이 개선되고82조건은 악화했다. 매 반복 정오 라벨을 새로 전역순열한 음성대조의 Audit−Rand. 실현평균은−.1063[−.3889,.1762]로 명확한 차이가 확인되지 않았으며 동등성의 증거는 아니다.')
    para('요약과 영문초록의225.57/257.14도 본문과 함께 변경해야 한다. 자료공개 자리표시자는 실제 저장소 URL로 교체한다. 생성형 AI 고지의 GPT-6.2는 확인 가능한 세션 근거가 없어 삭제하거나 저자가 검증 가능한 제품·버전으로 정정해야 한다. 이 검증은 참고문헌 전체의 진위 감사나 학회 채택가능성 평가를 포함하지 않는다.')
    page()
    heading('실행 증거와 재현 인계')
    para('실행 명령은 Python3.12의 고정 requirements.txt 환경에서 python scripts/run_all.py 이다. 이 명령은 원자료 다운로드·해시검사, 회귀, 모형,324후보 재생, 독립DP, 저장반복 재검산, 테스트 및 표·그림·편집가능 보고서 생성을 순서대로 수행한다. 각 하위 프로세스의 실제 명령·시작/종료UTC·종료코드·stdout·stderr는 logs에 기록한다. 최초 실행과 새 환경 재실행의 범위는 logs/fresh_validation.json에 기록한다.')
    para('재현 방법  git clone '+REPO+'.git 후 해당 폴더에서 python -m venv .venv, .venv의python -m pip install -r requirements.txt, .venv의python scripts/run_all.py를 실행한다. Windows PowerShell과 POSIX 명령은 README에 별도로 제공한다. 원자료는 고정 URL에서 직접 내려받고 Git에는 들어가지 않는다.')
    para('구성  scripts 전체소스, config324조건·시드, tests 검증코드, docs/source_manifest.json 출처·시각·해시, results/regression 회귀·표본감사, results/replay 810,000반복과3000음성대조, results/independent 정확기대값, results/tables 비교표·논문표, figures PNG/SVG/PDF, logs 실제 실행증거, manifests 배포해시를 제공한다. 배포 ZIP은 scripts/package_release.py로 Git 추적파일만 포장한다.')
    para('확인한 원문  출판본 https://doi.org/10.1073/pnas.2422633122 및 PMC https://pmc.ncbi.nlm.nih.gov/articles/PMC12232635/ 의 식1·표1·GPT 오류분석·자료공개를 확인했다. 저자 공식68쪽 PDF https://hamsabastani.github.io/education_llm.pdf 의 표1과 부록A.6/B.1~2/C.1을 대조했다. 출판 부록 PDF 직접접근은403 및 challenge에 막혀 저자본 부록을 사용했다. 이를 출판 부록 파일 그 자체를 확보했다고 표현하지 않는다.')
    para('해석의 한계  공개 라벨의 진위를 독립적으로 재채점하지 않았고 q,h는 현장 추정값이 아닌 가정이다. 고정자료 MC95는 모집단이나 서비스 인과효과에 대한 구간이 아니다. 원99의 수준표·원시드·원코드가 추후 제공되면 별도 재현해야 한다. 그 전에는225.57/257.14 등의 원 보고치와73/26 집계의 정확 재현 여부를 확정할 수 없다.')
    para('공개 범위  저장소에 명시적 원자료 LICENSE가 없어 원자료·원 R 코드·저자 PDF를 포함하지 않았다. 공개 결과에는 학생 식별자, 사용자 원고의 연락처, 인증정보가 없다. 신규코드와 식별자 없는 파생결과에 한해 저장소를 구성한다. 사용자 원고를 자동으로 덮어쓰거나 투고하지 않았다.')
    footer=section.footer.paragraphs[0]
    footer.alignment=2
    footer.add_run('KAISS 2026 분석 검증  |  ')
    field=OxmlElement('w:fldSimple');field.set(qn('w:instr'),'PAGE');footer._p.append(field)
    document.save(docs/(DOCNAME+'.docx'))
    (docs/'VERIFICATION_REPORT.md').write_text('\n'.join(md),encoding='utf-8')
    (docs/'MANUSCRIPT_REVISIONS.md').write_text('\n'.join(md[md.index('# 원고 수치 비교와 수정 지점'):md.index('# 실행 증거와 재현 인계')]),encoding='utf-8')
    print(json.dumps({'report_docx':str(Path('docs')/(DOCNAME+'.docx')),'comparison_rows':len(comp),'baseline_table_rows':len(base),'figures':['replay_baseline','replay_sensitivity']},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
