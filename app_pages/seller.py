import pandas as pd
import streamlit as st

from ai_model import assess, get_bundle, priority_of, seller_table
from guard_data import (MAX_BOX_PER_HA, SALES_SOURCES, SMS_LOG, cap_of, checks, explain, field_map_svg,
                        grade_of, ranking, seller)
from staff_ui import AXIS, GRAY_LIGHT, GREEN, GREEN_LIGHT, RED, grade_badge, note_key

rank = ranking()
ids = list(rank['id'])
if st.session_state.get('focus_seller') not in ids:
    st.session_state.focus_seller = ids[0]


def pick_changed() -> None:
    st.session_state.focus_seller = st.session_state.seller_pick


with st.container(horizontal=True, vertical_alignment='center'):
    st.page_link('app_pages/dashboard.py', label='점검 순위로', icon=':material/arrow_back:')
    st.space('stretch')
    st.selectbox('판매처 선택', ids, index=ids.index(st.session_state.focus_seller), key='seller_pick',
                 format_func=lambda i: f"{rank.set_index('id').loc[i, '순위']}. {seller(i)['name']}",
                 on_change=pick_changed, label_visibility='collapsed', width=280)

s = seller(st.session_state.focus_seller)
sid, grade, cap = s['id'], grade_of(s), cap_of(s)
rank_no = int(rank.set_index('id').loc[sid, '순위'])

with st.container(horizontal=True, vertical_alignment='center'):
    st.title(s['name'], anchor=False, width='content')
    st.markdown(f'{grade_badge(grade)}　:gray[점검 순위 {rank_no}위]', width='content')
parcel = f"신고 필지 {s['parcel']} ({s['ha']}ha)" if s['parcel'] else '신고 필지 없음'
notice = '판매처에는 아직 알리지 않음' if grade == '우선 점검' else '판매처 소명 요청 가능'
st.caption(f"{s['channel']} · {s['area']} · {parcel} · {notice} · 가상 판매처")

# ── 규칙 판정 근거 ─────────────────────────────────────────────────────
with st.container(key=note_key(grade)):
    st.markdown(f"**규칙 판정 근거**  \n{explain(s)}")

# ── 네 가지 사실 대조 ─────────────────────────────────────────────────
st.subheader('사실 대조', anchor=False)
with st.container(horizontal=True, key='kpi_facts'):
    for c in checks(s):
        with st.container(gap='small'):
            tag = {True: ':green[일치]', False: ':red[**불일치**]', None: ':gray[확인 못 함]'}[c['ok']]
            st.markdown(f"**{c['name']}**　{tag}")
            st.markdown(f"#### {c['value']}")
            st.caption(c['what'])

# ── AI 모델 결과 (규칙과 따로) ─────────────────────────────────────────
bundle = get_bundle()
a = assess(bundle, s)
ai_rank = seller_table(bundle).set_index('id').loc[sid, '우선순위']
with st.container(horizontal=True, vertical_alignment='bottom'):
    st.subheader('AI 모델 결과', anchor=False, width='content')
    st.caption('IsolationForest · 가상 판매처 500곳으로 학습', width='content')
    st.space('stretch')
    st.page_link('app_pages/ai_lab.py', label='값을 바꿔 확인하기', icon=':material/arrow_forward:')
score_col, why_col = st.columns([1, 2.2], gap='large')
with score_col:
    st.metric('AI 이상 점수', f"{a['score']:.1f}",
              help='모델 원점수(decision_function)를 0~100으로 바꾼 값. 50점 이상이면 이상치(−1)로 예측')
    st.markdown((':red-badge[AI 이상]' if a['anomaly'] else ':gray-badge[AI 정상]')
                + f"　점검 우선순위 {ai_rank}위 ({priority_of(grade, a['score'])}점)")
    st.caption(f"사용한 모델: {a['model_ko']}")
with why_col:
    if a['reasons']:
        st.markdown('**주요 변수** · 그 값을 보통 수준으로 바꾸면 이상 점수가 내려가는 정도')
        st.dataframe(a['reasons'], hide_index=True, column_config={
            '기여': st.column_config.ProgressColumn('기여도', min_value=0,
                                                  max_value=max(r['기여'] for r in a['reasons']), format='%.3f')},
            alt=f"{s['name']} AI 이상 점수에 가장 크게 기여한 변수")
    else:
        st.markdown('입력 변수가 모두 학습 데이터의 보통 범위 안에 있습니다.')
st.caption('AI 이상 판정은 점검 순서를 정하는 참고 자료이며, 원산지 위반을 확정하지 않습니다.')

