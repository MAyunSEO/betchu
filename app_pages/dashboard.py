import streamlit as st

from ai_model import get_bundle, seller_table
from guard_data import GRADE_COLORS, GRADES, KPI, SMS_LOG, ranking, season_curve
from staff_ui import as_of_text, page_head, style

style()
rank = ranking()
top = int((rank['등급'] == '우선 점검').sum())
ask = int((rank['등급'] == '확인 요청').sum())

page_head('2026 김장철 · 해남산 절임배추', f'오늘 먼저 볼 곳 {top}곳',
          f"모니터링 판매처 {KPI['monitored']:,}곳 · {as_of_text()}")

# ── 상단 숫자 카드 ─────────────────────────────────────────────────────
c1, c2, c3, c4 = st.columns(4)
with c1.container(border=True, height='stretch'):
    st.metric('해남 생산 상한 (위성)', f"{KPI['cap']} 상자")
    st.caption(f"수확 완료 필지 기준 {KPI['harvested']} 상자")
with c2.container(border=True, height='stretch'):
    st.metric('‘해남산’ 판매 추정 (누적)', f"{KPI['sold']} 상자")
    st.markdown(':green[**수확량 안쪽 · 전체는 정상 범위**]')
with c3.container(border=True, height='stretch', key='dark_card'):
    st.metric('우선 점검 · 확인 요청', f'{top}곳 · {ask}곳')
    st.caption(f"미확인(위성 못 봄) {KPI['unseen']}곳은 순위에 안 올림")
with c4.container(border=True, height='stretch'):
    st.metric('오늘 자동 문자', f"{KPI['sms_today']}건")
    st.caption(KPI['sms_split'])

left, right = st.columns([2.2, 1], gap='large')

# ── 판매처 의심 순위 ───────────────────────────────────────────────────
with left:
    with st.container(horizontal=True, vertical_alignment='center'):
        st.subheader('판매처 의심 순위', anchor=False)
        where = st.segmented_control('지역', ['전체', '관내', '관외 온라인'], default='전체', required=True,
                                     label_visibility='collapsed', key='rank_area')
    view = rank if where == '전체' else rank[rank['지역'] == where]
    view = view.assign(등급=view['등급'].map(lambda g: [g]), 상세=':material/visibility: 보기').reset_index(drop=True)
    st.dataframe(
        view.drop(columns=['id', '지역']), hide_index=True, key='rank_table',
        column_config={
            '순위': st.column_config.NumberColumn(width=50),
            '판매처': st.column_config.TextColumn('판매처 (가상)', pinned=True),
            '리뷰': st.column_config.NumberColumn('이번 시즌 리뷰', format='%,d개',
                                                help='구매 인증 리뷰 수 = 최소 판매량'),
            '필지상한': st.column_config.TextColumn('필지 상한', help='신고·매입 필지 면적 × ha당 최대 4,500상자'),
            '불일치': st.column_config.TextColumn('사실 불일치', help='물량·수확 시기·농장 주소·표시 문구 네 가지 중 맞지 않는 수'),
            '등급': st.column_config.MultiselectColumn('등급', options=GRADES, color=GRADE_COLORS),
            '다음조치': st.column_config.TextColumn('다음 조치'),
            '상세': st.column_config.ButtonColumn('상세', key='rank_click', type='tertiary'),
        },
        alt='판매처 의심 순위: 리뷰 수가 필지 상한을 넘거나 사실이 맞지 않는 판매처가 위에 옴',
    )
    click = st.session_state.get('rank_click')
    if click is not None:
        st.session_state.focus_seller = view.loc[click.row, 'id']
        st.switch_page('app_pages/seller.py')
    st.caption('이번 시즌 리뷰 수 = 최소 판매량. 필지 상한 = 신고·매입 필지 면적 × ha당 최대 4,500상자. '
               '판매처 본인에게는 우선 점검 전까지 알리지 않습니다.')

