import streamlit as st

from ai_model import assess, get_bundle, priority_of, seller_table
import pandas as pd

from guard_data import (MAX_BOX_PER_HA, SALES_SOURCES, SMS_LOG, cap_of, checks, explain, field_map_svg,
                        grade_of, ranking, seller)
from staff_ui import grade_badge, style

style()
rank = ranking()
ids = list(rank['id'])
if st.session_state.get('focus_seller') not in ids:
    st.session_state.focus_seller = ids[0]


def pick_changed() -> None:
    st.session_state.focus_seller = st.session_state.seller_pick


with st.container(horizontal=True, vertical_alignment='center'):
    st.page_link('app_pages/dashboard.py', label='의심 순위로', icon=':material/arrow_back:')
    st.space('stretch')
    st.selectbox('판매처 고르기', ids, index=ids.index(st.session_state.focus_seller), key='seller_pick',
                 format_func=lambda i: f"{rank.set_index('id').loc[i, '순위']}순위 · {seller(i)['name']}",
                 on_change=pick_changed, label_visibility='collapsed', width=280)

s = seller(st.session_state.focus_seller)
sid, grade, cap = s['id'], grade_of(s), cap_of(s)
rank_no = int(rank.set_index('id').loc[sid, '순위'])

with st.container(horizontal=True, vertical_alignment='center'):
    st.title(s['name'], anchor=False, width='content')
    st.markdown(f'{grade_badge(grade)} :gray[{rank_no}순위 · 가상 판매처]', width='content')
with st.container(horizontal=True):
    parcel = f"신고 필지 {s['parcel']} ({s['ha']}ha)" if s['parcel'] else '신고 필지 없음'
    st.caption(f"{s['channel']} · {s['area']} · {parcel}")
    st.space('stretch')
    st.caption('판매처 본인에게는 아직 알리지 않음' if grade == '우선 점검' else '판매처 소명 요청 가능',
               width='content')

# ── 규칙 판정 근거 (사실 대조) ─────────────────────────────────────────
with st.container(key='ai_note', horizontal=True, vertical_alignment='center'):
    st.markdown(':green-badge[규칙 판정 근거]', width='content')
    st.markdown(explain(s))
st.caption('아래 네 가지 사실 대조 결과를 문장으로 정리했어요. AI 모델 결과는 그 아래에 따로 보여 드려요.')

# ── 네 가지 사실 ───────────────────────────────────────────────────────
for col, c in zip(st.columns(4), checks(s)):
    with col.container(border=True, height='stretch'):
        tag = {True: ':green[일치]', False: ':red[**불일치**]', None: ':gray[확인 못 함]'}[c['ok']]
        with st.container(horizontal=True):
            st.markdown(f"**{c['name']}**")
            st.markdown(tag, width='content')
        st.caption(c['what'])
        st.markdown(f"#### {c['value']}")

# ── AI 모델 결과 (규칙과 별도) ─────────────────────────────────────────
bundle = get_bundle()
a = assess(bundle, s)
ai_rank = seller_table(bundle).set_index('id').loc[sid, '우선순위']
with st.container(border=True):
    with st.container(horizontal=True, vertical_alignment='center'):
        st.markdown('**:material/neurology: AI 모델 결과** · IsolationForest (가상 판매처 500곳으로 학습)')
        st.page_link('app_pages/ai_lab.py', label='값을 바꿔 시연하기', icon=':material/science:')
    score_col, why_col = st.columns([1, 2.2], gap='large')
    with score_col:
        st.metric('AI 이상 점수', f"{a['score']:.1f}",
                  help='decision_function을 0~100으로 바꾼 값. 50점 이상이면 모델이 이상치(−1)로 예측')
        st.markdown((':red-badge[AI 이상치]' if a['anomaly'] else ':green-badge[AI 정상]')
                    + f" :gray-badge[점검 우선순위 {ai_rank}위 · {priority_of(grade, a['score'])}점]")
        st.caption(f"사용한 모델: {a['model_ko']}")
    with why_col:
        if a['reasons']:
            st.markdown('**AI 주요 이상 변수** (그 값을 보통 수준으로 바꾸면 이상 점수가 내려가는 정도)')
            st.dataframe(a['reasons'], hide_index=True, column_config={
                '기여': st.column_config.ProgressColumn('기여도', min_value=0,
                                                      max_value=max(r['기여'] for r in a['reasons']), format='%.3f')},
                alt=f"{s['name']} AI 이상 점수에 가장 크게 기여한 변수")
        else:
            st.markdown('입력 변수가 모두 학습 데이터의 보통 범위 안이에요.')
    st.caption('AI 이상치는 ‘점검해 볼 만한 곳’이라는 뜻이며 원산지 위반 확정이 아닙니다.')