# ── 위성 필지 · 판매 기록 · 조치 ───────────────────────────────────────
st.space('small')
map_col, chart_col, act_col = st.columns([1, 1.1, 0.9], gap='large')
with map_col:
    st.subheader('신고 필지 위성 판독', anchor=False)
    if s['parcel']:
        st.html(field_map_svg(s))
        st.caption(f"{s['parcel'].rsplit(' ', 1)[0]} 일대 · 농림위성 판독 도식 · 빨간 테두리 = 판매처가 재배지로 적은 지번")
    else:
        st.markdown('판매처가 밭 지번을 적지 않았습니다. 매입 확인 문자로 사 온 밭부터 찾습니다.')

with chart_col:
    st.subheader('판매 기록과 필지 상한', anchor=False)
    parcel_cap = int(round((s['ha'] or 0) * MAX_BOX_PER_HA))
    if cap is None:
        st.markdown('밭 지번이 없어 필지 상한을 계산할 수 없습니다. 매입 확인 문자로 사 온 밭부터 찾습니다.')
    else:
        bars = pd.DataFrame({'항목': ['필지 상한', '판매 기록'],
                             '밭 생산 상한': [parcel_cap, 0], '확인된 외부 매입': [s['ext'], 0],
                             '판매 기록': [0, s['sales'] or 0]})
        over = (s['sales'] or 0) > cap
        st.echarts_chart({
            'dataset': {'source': bars},
            'legend': {'bottom': 0},
            'tooltip': {'trigger': 'axis', 'valueFormatter': '%,d상자'},
            'grid': {'left': 64, 'right': 16, 'top': 8, 'bottom': 40},
            'xAxis': {'type': 'value', **AXIS},
            'yAxis': {'type': 'category', 'inverse': True, **AXIS},
            'series': [
                {'type': 'bar', 'stack': 'cap', 'name': '밭 생산 상한', 'color': GRAY_LIGHT, 'barMaxWidth': 28,
                 'encode': {'y': '항목', 'x': '밭 생산 상한'}},
                {'type': 'bar', 'stack': 'cap', 'name': '확인된 외부 매입', 'color': GREEN_LIGHT, 'barMaxWidth': 28,
                 'encode': {'y': '항목', 'x': '확인된 외부 매입'}},
                {'type': 'bar', 'stack': 'cap', 'name': '판매 기록', 'color': RED if over else GREEN, 'barMaxWidth': 28,
                 'encode': {'y': '항목', 'x': '판매 기록'}},
            ],
        }, height=190, alt=(f"{s['name']} 판매 기록 {s['sales']:,}상자, 필지 상한 {cap:,}상자 "
                            + ('초과' if over else '안쪽')) if s['sales'] is not None
           else f"{s['name']} 필지 상한 {cap:,}상자, 판매량 미확보")
        st.caption(f"상자 · 판매 기록 출처: {s['sales_src']} · 가상 데이터" if s['sales'] is not None
                   else '상자 · 판매량 미확보 · 가상 데이터')
        if s['sales'] is None:
            st.warning('판매량 기록이 없어 물량 대조를 못 합니다. 소명 요청(판매 내역 제출)이나 시험구매로 확보합니다.')
    with st.expander('판매량 자료 출처'):
        for name, desc in SALES_SOURCES.items():
            st.markdown(f'- **{name}**: {desc}')

with act_col:
    st.subheader('조치', anchor=False)
    done = st.session_state.setdefault('actions', {})
    for label, kind in [('시험구매 요청', 'primary'), ('현장 점검 배정 (3반)', 'primary'),
                        ('농관원에 넘기기', 'primary'), ('이상 없음', 'secondary')]:
        if st.button(label, type=kind, width='stretch', key=f'act_{sid}_{label}'):
            done[sid] = label
    if sid in done:
        st.success(f"{done[sid]}(으)로 정했습니다. 점검 결과에 기록했습니다.")

    st.markdown('**자동 문자 이력**')
    logs = SMS_LOG[SMS_LOG['seller'] == sid]
    if s['parcel'] and s['reply']:
        st.markdown(f"09:12　지번 {s['parcel'].split()[-1]} 밭 주인에게 매입 확인 문자  \n"
                    f"09:30　답장 “{s['reply']}”"
                    + (' → :red[주소 도용 의심]' if s['reply'].startswith('2') else ' → 상한에 반영'))
    elif not logs.empty:
        for _, r in logs.iterrows():
            st.markdown(f"{r['시각']}　{r['종류']} · {r['받는 사람']}  \n:gray[{r['결과']}]")
    else:
        st.caption('보낸 문자가 없습니다.')
    if grade == '우선 점검':
        st.caption('판매처 소명 요청: 우선 점검 단계라 보내지 않음')