# ── 수확량 vs 판매 추정, 방금 나간 문자 ────────────────────────────────
with right:
    curve = season_curve()
    curve['날짜'] = curve['날짜'].dt.strftime('%m/%d')
    band = {'type': 'line', 'stack': 'band', 'stackStrategy': 'all', 'showSymbol': False,
            'lineStyle': {'width': 0}, 'tooltip': {'show': False}, 'name': '판매 추정 (범위)', 'color': '#5E9E5A'}
    with st.container(border=True):
        st.markdown('**수확량 vs ‘해남산’ 판매 (누적)**')
        st.caption('단위 만 상자 · 위성 수확 판독과 판매 추정 · 테스트 데이터')
        st.echarts_chart({
            'dataset': {'source': curve},
            'legend': {'bottom': 0, 'data': ['위성 수확량', '판매 추정 (범위)']},
            'tooltip': {'trigger': 'axis', 'valueFormatter': '%,d만 상자'},
            'grid': {'left': 40, 'right': 10, 'top': 20, 'bottom': 50},
            'xAxis': {'type': 'category', 'boundaryGap': False},
            'yAxis': {'type': 'value'},
            'series': [
                {**band, 'encode': {'x': '날짜', 'y': '판매 하한'}},
                {**band, 'encode': {'x': '날짜', 'y': '판매 범위'}, 'areaStyle': {'opacity': 0.25}},
                {'type': 'line', 'name': '판매 추정 (범위)', 'color': '#5E9E5A', 'showSymbol': False,
                 'lineStyle': {'type': 'dashed'}, 'encode': {'x': '날짜', 'y': '판매 추정',
                                                            'tooltip': ['판매 상한', '판매 하한']}},
                {'type': 'line', 'name': '위성 수확량', 'color': '#15301F', 'showSymbol': False,
                 'lineStyle': {'width': 3}, 'encode': {'x': '날짜', 'y': '위성 수확량'}},
            ],
        }, height=260, alt='해남 전체 판매 추정 범위가 위성 수확량보다 계속 아래에 있어 전체는 정상 범위')

    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment='center'):
            st.markdown('**방금 나간 자동 문자**')
            st.page_link('app_pages/sms.py', label='전체 보기', icon=':material/arrow_forward:')
        for _, r in SMS_LOG.head(3).iterrows():
            st.markdown(f"`{r['시각']}` **{r['종류']}** → {r['받는 사람']}  \n:gray[{r['결과']}]")

# ── AI 이상 탐지 (규칙과 별도) ─────────────────────────────────────────
st.divider()
bundle = get_bundle()
ai = seller_table(bundle)
st.header(':material/neurology: AI 이상 탐지', anchor=False)
st.caption(f'scikit-learn IsolationForest · 가상 판매처 {len(bundle.data)}곳으로 학습한 시연용 모델 · '
           'AI 이상 판정은 ‘점검해 볼 만한 곳’이라는 뜻이며 원산지 위반 확정이 아닙니다.')

n_ai = int((ai['AI판정'] == '이상').sum())
with st.container(horizontal=True):
    st.metric('AI 이상 탐지', f'{n_ai}곳', border=True, help=f'목록 {len(ai)}곳 중 모델이 이상치(-1)로 예측한 곳')
    st.metric('규칙 · AI 둘 다 점검', f"{int((ai['비교'] == '둘 다 점검').sum())}곳", border=True)
    st.metric('규칙만 점검', f"{int((ai['비교'] == '규칙만 점검').sum())}곳", border=True,
              help='표시 문구처럼 AI 입력 변수에 없는 사실은 규칙만 잡아요')
    st.metric('AI만 이상', f"{int((ai['비교'] == 'AI만 이상').sum())}곳", border=True,
              help='리뷰 급증처럼 규칙에 없는 패턴은 AI만 잡아요')

