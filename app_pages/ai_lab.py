from datetime import timedelta

import pandas as pd
import streamlit as st

from ai_model import (CONTAMINATION, FEATURE_KO, FEATURES_FULL, FEATURES_NOSALES, MODEL_KO, N_TREES, PATTERNS,
                      SALES_KNOWN_RATE, SCORE_SCALE, SEED, TEST_SIZE, assess, features_of, fmt_feature, get_bundle,
                      priority_of, rank_if)
from guard_data import AS_OF, MARKET_PRICE, MAX_BOX_PER_HA, SELLERS, grade_of, mismatches
from staff_ui import grade_badge, page_head

bundle = get_bundle()
page_head('AI 모델 검증', f"IsolationForest 비지도 학습 · 가상 판매처 {len(bundle.data)}곳으로 학습")
st.markdown('BET CHU에 적용된 AI 모델의 작동 방식과 성능을 확인하는 기술 검증 공간입니다.')
st.warning('학습·검증 데이터는 모두 시연용 가상 판매처입니다. AI 이상 점수는 위반 확률이 아니라 점검 순서를 정하는 '
           '참고 점수이며, 원산지 위반을 확정하지 않습니다. 최종 판단은 점검반의 사실 확인으로 합니다.')

demo_tab, valid_tab, train_tab = st.tabs(['실시간 시뮬레이션', '모델 성능', '학습 정보'])

# ── 시연용 판매처와 시나리오 ───────────────────────────────────────────
# 시연용 판매처는 판매처 목록(SELLERS)에 넣지 않는 별도 가상 판매처입니다. 입력을 바꿔도 대시보드 자료는 그대로예요.
DEMO_ID = 'demo'
DEMO_HARVEST = AS_OF - timedelta(days=20)
DEMO = dict(id=DEMO_ID, name='시연용 판매처', channel='시연용', area='관내', ha=5000 / MAX_BOX_PER_HA,
            parcel='시연용 필지 1', jimok='전', sat='수확 완료', harvest=DEMO_HARVEST,
            sale_start=DEMO_HARVEST + timedelta(days=3), sales=3500, sales_src='시연 입력', price=MARKET_PRICE,
            origin='해남', ext=0, owner=None, reply=None, next='—')
NORMAL = dict(cap=5000, ext=0, price=MARKET_PRICE, has_sales=True, sales=3500, pre=0)
PRESETS = {   # 입력값만 정합니다. 결과는 모두 학습된 모델이 계산합니다.
    '정상 판매': NORMAL,
    '공급량 초과 판매': dict(NORMAL, sales=14000),
    '정상 외부 매입 반영': dict(NORMAL, ext=15000, sales=14000),
    '판매량 미확보': dict(NORMAL, has_sales=False),
}
FIELDS = ('cap', 'ext', 'price', 'has_sales', 'sales', 'pre')
SELLER_BY_ID = {DEMO_ID: DEMO} | {s['id']: s for s in SELLERS}


def start_values(s: dict) -> dict:
    """판매처의 원래 자료를 입력칸 값으로."""
    if s['id'] == DEMO_ID:
        return dict(NORMAL)
    return dict(cap=int(round((s['ha'] or 0) * MAX_BOX_PER_HA)), ext=int(s['ext']), price=int(s['price']),
                has_sales=s['sales'] is not None, sales=int(s['sales'] or 0),
                pre=int(features_of(s)['pre_harvest_days']))


def apply_inputs(s: dict, v: dict) -> dict:
    """입력값으로 판매처 사실을 새로 만듭니다 (복사본 · 원본은 그대로)."""
    out = dict(s, ha=v['cap'] / MAX_BOX_PER_HA if (v['cap'] or s['ha'] is not None) else None,
               ext=v['ext'], price=v['price'], sales=v['sales'] if v['has_sales'] else None)
    if v['pre'] != int(features_of(s)['pre_harvest_days']):
        if s['sat'] == '수확 전':
            out['sale_start'] = AS_OF - timedelta(days=v['pre'])
        else:
            out['harvest'] = s['harvest'] or AS_OF - timedelta(days=10)
            out['sat'] = '수확 완료'
            out['sale_start'] = out['harvest'] + (timedelta(days=-v['pre']) if v['pre'] else timedelta(days=3))
    return out


