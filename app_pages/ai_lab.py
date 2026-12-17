from datetime import timedelta

import pandas as pd
import streamlit as st

from ai_model import (CONTAMINATION, FEATURE_KO, FEATURES_FULL, FEATURES_NOSALES, MODEL_KO, N_TREES, PATTERNS,
                      SALES_KNOWN_RATE, SCORE_SCALE, SEED, TEST_SIZE, assess, features_of, fmt_feature, get_bundle,
                      priority_of, seller_table)
from guard_data import AS_OF, MARKET_PRICE, MAX_BOX_PER_HA, SELLERS, grade_of, mismatches
from staff_ui import grade_badge, page_head

bundle = get_bundle()
page_head('AI 시연·검증', f"IsolationForest 비지도 학습 · 가상 판매처 {len(bundle.data)}곳으로 학습")
st.warning('학습·검증 데이터는 모두 시연용 가상 판매처입니다. AI 이상 판정은 점검 순서를 정하는 참고 자료이며 '
           '원산지 위반을 확정하지 않습니다. 최종 판단은 점검반의 사실 확인으로 합니다.')

demo_tab, valid_tab, train_tab = st.tabs(['실시간 추론', '모델 검증', '학습 설정'])

# ── 실시간 시연 ────────────────────────────────────────────────────────
with demo_tab:
    by_id = {s['id']: s for s in SELLERS}
    sid = st.selectbox('판매처 고르기', list(by_id), format_func=lambda i: by_id[i]['name'], key='lab_seller')
    base = by_id[sid]
    base_pre = int(features_of(base)['pre_harvest_days'])
    k = f'lab_{sid}'

    def reset() -> None:
        for name in ('cap', 'ext', 'has_sales', 'sales', 'pre', 'price'):
            st.session_state.pop(f'{k}_{name}', None)

    def cover_with_purchase() -> None:
        """늘어난 판매량을 정상 외부 매입으로 설명: 공급 대비 판매율 0.7배가 되도록 매입량을 맞춤."""
        need = st.session_state[f'{k}_sales'] / 0.7 - st.session_state[f'{k}_cap']
        st.session_state[f'{k}_ext'] = int(max(0, round(need, -1)))

    st.caption('값을 바꾸면 학습된 모델로 바로 다시 추론합니다.')
    with st.container(horizontal=True, vertical_alignment='bottom'):
        cap = st.number_input('밭 생산 상한 (상자)', 0, 50000, int((base['ha'] or 0) * MAX_BOX_PER_HA), 50,
                              key=f'{k}_cap', help='신고 필지 면적 × ha당 4,500상자')
        ext = st.number_input('외부 매입량 (상자)', 0, 50000, int(base['ext']), 50, key=f'{k}_ext',
                              help='매입 확인 문자로 확인된, 다른 농가에서 사 온 양')
        price = st.number_input('판매 가격 (원/20kg)', 5000, 100000, int(base['price']), 500, key=f'{k}_price',
                                help=f'상품 페이지 공개 가격 · 기준 시세 {MARKET_PRICE:,}원 (가상)')
    with st.container(horizontal=True, vertical_alignment='bottom'):
        has_sales = st.toggle('판매량 기록 있음', base['sales'] is not None, key=f'{k}_has_sales',
                              help='해남미소·농협 기록이나 판매처 제출 자료가 있을 때만 켜요')
        sales = st.number_input('판매량 (상자, 확보된 판매 기록)', 0, 50000, int(base['sales'] or 0), 50,
                                key=f'{k}_sales', disabled=not has_sales)
        pre = st.slider('수확 전 판매 일수', 0, 30, base_pre, key=f'{k}_pre',
                        help='밭 수확일보다 먼저 상품 판매(등록·출고)를 시작한 날 수')
    with st.container(horizontal=True):
        st.button('늘어난 판매량을 외부 매입으로 맞추기', icon=':material/local_shipping:', on_click=cover_with_purchase,
                  disabled=not has_sales, help='정상적인 외부 매입으로 판매량이 늘어난 경우를 시연해요')
        st.button('처음 값으로', icon=':material/restart_alt:', on_click=reset)

    # 바꾼 값으로 판매처 사실을 다시 만들고 → 같은 모델로 추론
    changed = dict(base, ha=cap / MAX_BOX_PER_HA if (cap or base['ha'] is not None) else None,
                   ext=ext, price=price, sales=sales if has_sales else None)
    if pre != base_pre:
        if base['sat'] == '수확 전':
            changed['sale_start'] = AS_OF - timedelta(days=pre)
        else:
            changed['harvest'] = base['harvest'] or AS_OF - timedelta(days=10)
            changed['sat'] = '수확 완료'
            changed['sale_start'] = changed['harvest'] + (timedelta(days=-pre) if pre else timedelta(days=3))
    before, after = assess(bundle, base), assess(bundle, changed)
    g0, g1 = grade_of(base), grade_of(changed)
    t0 = seller_table(bundle).set_index('id').loc[sid]
    t1 = seller_table(bundle, override=changed).set_index('id').loc[sid]

    st.subheader('추론 결과', anchor=False)
    with st.container(horizontal=True, key='kpi_lab'):
        st.metric('AI 이상 점수', f"{after['score']:.1f}", round(after['score'] - before['score'], 1),
                  delta_color='inverse', delta_description='처음 값 대비')
        st.metric('AI 판정', '이상' if after['anomaly'] else '정상',
                  delta=('바뀜' if after['anomaly'] != before['anomaly'] else '그대로'), delta_color='off',
                  delta_arrow='off')
        st.metric('점검 우선순위', f"{t1['우선순위']}위 / {len(SELLERS)}곳", int(t0['우선순위'] - t1['우선순위']),
                  delta_description='순위 올라감(+) · 내려감(−)')
        st.metric('모델 원점수', f"{after['decision']:+.3f}", round(after['decision'] - before['decision'], 3),
                  help='decision_function 값. 0보다 작으면 이상치(−1)로 예측하며, 낮을수록 더 이상합니다.')
    st.caption(f"사용한 모델: **{after['model_ko']}**"
               + (' (판매량 기록이 없어 판매율 없이 추론)' if after['model'] == 'nosales' else ''))

    rule_col, ai_col = st.columns(2, gap='large')
    with rule_col:
        st.markdown('**규칙 판정** (사실 대조)')
        st.markdown(f'처음 {grade_badge(g0)} → 지금 {grade_badge(g1)} · 사실 불일치 {mismatches(changed)} / 4')
        st.caption('규칙은 필지 상한·수확 시기·주소·표시 문구를 맞춰 보고, 판매 가격은 보지 않습니다. '
                   '판매량이 없으면 물량 대조는 ‘확인 못 함’으로 남습니다.')
    with ai_col:
        st.markdown('**AI 모델 결과** (IsolationForest)')
        feat = pd.DataFrame({
            '입력 변수': [FEATURE_KO[f] for f in FEATURES_FULL],
            '처음': [fmt_feature(f, before['features'][f]) for f in FEATURES_FULL],
            '지금': [fmt_feature(f, after['features'][f]) for f in FEATURES_FULL],
            '학습 데이터 보통': [fmt_feature(f, bundle.medians[f]) for f in FEATURES_FULL],
        })
        st.dataframe(feat, hide_index=True, alt='모델 입력 변수의 처음 값과 바꾼 값, 학습 데이터 중앙값')
        if after['reasons']:
            st.markdown('주요 이상 변수: ' + ', '.join(f"**{r['변수']}** {r['값']}" for r in after['reasons'][:2]))
        else:
            st.markdown('입력 변수가 모두 보통 범위 안에 있습니다.')
    st.caption(f"우선순위 점수 = 규칙 등급 점수 50% + AI 이상 점수 50% → 지금 {priority_of(g1, after['score'])}점. "
               '외부 매입은 공급에 더해지므로, 판매량이 늘어도 확인된 매입으로 설명되면 판매율과 AI 점수가 낮게 유지됩니다.')