# ── 위성 필지 · 판매 기록 · 조치 ───────────────────────────────────────
map_col, chart_col, act_col = st.columns(3)
with map_col.container(border=True, height='stretch'):
    st.markdown('**위성으로 본 신고 필지**')
    if s['parcel']:
        st.caption(f"{s['parcel'].rsplit(' ', 1)[0]} 일대 · 농림위성 판독 (도식)")
        st.html(field_map_svg(s))
        st.markdown(':red[**빨간 테두리**] = 판매처가 ‘우리 배추밭’이라 적은 지번')
    else:
        st.info('판매처가 밭 지번을 적지 않았어요. 매입 확인 문자로 사 온 밭을 먼저 찾습니다.')

with chart_col.container(border=True, height='stretch'):
    st.markdown('**판매 기록 vs 필지 상한**')
    parcel_cap = int(round((s['ha'] or 0) * MAX_BOX_PER_HA))
    if cap is None:
        st.info('판매처가 밭 지번을 적지 않아 필지 상한을 계산할 수 없어요. 매입 확인 문자로 사 온 밭을 먼저 찾습니다.')
    else:
        bars = pd.DataFrame({'항목': ['필지 상한', '판매 기록'],
                             '밭 생산 상한': [parcel_cap, 0], '확인된 외부 매입': [s['ext'], 0],
                             '판매 기록': [0, s['sales'] or 0]})
        st.caption(f"상자 · {s['sales_src']} · 가상 데이터" if s['sales'] is not None
                   else '상자 · 판매량 미확보 · 가상 데이터')
        st.echarts_chart({
            'dataset': {'source': bars},
            'legend': {'bottom': 0},
            'tooltip': {'trigger': 'axis', 'valueFormatter': '%,d상자'},
            'grid': {'left': 70, 'right': 20, 'top': 10, 'bottom': 40},
            'xAxis': {'type': 'value'},
            'yAxis': {'type': 'category', 'inverse': True},
            'series': [
                {'type': 'bar', 'stack': 'cap', 'name': '밭 생산 상한', 'color': '#9CB5A3', 'encode': {'y': '항목', 'x': '밭 생산 상한'}},
                {'type': 'bar', 'stack': 'cap', 'name': '확인된 외부 매입', 'color': '#A8C545', 'encode': {'y': '항목', 'x': '확인된 외부 매입'}},
                {'type': 'bar', 'stack': 'cap', 'name': '판매 기록', 'color': '#B03A2E' if (s['sales'] or 0) > cap else '#1F6B3F',
                 'encode': {'y': '항목', 'x': '판매 기록'}},
            ],
        }, height=200, alt=(f"{s['name']} 판매 기록 {s['sales']:,}상자, 필지 상한 {cap:,}상자 "
                            + ('초과' if s['sales'] > cap else '안쪽')) if s['sales'] is not None
           else f"{s['name']} 필지 상한 {cap:,}상자, 판매량 미확보")
        if s['sales'] is None:
            st.warning('판매량 기록이 없어 물량 대조를 못 해요. 소명 요청(판매 내역 제출)이나 시험구매로 확보합니다.',
                       icon=':material/help:')
    with st.expander('판매량은 어디서 오나요?'):
        for name, desc in SALES_SOURCES.items():
            st.markdown(f'- **{name}**: {desc}')

with act_col.container(border=True, height='stretch'):
    st.markdown('**조치**')
    done = st.session_state.setdefault('actions', {})
    for label, kind in [('시험구매 요청', 'primary'), ('현장 점검 배정 → 3반', 'primary'),
                        ('농관원에 넘기기', 'primary'), ('이상 없음', 'secondary')]:
        if st.button(label, type=kind, width='stretch', key=f'act_{sid}_{label}'):
            done[sid] = label
    if sid in done:
        st.success(f"**{done[sid]}**(으)로 정했어요. 점검 결과에 기록했습니다.")
    st.divider()
    st.markdown('**자동 문자 이력**')
    logs = SMS_LOG[SMS_LOG['seller'] == sid]
    if s['parcel'] and s['reply']:
        st.markdown(f"`09:12` 지번 {s['parcel'].split()[-1]} 소유 농가에 매입 확인 문자  \n"
                    f"`09:30` 답장 “{s['reply']}”"
                    + (' → :red[**주소 도용 의심**] 추가' if s['reply'].startswith('2') else ' → 상한에 반영'))
    elif not logs.empty:
        for _, r in logs.iterrows():
            st.markdown(f"`{r['시각']}` {r['종류']} → {r['받는 사람']}  \n:gray[{r['결과']}]")
    else:
        st.caption('아직 보낸 문자가 없어요.')
    if grade == '우선 점검':
        st.caption('— 판매처 소명 요청: 우선 점검이라 보내지 않음')