def set_inputs(sid: str, values: dict) -> None:
    for f in FIELDS:
        st.session_state[f'lab_{sid}_{f}'] = values[f]


def load_preset(name: str) -> None:
    st.session_state.lab_seller = DEMO_ID
    set_inputs(DEMO_ID, PRESETS[name])
    st.session_state.lab_preset = name


def reset_inputs() -> None:
    sid = st.session_state.lab_seller
    set_inputs(sid, start_values(SELLER_BY_ID[sid]))
    st.session_state.lab_preset = None


def ratio_text(v: dict) -> str:
    supply = v['cap'] + v['ext']
    if not v['has_sales']:
        return '판매량 미확보 → 판매율을 계산하지 않고 판매량 미확보 모델로 추론'
    return (f"공급 가능 물량 = 밭 상한 {v['cap']:,} + 확인된 외부 매입 {v['ext']:,} = {supply:,}상자 · "
            f"판매량 {v['sales']:,}상자 → 공급 대비 판매율 {v['sales'] / max(supply, 1):.0%}")


# ── 실시간 시뮬레이션 ────────────────────────────────────────────────────────
with demo_tab:
    st.markdown('**시나리오 불러오기** · 버튼은 입력값만 바꾸고, 결과는 학습된 모델이 그때 계산합니다.')
    with st.container(horizontal=True):
        for name in PRESETS:
            st.button(name, on_click=load_preset, args=(name,), key=f'preset_{name}',
                      type='primary' if st.session_state.get('lab_preset') == name else 'secondary')
        st.button('입력값 초기화', icon=':material/restart_alt:', on_click=reset_inputs, key='preset_reset')

    st.session_state.setdefault('lab_seller', DEMO_ID)
    sid = st.selectbox('판매처', list(SELLER_BY_ID), key='lab_seller',
                       format_func=lambda i: ('시연용 판매처 (목록에 없는 가상 판매처)' if i == DEMO_ID
                                              else f"{SELLER_BY_ID[i]['name']} (판매처 목록)"),
                       width=360)
    base = SELLER_BY_ID[sid]
    start = start_values(base)
    for f in FIELDS:                                   # 입력칸 값은 session_state 한 곳에서만 관리
        st.session_state.setdefault(f'lab_{sid}_{f}', start[f])
    key = lambda f: f'lab_{sid}_{f}'

    with st.container(horizontal=True, vertical_alignment='bottom'):
        st.number_input('밭 생산 상한 (상자)', 0, 100000, step=500, key=key('cap'),
                        help='신고 필지 면적 × ha당 최대 4,500상자')
        st.number_input('외부 매입량 (상자)', 0, 100000, step=500, key=key('ext'),
                        help='매입 확인 문자로 확인된, 다른 농가에서 사 온 양. 공급 가능 물량에 더해집니다.')
        st.number_input('판매 가격 (원/20kg)', 5000, 100000, step=500, key=key('price'),
                        help=f'상품 페이지 공개 가격 · 기준 시세 {MARKET_PRICE:,}원 (가상)')
    with st.container(horizontal=True, vertical_alignment='bottom'):
        has_sales = st.toggle('판매량 기록 있음', key=key('has_sales'),
                              help='해남미소·농협 기록이나 판매처 제출 자료가 있을 때만 켭니다.')
        st.number_input('판매량 (상자)', 0, 100000, step=500, key=key('sales'), disabled=not has_sales,
                        help='판매량 기록이 없으면 이 값은 추론에 쓰지 않습니다.')
        st.slider('수확 전 판매 일수', 0, 30, key=key('pre'),
                  help='밭 수확일보다 먼저 상품 판매(등록·출고)를 시작한 날 수')

    v = {f: st.session_state[key(f)] for f in FIELDS}
    st.caption(ratio_text(v))

    # 원래 값과 바꾼 값을 같은 모델로 추론 (원본 판매처 자료는 바꾸지 않음)
    changed = apply_inputs(base, v)
    before, after = assess(bundle, base), assess(bundle, changed)
    g0, g1 = grade_of(base), grade_of(changed)
    p0, p1 = priority_of(g0, before['score']), priority_of(g1, after['score'])
    (r0, _), (r1, total) = rank_if(bundle, base, p0), rank_if(bundle, changed, p1)

    st.subheader('추론 결과', anchor=False)
    with st.container(horizontal=True, key='kpi_lab'):
        st.metric('AI 이상 점수', f"{after['score']:.1f}", round(after['score'] - before['score'], 1),
                  delta_color='inverse', delta_description='원래 값 대비',
                  help='0~100. 모델 원점수를 바꾼 값으로, 50점 이상이면 이상 판정입니다. 위반 확률이 아닙니다.')
        st.metric('모델 원점수', f"{after['decision']:+.3f}", round(after['decision'] - before['decision'], 3),
                  help='decision_function 값. 0보다 작으면 이상(predict = −1). 낮을수록 더 드문 패턴입니다.')
        st.metric('AI 판정', '이상' if after['anomaly'] else '정상',
                  delta=('바뀜' if after['anomaly'] != before['anomaly'] else '그대로'), delta_color='off',
                  delta_arrow='off')
        st.metric('점검 우선순위', f'{r1}위 / {total}곳', r0 - r1,
                  delta_description='순위 올라감(+) · 내려감(−)',
                  help='판매처 목록에 이 판매처를 넣었을 때의 순위. 우선순위 점수 = 규칙 등급 점수 50% + AI 이상 점수 50%')
    st.caption(f"사용한 모델: **{after['model_ko']}**"
               + (' · 판매량이 없어 판매량을 0으로 두지 않고, 판매량 없이 학습한 모델로 추론했습니다.'
                  if after['model'] == 'nosales' else '')
               + f" · 우선순위 점수 {p1}점 (규칙 {g1} + AI {after['score']:.1f}점)")

    rule_col, ai_col = st.columns(2, gap='large')
    with rule_col:
        st.markdown('**규칙 판정** (사실 대조)')
        st.markdown(f'원래 {grade_badge(g0)} → 지금 {grade_badge(g1)} · 사실 불일치 {mismatches(changed)} / 4')
        st.caption('규칙은 필지 상한·수확 시기·주소·표시 문구를 맞춰 보고, 판매 가격은 보지 않습니다. '
                   '판매량이 없으면 물량 대조는 ‘확인 못 함’으로 남습니다.')
    with ai_col:
        st.markdown('**모델 입력 변수**')
        cols = FEATURES_FULL if after['model'] == 'full' else FEATURES_NOSALES
        st.dataframe(pd.DataFrame({
            '입력 변수': [FEATURE_KO[f] for f in FEATURES_FULL],
            '원래': [fmt_feature(f, before['features'][f]) for f in FEATURES_FULL],
            '지금': [fmt_feature(f, after['features'][f]) for f in FEATURES_FULL],
            '학습 데이터 중앙값': [fmt_feature(f, bundle.medians[f]) for f in FEATURES_FULL],
            '이번 추론에 사용': ['사용' if f in cols else '사용 안 함' for f in FEATURES_FULL],
        }), hide_index=True, alt='모델 입력 변수의 원래 값과 바꾼 값, 학습 데이터 중앙값')
        if after['reasons']:
            st.markdown('주요 변수: ' + ', '.join(f"**{r['변수']}** {r['값']}" for r in after['reasons'][:2]))
        st.caption('모델 입력에서 판매율은 0.5배 아래, 가격은 시세 100% 위를 잘라 넣습니다. '
                   '적게 팔거나 비싸게 판 것은 의심할 일이 아니기 때문입니다.')

    st.subheader('네 가지 시나리오 한눈에', anchor=False)
    st.caption('시연용 판매처에 각 시나리오 입력을 넣고 같은 모델로 추론한 결과입니다 (판매 가격 시세, 수확 전 판매 0일).')
    rows = []
    for name, pv in PRESETS.items():
        s = apply_inputs(DEMO, pv)
        a, g = assess(bundle, s), grade_of(s)
        rank, n = rank_if(bundle, s, priority_of(g, a['score']))
        rows.append({'시나리오': name, '밭 상한': pv['cap'], '외부 매입': pv['ext'],
                     '판매량': f"{pv['sales']:,}" if pv['has_sales'] else '미확보',
                     '공급 대비 판매율': fmt_feature('sales_supply_ratio', a['features']['sales_supply_ratio']),
                     '사용 모델': a['model_ko'], '모델 원점수': round(a['decision'], 3), 'AI 이상 점수': a['score'],
                     'AI 판정': '이상' if a['anomaly'] else '정상', '규칙 등급': g, '점검 우선순위': f'{rank}위 / {n}곳'})
    st.dataframe(pd.DataFrame(rows), hide_index=True, column_config={
        '밭 상한': st.column_config.NumberColumn(format='%,d'),
        '외부 매입': st.column_config.NumberColumn(format='%,d'),
        '모델 원점수': st.column_config.NumberColumn(format='%+.3f'),
        'AI 이상 점수': st.column_config.NumberColumn(format='%.1f'),
    }, alt='정상 판매, 초과 판매, 외부 매입 반영, 판매량 미확보 네 시나리오의 실제 추론 결과')