# ── 모델 검증 ──────────────────────────────────────────────────────────
with valid_tab:
    m, cm = bundle.metrics, bundle.cm
    st.info(f"학습에 쓰지 않은 가상 테스트 데이터 {m['n_test']}곳에서 계산한 가상 시나리오 검증 결과입니다. "
            '실제 원산지 위반 탐지 정확도가 아닙니다. 정답(이상 패턴 여부)은 검증에만 쓰고 모델 입력에는 넣지 않았습니다.')
    st.caption('전체: 판매처마다 자료가 있는 쪽 모델로 판정')
    with st.container(horizontal=True, key='kpi_valid'):
        st.metric('정밀도 (Precision)', f"{m['precision']:.2f}",
                  help='AI가 이상이라고 한 곳 중 실제로 이상 패턴이었던 비율')
        st.metric('재현율 (Recall)', f"{m['recall']:.2f}",
                  help='실제 이상 패턴 중 AI가 이상으로 잡은 비율')
        st.metric('F1 점수', f"{m['f1']:.2f}", help='정밀도와 재현율의 조화 평균')
    cm_col, model_col = st.columns([1, 1.4], gap='large')
    with cm_col:
        st.subheader('혼동행렬', anchor=False)
        st.table(pd.DataFrame(cm, index=['정답: 정상', '정답: 이상'], columns=['AI: 정상', 'AI: 이상']),
                 alt='가상 테스트 데이터 혼동행렬')
        st.caption(f'정상을 이상으로 본 곳(오탐) {cm[0, 1]}곳 · 이상을 놓친 곳(미탐) {cm[1, 0]}곳')
    with model_col:
        st.subheader('모델별 성능', anchor=False)
        st.dataframe(bundle.model_metrics.rename(columns={'테스트_수': '테스트 수', 'precision': 'Precision',
                                                          'recall': 'Recall', 'f1': 'F1'}),
                     hide_index=True, column_config={c: st.column_config.NumberColumn(format='%.2f')
                                                     for c in ('Precision', 'Recall', 'F1')},
                     alt='판매량 포함 모델과 판매량 미확보 모델의 정밀도·재현율·F1')
        st.caption('판매량이 없으면 초과 판매를 볼 수단이 없어 미확보 모델의 성능이 낮습니다. 판매 자료 확보가 중요한 이유입니다.')
    with st.container():
        st.subheader('패턴별 이상 판정 비율', anchor=False)
        bp = bundle.by_pattern.rename(columns={'pattern': '패턴'})
        st.dataframe(bp[['패턴', '정답', '테스트 수', 'AI 이상 판정', '판매량 확보 시 판정 비율', '판매량 미확보 시 판정 비율']],
                     hide_index=True,
                     column_config={c: st.column_config.ProgressColumn(min_value=0, max_value=1, format='percent')
                                    for c in ('판매량 확보 시 판정 비율', '판매량 미확보 시 판정 비율')},
                     alt='패턴별 AI 이상 판정 비율, 판매량이 없으면 초과 판매를 잡지 못함')
        st.caption('가상 테스트 데이터 기준. 정상 판매·정상 외부 매입은 낮을수록, 이상 패턴은 높을수록 좋습니다. 빈칸은 해당 사례가 없다는 뜻입니다.')

