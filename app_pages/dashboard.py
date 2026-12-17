import streamlit as st

from ai_model import get_bundle, seller_table
from guard_data import GRADE_COLORS, GRADES, KPI, MARKET_PRICE, SELLERS, SMS_LOG, ranking, season_curve
from staff_ui import AXIS, GRAY_LIGHT, GREEN, RED, as_of_text, page_head

rank = ranking()
top = int((rank['등급'] == '우선 점검').sum())
ask = int((rank['등급'] == '확인 요청').sum())
known = sum(s['sales'] is not None for s in SELLERS)

page_head('대시보드', f"2026 김장철 절임배추 · 모니터링 판매처 {KPI['monitored']:,}곳 · {as_of_text()}")

# ── 핵심 숫자 ──────────────────────────────────────────────────────────
with st.container(horizontal=True, key='kpi_dash'):
    st.metric('우선 점검', f'{top}곳', help=f"사실 불일치 2개 이상. 위성으로 확인 못 한 {KPI['unseen']}곳은 순위에서 뺐습니다.")
    st.metric('확인 요청', f'{ask}곳', help='불일치 1개 또는 필지 정보 없음')
    st.metric('판매량 확보', f'{known} / {len(SELLERS)}곳', help='해남미소·농협 기록 또는 판매처 제출 자료가 있는 곳. 나머지는 물량 대조를 못 합니다.')
    st.metric('오늘 자동 문자', f"{KPI['sms_today']}건", help=KPI['sms_split'])
    st.metric('해남 생산 상한 (위성)', f"{KPI['cap']} 상자", help=f"수확 완료 필지 기준 {KPI['harvested']} 상자")

left, right = st.columns([2.3, 1], gap='large')

# ── 판매처 점검 순위 (규칙 기반) ───────────────────────────────────────
with left:
    st.subheader('판매처 점검 순위', anchor=False)
    with st.container(horizontal=True, vertical_alignment='bottom'):
        where = st.segmented_control('지역', ['전체', '관내', '관외 온라인'], default='전체', required=True,
                                     key='rank_area')
        query = st.text_input('판매처 검색', placeholder='이름 일부 입력', key='rank_query', width=240)
    view = rank if where == '전체' else rank[rank['지역'] == where]
    if query.strip():
        view = view[view['판매처'].str.contains(query.strip(), regex=False)]
    view = view.assign(등급=view['등급'].map(lambda g: [g]), 상세=':material/arrow_forward: 보기').reset_index(drop=True)
    st.dataframe(
        view.drop(columns=['id', '지역']), hide_index=True, key='rank_table',
        column_config={
            '순위': st.column_config.NumberColumn(width=50, pinned=True),
            '판매처': st.column_config.TextColumn('판매처', pinned=True),
            '등급': st.column_config.MultiselectColumn('등급', options=GRADES, color=GRADE_COLORS),
            '불일치': st.column_config.TextColumn('사실 불일치', help='물량·수확 시기·농장 주소·표시 문구 중 맞지 않는 수'),
            '판매량': st.column_config.TextColumn('판매량', help='확보된 판매 기록만 표시합니다. 없으면 미확보 (어림하지 않음)'),
            '출처': st.column_config.TextColumn('판매량 출처'),
            '필지상한': st.column_config.TextColumn('필지 상한', help='신고 필지 면적 × ha당 최대 4,500상자 + 확인된 외부 매입'),
            '다음조치': st.column_config.TextColumn('다음 조치'),
            '상세': st.column_config.ButtonColumn('상세', key='rank_click', type='secondary', pinned=True),
        },
        column_order=['순위', '상세', '판매처', '등급', '불일치', '판매량', '출처', '필지상한', '채널', '다음조치'],
        alt='판매처 점검 순위: 판매 기록이 필지 상한을 넘거나 사실이 맞지 않는 판매처가 위에 옴',
    )
    click = st.session_state.get('rank_click')
    if click is not None:
        st.session_state.focus_seller = view.loc[click.row, 'id']
        st.switch_page('app_pages/seller.py')
    st.caption('규칙 기반 순위입니다. 판매처에는 우선 점검이 끝나기 전까지 알리지 않습니다.')