# ── 모델 성능 ──────────────────────────────────────────────────────────
with valid_tab:
    m, cm, ck = bundle.metrics, bundle.cm, bundle.checks
    st.info(f"학습에 쓰지 않은 가상 테스트 데이터 {m['n_test']}곳에서, 모델의 실제 예측값(predict)과 정답 라벨을 비교해 "
            '계산한 가상 시나리오 검증 결과입니다. 실제 원산지 위반 탐지 정확도가 아닙니다.')

    st.subheader('정답 라벨과 데이터 분리', anchor=False)
    lab_col, leak_col = st.columns([1.3, 1], gap='large')
    with lab_col:
        st.dataframe(pd.DataFrame([{'정답 라벨': '이상 (1)' if l else '정상 (0)', '패턴': p, '전체 수': n}
                                   for p, n, l in PATTERNS]), hide_index=True,
                     alt='가상 판매처 패턴별 정답 라벨')
        st.caption('정답 라벨은 가상 데이터를 만들 때 붙인 것이며, 검증에만 쓰고 모델 입력에는 넣지 않습니다.')
    with leak_col:
        st.table({
            '학습 / 테스트': f"{m['n_train']}곳 / {m['n_test']}곳 (패턴별 층화 분리)",
            '학습·테스트 겹침': f"{ck['overlap']}곳",
            '모델 입력에 정답·패턴 포함': '없음' if not ck['label_in_features'] else '있음 (오류)',
            MODEL_KO['full'] + ' 입력': ', '.join(FEATURE_KO[c] for c in ck['features']['full']),
            MODEL_KO['nosales'] + ' 입력': ', '.join(FEATURE_KO[c] for c in ck['features']['nosales']),
        }, border='horizontal', alt='데이터 누수 점검 결과')
        st.caption('입력 변수 목록은 학습된 모델에 실제로 들어간 열(feature_names_in_)에서 읽었습니다.')

    st.subheader('전체 성능', anchor=False)
    st.caption('판매처마다 자료가 있는 쪽 모델로 판정한 결과 · 이상(1)을 양성으로 계산')
    with st.container(horizontal=True, key='kpi_valid'):
        st.metric('정밀도 (Precision)', f"{m['precision']:.2f}", help='AI가 이상이라고 한 곳 중 정답도 이상인 비율')
        st.metric('재현율 (Recall)', f"{m['recall']:.2f}", help='정답이 이상인 곳 중 AI가 이상으로 잡은 비율')
        st.metric('F1 점수', f"{m['f1']:.2f}", help='정밀도와 재현율의 조화 평균')
        st.metric('정확도 (Accuracy)', f"{m['accuracy']:.2f}",
                  help='전체 중 맞힌 비율. 정상이 대부분이라 이 값만 보면 성능이 좋아 보일 수 있습니다.')

    def cm_table(c) -> pd.DataFrame:
        return pd.DataFrame(c, index=['실제 정상 (0)', '실제 이상 (1)'], columns=['예측 정상', '예측 이상'])

    st.subheader('혼동행렬', anchor=False)
    st.caption('행 = 실제값 (정답 라벨) · 열 = 예측값 (AI 판정)')
    for col, (title, c) in zip(st.columns(3, gap='large'),
                               [('전체', cm), (MODEL_KO['full'], bundle.model_cm['full']),
                                (MODEL_KO['nosales'], bundle.model_cm['nosales'])]):
        with col:
            st.markdown(f'**{title}**')
            st.table(cm_table(c), alt=f'{title} 혼동행렬')
            st.caption(f'오탐(정상을 이상으로) {c[0, 1]}곳 · 미탐(이상을 정상으로) {c[1, 0]}곳')

    st.subheader('모델별 성능', anchor=False)
    st.dataframe(bundle.model_metrics.rename(columns={'테스트_수': '테스트 수', '정답_이상': '정답 이상 수',
                                                      'precision': '정밀도', 'recall': '재현율', 'f1': 'F1',
                                                      'accuracy': '정확도'}),
                 hide_index=True, column_config={c: st.column_config.NumberColumn(format='%.2f')
                                                 for c in ('정밀도', '재현율', 'F1', '정확도')},
                 alt='판매량 포함 모델과 판매량 미확보 모델의 정밀도·재현율·F1·정확도')
    bp = bundle.by_pattern.set_index('pattern')
    over_nosales = bp.loc['초과 판매', '판매량 미확보 시 판정 비율']
    st.warning('판매량 미확보 모델은 판매량을 입력으로 받지 않습니다. 그래서 초과 판매처럼 물량과 관련된 이상은 '
               '원리상 잡을 수 없고, 수확 전 판매와 지나친 저가만 볼 수 있습니다'
               + (f' (가상 테스트에서 판매량이 없는 초과 판매를 이상으로 본 비율 {over_nosales:.0%}).'
                  if pd.notna(over_nosales) else '.'))

    st.subheader('패턴별 이상 판정 비율', anchor=False)
    bpt = bundle.by_pattern.rename(columns={'pattern': '패턴'})
    st.dataframe(bpt[['패턴', '정답', '테스트 수', 'AI 이상 판정', '판매량 확보 시 판정 비율', '판매량 미확보 시 판정 비율']],
                 hide_index=True,
                 column_config={c: st.column_config.ProgressColumn(min_value=0, max_value=1, format='percent')
                                for c in ('판매량 확보 시 판정 비율', '판매량 미확보 시 판정 비율')},
                 alt='패턴별 AI 이상 판정 비율')
    st.caption('가상 테스트 데이터 기준. 정상 패턴은 낮을수록, 이상 패턴은 높을수록 좋습니다. '
               '할인 판매·대량 판매처럼 정상이지만 드문 경우는 이상으로 잡히기도 합니다(오탐). 빈칸은 해당 사례가 없다는 뜻입니다.')