# ── 학습 과정 ──────────────────────────────────────────────────────────
with train_tab:
    d, m = bundle.data, bundle.metrics
    info_col, comp_col = st.columns([1, 1.3], gap='large')
    with info_col:
        st.subheader('모델 설정', anchor=False)
        st.table({
            '알고리즘': 'scikit-learn IsolationForest (비지도 학습) × 2',
            MODEL_KO['full']: ', '.join(FEATURE_KO[f] for f in FEATURES_FULL),
            MODEL_KO['nosales']: ', '.join(FEATURE_KO[f] for f in FEATURES_NOSALES),
            '나무 수': f'{N_TREES}그루',
            '이상 비율 (contamination)': f'{CONTAMINATION:.0%} · 점검 여력에 맞춘 운영값',
            '학습 / 테스트': f"{m['n_train']}곳 / {m['n_test']}곳 (테스트 {TEST_SIZE:.0%}, 패턴별 층화 분리)",
            '판매량 확보 비율 (가상)': f'{SALES_KNOWN_RATE:.0%}',
            'AI 이상 점수': f'100 / (1 + e^(decision_function / {SCORE_SCALE})) · 50점 = 이상 판정 경계',
            '난수 시드': str(SEED),
            '학습 횟수': '서버 시작 후 한 번 (st.cache_resource)',
        }, border='horizontal', alt='AI 모델 설정')
    with comp_col:
        st.subheader('가상 판매처 구성', anchor=False)
        st.caption('정답은 검증에만 쓰며 모델 입력이 아닙니다.')
        comp = d.pivot_table(index='pattern', columns='split', values='name', aggfunc='count').reindex(
            [p for p, _, _ in PATTERNS]).reset_index().rename(columns={'pattern': '패턴'})
        comp['정답'] = comp['패턴'].map({p: '이상' if l else '정상' for p, _, l in PATTERNS})
        st.dataframe(comp[['패턴', '정답', '학습', '테스트']], hide_index=True, alt='패턴별 학습·테스트 판매처 수')
    st.subheader('테스트 데이터 추론 예시', anchor=False)
    st.caption('predict: −1 = 이상치 · decision_function: 낮을수록 이상')
    sample = d[d['split'] == '테스트'].sort_values('decision').head(8)
    show = sample[['name', 'pattern', 'model'] + FEATURES_FULL + ['decision', 'ai_score', 'ai_anomaly']].assign(
        model=sample['model'].map(MODEL_KO)).rename(
        columns={'name': '판매처 (가상)', 'pattern': '정답 패턴 (입력 아님)', 'model': '사용한 모델',
                 'decision': 'decision_function', 'ai_score': 'AI 이상 점수', 'ai_anomaly': 'predict = −1', **FEATURE_KO})
    st.dataframe(show, hide_index=True, column_config={
        FEATURE_KO['sales_supply_ratio']: st.column_config.NumberColumn(format='%.2f배', help='빈칸 = 판매량 미확보'),
        FEATURE_KO['price_ratio']: st.column_config.NumberColumn(format='percent'),
        FEATURE_KO['pre_harvest_days']: st.column_config.NumberColumn(format='%d일'),
        'decision_function': st.column_config.NumberColumn(format='%.3f'),
    }, alt='테스트 데이터에서 이상 점수가 가장 높은 여덟 곳의 입력 변수와 모델 출력')