top_col, dist_col = st.columns([1.25, 1], gap='large')
with top_col.container(border=True, height='stretch'):
    st.markdown('**점검 우선순위 TOP 5**')
    st.caption('우선순위 점수 = 규칙 등급 점수 50% (우선 점검 100 · 확인 요청 60 · 관찰 30 · 정상 0) + AI 이상 점수 50%')
    st.dataframe(
        ai.head(5)[['우선순위', '판매처', '우선순위점수', '규칙등급', 'AI점수', 'AI판정', '주요변수']],
        hide_index=True,
        column_config={
            '우선순위점수': st.column_config.ProgressColumn('우선순위 점수', min_value=0, max_value=100, format='%.1f'),
            '규칙등급': '규칙 등급',
            'AI점수': st.column_config.NumberColumn('AI 이상 점수', format='%.1f'),
            'AI판정': 'AI 판정',
            '주요변수': 'AI 주요 이상 변수',
        },
        alt='규칙 등급과 AI 이상 점수를 합친 점검 우선순위 상위 다섯 곳')

with dist_col.container(border=True, height='stretch'):
    st.markdown('**가상 판매처 500곳의 AI 판정 분포**')
    st.caption('가로: 공급(밭+확인된 매입) 대비 판매율 · 세로: AI 이상 점수 · 시연용 가상 데이터')
    d = bundle.data.assign(판매율=bundle.data['sales_supply_ratio'].round(2))
    normal, odd = d[~d['ai_anomaly']], d[d['ai_anomaly']]
    st.echarts_chart({
        'dataset': [{'source': normal[['판매율', 'ai_score', 'name']]},
                    {'source': odd[['판매율', 'ai_score', 'name']]}],
        'legend': {'bottom': 0},
        'tooltip': {'trigger': 'item'},
        'grid': {'left': 45, 'right': 15, 'top': 15, 'bottom': 55},
        'xAxis': {'type': 'log', 'name': '판매율(배)', 'nameLocation': 'middle', 'nameGap': 25, 'min': 0.4},
        'yAxis': {'type': 'value', 'max': 100},
        'series': [
            {'type': 'scatter', 'name': f'AI 정상 ({len(normal)}곳)', 'datasetIndex': 0, 'color': '#9CB5A3',
             'symbolSize': 6, 'encode': {'x': '판매율', 'y': 'ai_score', 'tooltip': ['name', '판매율', 'ai_score']}},
            {'type': 'scatter', 'name': f'AI 이상 ({len(odd)}곳)', 'datasetIndex': 1, 'color': '#B03A2E',
             'symbolSize': 8, 'encode': {'x': '판매율', 'y': 'ai_score', 'tooltip': ['name', '판매율', 'ai_score']}},
        ],
    }, height=300, alt=f'가상 판매처 500곳 중 {len(odd)}곳이 AI 이상, 판매율이 높거나 리뷰 급증·수확 전 판매가 있는 곳이 위쪽')

with st.container(border=True):
    st.markdown('**규칙 기반 판정 vs AI 모델 결과 (판매처별)**')
    st.caption('왼쪽 두 칸은 규칙(사실 대조) 근거, 오른쪽 세 칸은 AI 모델 결과예요. 두 방식은 서로 독립적으로 계산합니다.')
    st.dataframe(
        ai.assign(규칙등급=ai['규칙등급'].map(lambda g: [g]))[
            ['판매처', '규칙등급', '규칙불일치', 'AI점수', 'AI판정', '주요변수', '비교']],
        hide_index=True,
        column_config={
            '규칙등급': st.column_config.MultiselectColumn('규칙 등급', options=GRADES, color=GRADE_COLORS),
            '규칙불일치': '규칙: 사실 불일치',
            'AI점수': st.column_config.ProgressColumn('AI 이상 점수', min_value=0, max_value=100, format='%.1f'),
            'AI판정': 'AI 판정',
            '주요변수': st.column_config.TextColumn('AI 주요 이상 변수',
                                                 help='그 변수를 학습 데이터 중앙값으로 바꿔 다시 추론하면 이상 점수가 가장 많이 내려가는 변수'),
            '비교': '규칙 vs AI',
        },
        alt='판매처별 규칙 등급과 AI 이상 점수 비교, 규칙만 또는 AI만 잡은 곳 표시')
    st.page_link('app_pages/ai_lab.py', label='AI 실시간 시연 · 모델 검증 보기', icon=':material/science:')
