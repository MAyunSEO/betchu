import json
from datetime import date

import numpy as np
import pandas as pd
import streamlit as st

from staff_ui import AXIS


# ── 기준값 ────────────────────────────────────────────────────────────
TODAY = date(2026, 12, 17)
BOX_PER_HA = 3700        # 해남 평균 ha당 절임배추 약 3,700상자 (20kg)
PYEONG_PER_HA = 3025
CHANNELS = {             # 판매 경로: 상자당 가격(원, 가상)
    '인터넷 직접 판매': 42000,
    '해남미소 (군 직영몰)': 42000,
    '농협': 33000,
    '산지 상인': 25000,
}
NO_RECORD = '사 간 기록 없음'


@st.cache_data
def demo_farms() -> pd.DataFrame:
    rng = np.random.default_rng(7)
    n = 30
    sur, given = list('김이박최정강조윤장임'), ['순자', '영수', '말례']
    place = ['땅끝', '황토', '햇살', '바람', '고향', '푸른들', '달마', '두륜', '금강', '은빛']
    town = ['해남읍', '삼산면', '화산면', '현산면', '송지면', '북평면', '북일면', '옥천면', '계곡면', '마산면', '황산면', '산이면', '문내면', '화원면']
    ha = rng.uniform(0.3, 3.0, n).round(1)
    return pd.DataFrame({
        '농가': [f"{place[i % 10]}{['농장', '농원', '배추밭'][i // 10]}" for i in range(n)],
        '대표': [f'{sur[i % 10]}{given[i // 10]}' for i in range(n)],
        '나이': rng.integers(63, 88, n),
        '휴대폰': ['01012345678'] + [f'010{rng.integers(1000, 9999)}{rng.integers(1000, 9999)}' for _ in range(n - 1)],
        '읍면': [town[i % len(town)] for i in range(n)],
        '밭_평': (ha * PYEONG_PER_HA).round(-1).astype(int),
        '올해_수확_상자': (ha * BOX_PER_HA).astype(int),
        '최근2년배추': rng.random(n) < .7,
        '출하정지참여': rng.random(n) < .35,
        '계약해지': rng.random(n) < .25,
    })


@st.cache_data
def demo_sales(farms: pd.DataFrame) -> pd.DataFrame:
    """농가별·주별·판매 경로별 판매량 (가상). 운영 시 해남미소·농협·오픈마켓 기록으로 교체."""
    rng = np.random.default_rng(11)
    weeks = pd.date_range('2026-11-02', periods=7, freq='W-MON')
    peak = np.array([.05, .12, .20, .25, .20, .12, .06])   # 김장철 가운데가 가장 많이 팔림
    rows = []
    for _, f in farms.iterrows():
        share = rng.dirichlet([3, 2, 2, 4])
        if f['나이'] >= 78:                     # 인터넷 판매를 안 하시는 분
            share[0] = 0
            share = share / share.sum()
        total = f['올해_수확_상자'] * rng.uniform(.45, .9)
        for w, p in zip(weeks, peak):
            for ch, s in zip(CHANNELS, share):
                rows.append((f['농가'], w.date(), ch, int(round(total * p * s * rng.uniform(.85, 1.15)))))
    return pd.DataFrame(rows, columns=['농가', '주', '판매 경로', '상자'])