# ── 위성 수확 판독, 최근 자동 문자 ───────────────────────────────────
with right:
    st.subheader('위성 수확 판독', anchor=False)
    curve = season_curve()
    curve['날짜'] = curve['날짜'].dt.strftime('%m/%d')
    st.echarts_chart({
        'dataset': {'source': curve},
        'tooltip': {'trigger': 'axis', 'valueFormatter': '%,d만 상자'},
        'grid': {'left': 40, 'right': 12, 'top': 16, 'bottom': 28},
        'xAxis': {'type': 'category', 'boundaryGap': False, **AXIS},
        'yAxis': {'type': 'value', **AXIS},
        'series': [{'type': 'line', 'name': '위성 수확량', 'color': GREEN, 'showSymbol': False,
                    'lineStyle': {'width': 2.5}, 'areaStyle': {'opacity': 0.1},
                    'encode': {'x': '날짜', 'y': '위성 수확량'}}],
    }, height=220, alt='해남 위성 수확 판독 누적이 12월 1일까지 248만 상자로 늘어남')
    st.caption('누적 · 만 상자 · 농림위성 판독. 해남 전체 판매량은 확보할 자료가 없어 그리지 않습니다.')

    with st.container(horizontal=True, vertical_alignment='bottom'):
        st.subheader('최근 자동 문자', anchor=False, width='content')
        st.space('stretch')
        st.page_link('app_pages/sms.py', label='전체 보기', icon=':material/arrow_forward:')
    for _, r in SMS_LOG.head(3).iterrows():
        st.markdown(f"{r['시각']}　**{r['종류']}** · {r['받는 사람']}  \n:gray[{r['결과']}]")

# ── AI 이상 탐지 (규칙과 따로 계산) ────────────────────────────────────
bundle = get_bundle()
ai = seller_table(bundle)
n_ai = int((ai['AI판정'] == '이상').sum())

st.space('medium')
st.header('AI 이상 탐지', anchor=False)
st.caption(f'IsolationForest 모델 · 가상 판매처 {len(bundle.data)}곳으로 학습한 시연용 모델입니다. '
           'AI 이상 판정은 점검 순서를 정하는 참고 자료이며, 원산지 위반을 확정하지 않습니다.')

with st.container(horizontal=True, key='kpi_ai'):
    st.metric('AI 이상 판정', f'{n_ai}곳', help=f'목록 {len(ai)}곳 중 모델이 이상치(−1)로 예측한 곳')
    st.metric('규칙 · AI 모두 점검', f"{int((ai['비교'] == '둘 다 점검').sum())}곳")
    st.metric('규칙만 점검', f"{int((ai['비교'] == '규칙만 점검').sum())}곳",
              help='표시 문구처럼 AI 입력 변수에 없는 사실은 규칙만 잡습니다.')
    st.metric('AI만 이상', f"{int((ai['비교'] == 'AI만 이상').sum())}곳",
              help='시세보다 지나치게 싼 가격처럼 규칙에 없는 신호는 AI만 잡습니다.')

top_col, dist_col = st.columns([1.3, 1], gap='large')
with top_col:
    st.subheader('점검 우선순위 상위 5곳', anchor=False)
    st.dataframe(
        ai.head(5)[['우선순위', '판매처', '우선순위점수', '규칙등급', 'AI점수', 'AI판정', '주요변수']],
        hide_index=True,
        column_config={
            '우선순위': st.column_config.NumberColumn('순위', width=50),
            '우선순위점수': st.column_config.ProgressColumn('우선순위 점수', min_value=0, max_value=100, format='%.1f',
                                                         color=GREEN),
            '규칙등급': '규칙 등급',
            'AI점수': st.column_config.NumberColumn('AI 이상 점수', format='%.1f'),
            'AI판정': 'AI 판정',
            '주요변수': 'AI 주요 변수',
        },
        alt='규칙 등급과 AI 이상 점수를 합친 점검 우선순위 상위 다섯 곳')
    st.caption('우선순위 점수 = 규칙 등급 점수 50% (우선 점검 100 · 확인 요청 60 · 관찰 30 · 정상 0) + AI 이상 점수 50%')