# ── 학습 정보 ──────────────────────────────────────────────────────────
with train_tab:
    d, m = bundle.data, bundle.metrics
    info_col, comp_col = st.columns([1, 1.3], gap='large')
    with info_col:
        st.subheader('모델 설정', anchor=False)
        st.table({
            '알고리즘': 'scikit-learn IsolationForest (비지도 학습) × 2',
            MODEL_KO['full']: ', '.join(FEATURE_KO[f] for f in FEATURES_FULL)
            + f" · 학습 {bundle.checks['n_train_full']}곳 (판매량 있는 학습 데이터)",
            MODEL_KO['nosales']: ', '.join(FEATURE_KO[f] for f in FEATURES_NOSALES)
            + f" · 학습 {bundle.checks['n_train_nosales']}곳",
            '나무 수 (n_estimators)': f'{N_TREES}그루',
            '이상 비율 (contamination)': f'{CONTAMINATION:.0%} · 점검 여력에 맞춘 운영값',
            '학습 / 테스트': f"{m['n_train']}곳 / {m['n_test']}곳 (테스트 {TEST_SIZE:.0%}, 패턴별 층화 분리)",
            '판매량 확보 비율 (가상)': f'{SALES_KNOWN_RATE:.0%}',
            'AI 이상 점수': f'100 / (1 + e^(decision_function / {SCORE_SCALE})) · 50점 = 이상 판정 경계',
            '난수 시드 (random_state)': f'{SEED} · 같은 입력이면 항상 같은 결과',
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
    st.caption('predict: −1 = 이상 · decision_function: 낮을수록 이상 · 원점수가 가장 낮은 8곳')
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