@st.cache_data
def demo_name_use(farms: pd.DataFrame, sales: pd.DataFrame) -> pd.DataFrame:
    """내 농가 이름을 걸고 파는 다른 판매처 (가상).

    운영 시: 상품 이름은 오픈마켓 상품 정보에서, 매입 기록은 농가 판매 기록·매입 확인 문자 답장에서 가져옵니다.
    다른 업체의 판매량은 확보할 수 없으므로 판매량을 어림하지 않고, '나에게서 사 간 기록'이 있는지만 봅니다.
    """
    rng = np.random.default_rng(5)
    to_merchant = sales[sales['판매 경로'] == '산지 상인'].groupby('농가')['상자'].sum()
    shops = ['김장마켓', '바른찬', '전국절임', '맛있는김장', '한끼배추', '새벽장터']
    rows = []
    for i, f in farms.iterrows():
        sent = int(to_merchant.get(f['농가'], 0))
        for j in range(int(rng.integers(0, 3))):   # 실제로 사 간 기록이 있는 정상 판매처
            rows.append((f['농가'], shops[(i + j) % 6], f"해남 {f['농가']} 절임배추 20kg", max(sent // 3, 1)))
        if i in (0, 4, 11):                        # 사 간 기록이 없는데 내 농가 이름을 거는 곳
            rows.append((f['농가'], '으뜸팜스토어', f"[산지직송] 해남 {f['농가']} 절임배추", 0))
    df = pd.DataFrame(rows, columns=['농가', '파는 곳', '상품 이름', '내게서 사 간 양'])
    df['확인 결과'] = np.where(df['내게서 사 간 양'] > 0, '사 간 기록 있음', NO_RECORD)
    return df


# 시기별 받을 수 있는 지원 (발표용 가상 내용 · 실제 공고로 교체)
PROGRAMS = {
    '심기 전후': [
        dict(name='작목전환 지원', plain='다른 작물 심으면 돈 보태 드려요', who='최근2년배추', amount='밭 3천 평에 ○○만 원', due='9월 30일',
             easy='배추 대신 다른 작물을 심으시면 군에서 돈을 보태 드려요.'),
    ],
    '김장철': [
        dict(name='출하정지 보전', plain='밭에서 정리한 배추 손해를 메워 드려요', who='출하정지참여', amount='밭 크기에 따라 ○○만 원', due='12월 26일',
             easy='배추를 시장에 안 내고 밭에서 정리하셨으면, 그만큼 손해 본 돈을 채워 드려요.'),
        dict(name='수매비축', plain='못 판 배추를 나라에서 사 드려요', who='계약해지', amount='그때 시장 가격', due='12월 31일',
             easy='팔 곳이 없어진 배추를 나라에서 사 가서 보관해요.'),
    ],
    '연말': [
        dict(name='재배 계획 안내', plain='내년에 얼마나 심을지 알려 드려요', who='최근2년배추', amount='-', due='1월 15일',
             easy='올해 해남 배추가 얼마나 나왔는지 알려 드릴게요. 내년에 얼마나 심으실지 정하실 때 보세요.'),
    ],
}


def season_of(d: date) -> str:
    if d.month in (8, 9, 10):
        return '심기 전후'
    if d.month in (11, 12):
        return '김장철'
    return '연말'


def call_script(farm: pd.Series, prog: dict) -> str:
    money = f"받으실 돈은 {prog['amount']}이고, " if prog['amount'] != '-' else ''
    return (f"안녕하세요, {farm['대표']} 어르신. 벳추에서 알려 드려요. "
            f"어르신이 받으실 수 있는 지원이 있어요. {prog['easy']} "
            f"{money}{prog['due']}까지 {farm['읍면']} 사무소에 가시면 돼요. "
            "저희는 통장 번호나 주민번호를 절대 묻지 않아요.")


def answer(q: str, farm: pd.Series, prog: dict) -> str:
    rules = [
        (('얼마', '돈'), f"받으실 돈은 {prog['amount']}이에요. 정확한 금액은 밭 크기를 보고 사무소에서 알려 드려요."),
        (('언제', '마감'), f"{prog['due']}까지 신청하시면 돼요. 마감 전에 한 번 더 전화 드릴게요."),
        (('어디', '어떻게'), f"{farm['읍면']} 사무소에 가셔서 이 지원을 신청하러 왔다고 말씀하시면 돼요. 도장만 챙겨 오세요."),
        (('사기', '통장', '주민'), "저희는 통장 번호나 주민번호를 절대 묻지 않아요. 걱정되시면 읍면 사무소에 직접 전화해서 물어보셔도 돼요."),
        (('다시',), prog['easy'] + ' 천천히 다시 말씀드렸어요.'),
    ]
    for keys, text in rules:
        if any(k in q for k in keys):
            return text
    return '그건 담당 직원이 직접 알려 드릴게요.'


def speak_button(text: str, key: str, label: str = '소리로 듣기') -> None:
    """브라우저 음성으로 읽어 줍니다 (운영 시 전화 음성 안내와 같은 문장)."""
    st.html(f"""
<button id="tts-{key}" class="tts-btn" type="button">{label}</button>
<script>
document.getElementById('tts-{key}').onclick = () => {{
  speechSynthesis.cancel();
  const u = new SpeechSynthesisUtterance({json.dumps(text)});
  u.lang = 'ko-KR'; u.rate = 0.85;
  speechSynthesis.speak(u);
}};
</script>""", unsafe_allow_javascript=True)


def boxes(n: float) -> str:
    return f'{int(n):,}상자'


def won(n: float) -> str:
    man = int(round(n / 10000))
    eok, rest = divmod(man, 10000)
    if eok and rest:
        return f'{eok}억 {rest:,}만 원'
    return f'{eok}억 원' if eok else f'{rest:,}만 원'


farms = demo_farms()
sales = demo_sales(farms)
name_use = demo_name_use(farms, sales)

DEMO_CODE = '123456'   # 발표용 인증번호 (운영 시 문자 인증으로 교체)


def mask(name: str) -> str:
    """다른 업체 이름은 첫 글자만 보여 줍니다."""
    return name[0] + '○' * (len(name) - 1)


def log_out() -> None:
    for key in ('farm_id', 'pending_id'):
        st.session_state.pop(key, None)


with st.container(key='farmer'):
    # ── 본인 확인: 내 농가만 볼 수 있어요 ───────────────────────────
    if 'farm_id' not in st.session_state:
        st.title('내 배추 판매 확인', anchor=False)
        st.markdown('성함과 휴대폰 번호로 본인 확인을 하면, 내 배추가 얼마나 팔렸는지 보여 드려요.')
        if 'pending_id' not in st.session_state:
            with st.form('login'):
                who = st.text_input('성함', placeholder='예: 김순자')
                phone = st.text_input('휴대폰 번호', placeholder='예: 010-1234-5678')
                if st.form_submit_button('인증번호 받기', type='primary', width='stretch'):
                    digits = ''.join(c for c in phone if c.isdigit())
                    hit = farms[(farms['대표'] == who.strip()) & (farms['휴대폰'] == digits)]
                    if hit.empty:
                        # 어느 쪽이 틀렸는지 알려 주지 않아요 (남의 농가 확인 방지)
                        st.error('맞는 농가가 없어요. 성함과 휴대폰 번호를 다시 확인해 주세요.')
                    else:
                        st.session_state.pending_id = int(hit.index[0])
                        st.rerun()
        else:
            st.success('문자로 인증번호 6자리를 보냈어요.')
            with st.form('verify'):
                code = st.text_input('인증번호', max_chars=6, placeholder='숫자 6자리')
                if st.form_submit_button('확인', type='primary', width='stretch'):
                    if code.strip() == DEMO_CODE:
                        st.session_state.farm_id = st.session_state.pop('pending_id')
                        st.rerun()
                    st.error('인증번호가 맞지 않아요. 다시 넣어 주세요.')
            st.button('처음부터 다시 하기', on_click=log_out, width='stretch')
        st.caption(f'시연용 계정: 김순자 · 010-1234-5678 · 인증번호 {DEMO_CODE}')
        st.stop()

    k = st.session_state.farm_id
    farm = farms.loc[k]
    mine = sales[sales['농가'] == farm['농가']]
    sold = mine['상자'].sum()
    money = (mine['상자'] * mine['판매 경로'].map(CHANNELS)).sum()
    left = max(farm['올해_수확_상자'] - sold, 0)
    uses = name_use[name_use['농가'] == farm['농가']].copy()
    uses['파는 곳'] = uses['파는 곳'].map(mask)
    bad = uses[uses['확인 결과'] == NO_RECORD]

    with st.container(horizontal=True, vertical_alignment='center'):
        st.title(f"{farm['대표']} 님, 안녕하세요", anchor=False, width='content')
        st.space('stretch')
        st.button('나가기', icon=':material/logout:', on_click=log_out)
    st.caption(f"{farm['농가']} · {farm['읍면']} · 밭 약 {farm['밭_평']:,}평")

    # ── 먼저 알려 드릴 것: 내 농가 이름을 함부로 쓰는 곳 ─────────────
    if not bad.empty:
        st.error(f"**{', '.join(bad['파는 곳'])}**에서 어르신 배추를 사 간 기록이 없는데, "
                 '어르신 농가 이름을 걸고 배추를 팔고 있어요. 다른 배추에 이름만 붙여 파는 것일 수 있어요.',
                 title='확인이 필요한 곳이 있어요')
        if st.button('점검반에 알리기', type='primary', width='stretch', key=f'report_{k}'):
            st.session_state[f'reported_{k}'] = True
        if st.session_state.get(f'reported_{k}'):
            st.success('점검반에 알렸어요. 확인한 뒤 결과를 전화로 알려 드릴게요.')

    # ── 올해 판매 ──────────────────────────────────────────────────
    st.header('올해 판매', anchor=False)
    with st.container(horizontal=True, key='kpi_farm'):
        st.metric('지금까지 판 양', boxes(sold))
        st.metric('남은 양', boxes(left))
        st.metric('올해 거둘 양 (어림)', boxes(farm['올해_수확_상자']))
        st.metric('판 돈 (어림)', won(money))
    ratio = sold / max(farm['올해_수확_상자'], 1)
    st.progress(min(ratio, 1.0), text=f'거둘 배추의 {ratio:.0%}를 팔았어요 (20kg 상자 기준)')

    by_ch = mine.groupby('판매 경로', sort=False)['상자'].sum().reindex(list(CHANNELS)).reset_index()
    by_ch['상자당 값'] = by_ch['판매 경로'].map(CHANNELS)
    by_ch['판 돈'] = by_ch['상자'] * by_ch['상자당 값']
    by_ch = by_ch[by_ch['상자'] > 0]
    st.dataframe(by_ch, hide_index=True,
                 column_config={
                     '판매 경로': '판 곳',
                     '상자': st.column_config.NumberColumn('판 양', format='%,d상자'),
                     '상자당 값': st.column_config.NumberColumn('한 상자 값', format='%,d원'),
                     '판 돈': st.column_config.NumberColumn('판 돈', format='%,d원'),
                 }, alt=f"{farm['농가']}의 판 곳별 판매량과 판 돈")
    if len(by_ch) > 1 and by_ch.loc[by_ch['상자당 값'].idxmin(), '판매 경로'] == '산지 상인':
        st.info('산지 상인에게 판 값이 가장 낮아요. 해남미소(군 직영몰)에 올리면 한 상자에 더 받으실 수 있어요. '
                '읍면 사무소에서 올리는 법을 도와 드려요.')
    st.download_button('내 판매 기록 내려받기', mine.to_csv(index=False).encode('utf-8-sig'),
                       f"{farm['농가']}_판매기록.csv", icon=':material/download:', width='stretch')

    # ── 내 농가 이름으로 파는 곳 ──────────────────────────────────────
    st.header('내 농가 이름으로 파는 곳', anchor=False)
    st.caption('다른 업체가 얼마나 팔았는지는 알 수 없어요. 어르신 배추를 사 간 기록이 있는지만 확인해 드려요.')
    if uses.empty:
        st.markdown('어르신 농가 이름을 걸고 파는 다른 곳은 아직 없어요.')
    else:
        st.dataframe(uses[['파는 곳', '상품 이름', '확인 결과']], hide_index=True,
                     alt=f"{farm['농가']} 이름을 걸고 파는 판매처와 확인 결과")
        if bad.empty:
            st.markdown('모두 어르신 배추를 사 간 기록이 있는 곳이에요.')

    # ── 받을 수 있는 지원 ─────────────────────────────────────────────
    st.header('받을 수 있는 지원', anchor=False)
    helps = [p for p in PROGRAMS[season_of(TODAY)] if farm[p['who']]]
    if not helps:
        st.markdown('지금 받으실 수 있는 지원은 없어요. 새로 생기면 담당 직원이 먼저 전화 드릴게요.')
    else:
        names = [p['plain'] for p in helps]
        pick = st.segmented_control('지원 고르기', names, default=names[0], required=True,
                                    label_visibility='collapsed', key=f'help_{k}') if len(helps) > 1 else names[0]
        prog = next(p for p in helps if p['plain'] == pick)
        with st.container(border=True):
            st.subheader(prog['plain'], anchor=False)
            rows = [f"**어떤 지원인가요?**  \n{prog['easy']}"]
            if prog['amount'] != '-':
                rows.append(f"**얼마 받나요?**  \n{prog['amount']}")
            rows += [f"**언제까지인가요?**  \n{prog['due']}까지",
                     f"**어디로 가나요?**  \n{farm['읍면']} 사무소 (도장만 챙겨 오세요)"]
            st.markdown('\n\n'.join(rows))
            speak_button(call_script(farm, prog), f'help-{k}-{prog["name"]}')

        st.markdown('**궁금한 것을 누르세요**')
        qkey = f'q_{k}_{prog["name"]}'
        with st.container(horizontal=True):
            for i, question in enumerate(['돈은 얼마 받아요?', '언제까지 해요?', '어디로 가요?', '사기 전화 아니에요?', '다시 말해 주세요']):
                if st.button(question, key=f'{qkey}_{i}'):
                    st.session_state[qkey] = question
        if st.session_state.get(qkey):
            ans = answer(st.session_state[qkey], farm, prog)
            with st.container(key=f'note_{qkey}'):
                st.markdown(f"**{st.session_state[qkey]}**  \n{ans}")
                speak_button(ans, f'{qkey}-ans', '대답 듣기')

    # ── 담당 직원 연결 ────────────────────────────────────────────────
    st.header('담당 직원과 통화하기', anchor=False)
    if st.button('전화 요청하기', type='primary', icon=':material/call:', width='stretch', key=f'callback_{k}'):
        st.session_state[f'callback_{k}_done'] = True
    if st.session_state.get(f'callback_{k}_done'):
        st.success('요청을 받았어요. 담당 직원이 오늘 안에 전화 드릴게요.')
    st.warning('저희는 통장 번호나 주민번호를 절대 묻지 않아요. 이런 것을 묻는 전화는 바로 끊으세요.')

    # ── 주별 판매 (맨 아래) ───────────────────────────────────────────
    st.header('주마다 판 양', anchor=False)
    weekly = mine.pivot_table(index='주', columns='판매 경로', values='상자', aggfunc='sum')[list(CHANNELS)].reset_index()
    weekly['주'] = pd.to_datetime(weekly['주']).dt.strftime('%m/%d 주')
    st.echarts_chart({
        'legend': {'top': 0, 'textStyle': {'fontSize': 15}},
        'tooltip': {'trigger': 'axis', 'valueFormatter': '%,d상자'},
        'dataset': {'source': weekly},
        'grid': {'left': 50, 'right': 10, 'top': 60, 'bottom': 30},
        'xAxis': {'type': 'category', **AXIS, 'axisLabel': {'fontSize': 14, 'color': '#4A544C'}},
        'yAxis': {'type': 'value', 'name': '상자', **AXIS, 'axisLabel': {'fontSize': 14, 'color': '#4A544C'}},
        'series': [{'type': 'bar', 'stack': 'all', 'barMaxWidth': 48} for _ in CHANNELS],
    }, height=340, alt=f"{farm['농가']}의 주별 판매량, 김장철 한가운데인 11월 말에 가장 많이 팔림")
    st.caption('시연용 가상 정보입니다. 이름·판매량·금액은 실제와 다릅니다.')