with dist_col:
    st.subheader('가상 판매처 500곳 분포', anchor=False)
    d = bundle.data.assign(가격=(bundle.data['price'] / MARKET_PRICE).round(2))
    normal, odd = d[~d['ai_anomaly']], d[d['ai_anomaly']]
    st.echarts_chart({
        'dataset': [{'source': normal[['가격', 'ai_score', 'name']]},
                    {'source': odd[['가격', 'ai_score', 'name']]}],
        'legend': {'top': 0, 'left': 0},
        'tooltip': {'trigger': 'item'},
        'grid': {'left': 40, 'right': 12, 'top': 36, 'bottom': 44},
        'xAxis': {'type': 'value', 'name': '시세 대비 가격 (1 = 시세)', 'nameLocation': 'middle', 'nameGap': 26,
                  'min': 0.4, 'max': 1.2, **AXIS},
        'yAxis': {'type': 'value', 'max': 100, **AXIS},
        'series': [
            {'type': 'scatter', 'name': f'정상 ({len(normal)}곳)', 'datasetIndex': 0, 'color': GRAY_LIGHT,
             'symbolSize': 6, 'encode': {'x': '가격', 'y': 'ai_score', 'tooltip': ['name', '가격', 'ai_score']}},
            {'type': 'scatter', 'name': f'이상 ({len(odd)}곳)', 'datasetIndex': 1, 'color': RED,
             'symbolSize': 7, 'encode': {'x': '가격', 'y': 'ai_score', 'tooltip': ['name', '가격', 'ai_score']}},
        ],
    }, height=290, alt=f'가상 판매처 500곳 중 {len(odd)}곳이 AI 이상, 시세보다 싸거나 수확 전 판매·초과 판매가 있는 곳이 위쪽')
    st.caption('세로: AI 이상 점수 (50점 이상 = 이상 판정) · 시연용 가상 데이터')

st.subheader('규칙 판정과 AI 결과 비교', anchor=False)
st.caption('규칙(사실 대조)과 AI 모델은 서로 따로 계산합니다. 왼쪽 두 칸이 규칙, 나머지가 AI 결과입니다.')
st.dataframe(
    ai.assign(규칙등급=ai['규칙등급'].map(lambda g: [g]))[
        ['판매처', '규칙등급', '규칙불일치', 'AI점수', 'AI판정', 'AI모델', '주요변수', '비교']],
    hide_index=True,
    column_config={
        '규칙등급': st.column_config.MultiselectColumn('규칙 등급', options=GRADES, color=GRADE_COLORS),
        '규칙불일치': '규칙: 사실 불일치',
        'AI점수': st.column_config.ProgressColumn('AI 이상 점수', min_value=0, max_value=100, format='%.1f', color=GREEN),
        'AI판정': 'AI 판정',
        'AI모델': st.column_config.TextColumn('사용한 모델', help='판매량이 있으면 판매량 포함 모델, 없으면 판매량 미확보 모델'),
        '주요변수': st.column_config.TextColumn('AI 주요 변수',
                                             help='그 변수를 학습 데이터 중앙값으로 바꿔 다시 추론하면 이상 점수가 가장 많이 내려가는 변수'),
        '비교': '규칙 vs AI',
    },
    alt='판매처별 규칙 등급과 AI 이상 점수 비교, 규칙만 또는 AI만 잡은 곳 표시')
st.page_link('app_pages/ai_lab.py', label='값을 바꿔 AI 추론 확인하기', icon=':material/arrow_forward:')
