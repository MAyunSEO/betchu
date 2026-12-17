"""점검반 화면에서 함께 쓰는 가상 데이터와 판정 규칙.

운영 시: 판매처 목록·상품 등록일·가격은 오픈마켓 상품 정보, 필지는 농지·지적 자료, 수확은 농림위성 판독,
판매량은 해남미소·농협 기록과 판매처 제출 자료, 문자는 SOLAPI 발송 기록으로 바꿉니다.
지금 숫자와 이름은 모두 발표용 가상 데이터입니다.
"""
from datetime import date

import pandas as pd
import streamlit as st

AS_OF = date(2026, 12, 1)          # 점검반 화면 기준일 (발표 시나리오)
MAX_BOX_PER_HA = 4500              # 필지 상한: ha당 최대 4,500상자
STAFF_CODE = 'HN2026'              # 발표용 점검반 코드 (운영 시 직원 계정 로그인으로 교체)

GRADES = ['우선 점검', '확인 요청', '관찰', '정상']
GRADE_COLORS = ['#B23A2B', '#B86E14', '#6E776F', '#2E6B3F']
GRADE_BADGE = {'우선 점검': 'red', '확인 요청': 'orange', '관찰': 'gray', '정상': 'green'}
NEAR_CAP = 0.8                     # 판매 기록이 상한의 80% 이상이면 '관찰'

# 대시보드 상단 숫자 (해남 전체 집계, 테스트 데이터)
KPI = dict(cap='319만', harvested='248만', monitored=1284, unseen=23,
           sms_today=17, sms_split='매입 확인 9 · 소명 요청 5 · 도용 알림 3')

MARKET_PRICE = 40000   # 해남 절임배추 20kg 기준 시세 (가상 · 운영 시 해남군·농협 산지 시세로 교체)

# 판매량 출처: 실제로 확보할 수 있는 판매 기록만 씁니다. 없으면 None(미확보) — 숫자를 어림하지 않아요.
SALES_SOURCES = {
    '해남미소 판매 기록': '군 직영몰 주문·출고 기록 (군이 보유)',
    '농협 출하 기록': '농협 APC·공판장 출하 기록 (협약 시 제공)',
    '판매처 제출 자료': '소명 요청에 판매처가 낸 판매 내역',
}

# 판매처 사실 자료 (가상). parcel이 없으면 '사 온 밭'을 아직 모르는 판매처예요.
#  sales / sales_src : 확보된 판매 기록(상자)과 출처. None = 미확보
#  sale_start        : 판매 개시일 (오픈마켓 상품 등록일 · 첫 출고일)
#  price             : 상품 페이지에 공개된 판매 가격 (원/20kg)
#  ext               : 매입 확인 문자로 확인된 외부 매입량 (상자)
SELLERS = [
    dict(id='s1', name='해남○○농장', channel='오픈마켓', area='관내', ha=0.1,
         parcel='송지면 ○○리 123', jimok='대', sat='수확 전', harvest=None,
         sale_start=date(2026, 11, 17), sales=None, sales_src=None, price=27000,
         origin='국내산', next='시험구매 대기', owner='송지면 박○○ 님', reply='2 (판 적 없음)'),
    dict(id='s2', name='땅끝가상팜', channel='스마트스토어', area='관외 온라인', ha=0.3,
         parcel='북평면 ○○리 45', jimok='전', sat='수확 완료', harvest=date(2026, 11, 20),
         sale_start=date(2026, 11, 10), sales=1980, sales_src='판매처 제출 자료', price=36000,
         origin='전남 해남', next='밭 주인 답장 대기', owner='북평면 정○○ 님', reply=None),
    dict(id='s3', name='가상산지상인', channel='오픈마켓', area='관외 온라인', ha=None,
         parcel=None, jimok=None, sat=None, harvest=None,
         sale_start=date(2026, 11, 8), sales=None, sales_src=None, price=39000,
         origin='전남 해남', next='매입 확인 문자 발송', owner='산이면 최○○ 님', reply=None),
    dict(id='s4', name='해남배추가상마켓', channel='자사몰', area='관내', ha=0.24,
         parcel='화산면 ○○리 77', jimok='전', sat='수확 완료', harvest=date(2026, 11, 5),
         sale_start=date(2026, 11, 12), sales=None, sales_src=None, price=41000,
         origin='국내산', next='소명 요청 문자 발송', owner='화산면 강○○ 님', reply=None),
    dict(id='s5', name='가상농원26', channel='스마트스토어', area='관외 온라인', ha=0.2,
         parcel='현산면 ○○리 9', jimok='전', sat='수확 완료', harvest=date(2026, 11, 3),
         sale_start=date(2026, 11, 9), sales=None, sales_src=None, price=40000,
         origin='전남 해남', next='판매량 자료 요청', owner='현산면 윤○○ 님', reply=None),
    dict(id='s6', name='가상영농조합', channel='해남미소', area='관내', ha=3.0,
         parcel='황산면 ○○리 210 외', jimok='전', sat='수확 완료', harvest=date(2026, 11, 4),
         sale_start=date(2026, 11, 6), sales=2140, sales_src='해남미소 판매 기록', price=42000,
         origin='전남 해남', next='매입 확인 완료', owner='황산면 김○○ 님', reply='1 (판 적 있음)'),
]
for i, (name, ch, area, ha, sales, src, price) in enumerate([
    ('가상직판장7', '자사몰', '관내', 0.6, 380, '농협 출하 기록', 41000),
    ('땅끝가상상회', '오픈마켓', '관외 온라인', 0.9, None, None, 39000),
    ('가상김장마켓', '스마트스토어', '관외 온라인', 0.5, None, None, 23000),   # 규칙은 모두 맞지만 시세보다 훨씬 쌈
    ('가상두륜팜', '해남미소', '관내', 1.4, 640, '해남미소 판매 기록', 42000),
    ('가상바다배추', '스마트스토어', '관외 온라인', 0.25, None, None, 38000),
    ('가상황토농원', '해남미소', '관내', 2.1, 820, '해남미소 판매 기록', 42000),
], start=7):
    SELLERS.append(dict(id=f's{i}', name=name, channel=ch, area=area, ha=ha,
                        parcel=f'○○면 ○○리 {i * 31}', jimok='전', sat='수확 완료',
                        harvest=date(2026, 11, 4), sale_start=date(2026, 11, 9),
                        sales=sales, sales_src=src, price=price, origin='전남 해남',
                        next='—' if sales else '판매량 자료 요청', owner='○○면 ○○○ 님', reply=None))

# 정상적인 외부 매입 사례: 밭은 작지만 매입 확인 문자로 확인된 매입량이 많아 판매량이 커요.
SELLERS.append(dict(id='s13', name='가상매입상회', channel='스마트스토어', area='관외 온라인',
                    ha=0.3, ext=2400, parcel='삼산면 ○○리 88', jimok='전', sat='수확 완료',
                    harvest=date(2026, 11, 6), sale_start=date(2026, 11, 10),
                    sales=2600, sales_src='판매처 제출 자료', price=40000, origin='전남 해남',
                    next='매입 확인 완료', owner='삼산면 이○○ 님', reply='1 (판 적 있음)'))
for _s in SELLERS:
    _s.setdefault('ext', 0)

CHECK_NAMES = ['물량 상한', '수확 시기', '농장 주소', '표시 문구']


def cap_of(s: dict) -> int | None:
    """필지 상한 = 신고 필지 면적 × ha당 4,500상자 + 매입 확인된 외부 매입량."""
    if s['ha'] is None:
        return None
    return int(round(s['ha'] * MAX_BOX_PER_HA + s.get('ext', 0)))


def sales_text(s: dict) -> str:
    return f"{s['sales']:,}상자" if s['sales'] is not None else '미확보'


def checks(s: dict) -> list[dict]:
    """네 가지 사실을 맞춰 봅니다. ok=None 이면 자료가 없어 확인 못 함."""
    cap = cap_of(s)
    out = []
    # 1) 물량: 확보된 판매 기록이 필지(+확인된 매입)에서 나올 수 있는 최대치보다 많은가
    if cap is None:
        ok, value = None, '필지 모름'
    elif s['sales'] is None:
        ok, value = None, '판매량 미확보'
    else:
        ok, value = s['sales'] <= cap, f"{s['sales']:,} vs {cap:,}상자"
    out.append(dict(name='물량 상한', what='확보된 판매 기록 ↔ 필지 최대 생산량', ok=ok, value=value))
    # 2) 수확 시기: 밭이 수확 전인데, 또는 위성 수확일보다 먼저 판매를 시작했는가
    if s['parcel'] is None:
        ok, value = None, '필지 모름'
    elif s['sat'] == '수확 전':
        ok, value = False, f"필지 수확 전 · 판매는 {s['sale_start']:%m/%d}부터"
    else:
        ok = s['sale_start'] >= s['harvest']
        value = f"수확 {s['harvest']:%m/%d} · 판매 {s['sale_start']:%m/%d}부터"
    out.append(dict(name='수확 시기', what='위성 수확일 ↔ 판매 개시일(상품 등록·첫 출고)', ok=ok, value=value))
    # 3) 농장 주소: 재배지라고 적은 지번의 지목이 밭(전)인가
    if s['parcel'] is None:
        ok, value = None, '지번 없음'
    else:
        ok = s['jimok'] == '전'
        value = '지목 ‘전’(밭), 배추밭 맞음' if ok else f"지목 ‘{s['jimok']}’(집터), 배추밭 아님"
    out.append(dict(name='농장 주소', what='‘재배지’ 지번 ↔ 지목·위성 배추밭', ok=ok, value=value))
    # 4) 표시 문구: 상호에 '해남'을 쓰면서 원산지 표시는 해남이 아닌가
    ok = not ('해남' in s['name'] and '해남' not in s['origin'])
    out.append(dict(name='표시 문구', what='상호의 ‘해남’ ↔ 원산지 표시란', ok=ok,
                    value=f"‘{s['name']}’ / ‘{s['origin']}’"))
    return out


def mismatches(s: dict) -> int:
    return sum(c['ok'] is False for c in checks(s))


def grade_of(s: dict) -> str:
    """규칙 등급. 불일치 2개 이상 → 우선 점검 / 1개 또는 필지 모름 → 확인 요청 /
    판매량 미확보 또는 판매 기록이 상한의 80% 이상 → 관찰 / 나머지 → 정상."""
    n, cap = mismatches(s), cap_of(s)
    if n >= 2:
        return '우선 점검'
    if cap is None or n == 1:
        return '확인 요청'
    if s['sales'] is None or s['sales'] / cap >= NEAR_CAP:
        return '관찰'
    return '정상'


def explain(s: dict) -> str:
    """규칙 판정 근거를 쉬운 말로 정리 (문장 틀에 사실을 넣음)."""
    cap, parts = cap_of(s), []
    for c in checks(s):
        if c['ok'] is not False:
            continue
        if c['name'] == '물량 상한':
            src = f"신고한 밭 {s['ha']}ha" + (f"와 확인된 매입 {s['ext']:,}상자" if s.get('ext') else '')
            parts.append(f"{src}에서 나올 수 있는 최대 {cap:,}상자보다 "
                         f"확보된 판매 기록({s['sales_src']})이 {s['sales']:,}상자로 많습니다.")
        elif c['name'] == '수확 시기':
            parts.append('그 밭은 위성으로 아직 수확 전인데 상품 판매는 '
                         f"{s['sale_start']:%m/%d}부터 시작됐습니다." if s['sat'] == '수확 전'
                         else f"위성으로 본 수확일({s['harvest']:%m/%d})보다 판매 개시일({s['sale_start']:%m/%d})이 먼저입니다.")
        elif c['name'] == '농장 주소':
            parts.append(f"‘재배지’라고 적은 지번은 지목이 집터({s['jimok']})입니다.")
        elif c['name'] == '표시 문구':
            parts.append(f"상호는 ‘해남’인데 원산지 표시는 ‘{s['origin']}’입니다.")
    if cap is None:
        parts.append('배추를 사 온 밭을 아직 몰라 물량을 맞춰 볼 수 없습니다. 매입 확인 문자로 먼저 확인합니다.')
    elif s['sales'] is None:
        parts.append('판매량 기록이 없어 물량은 대조하지 못했습니다. 소명 요청·시험구매로 판매 자료를 확보해야 합니다.')
    if not parts:
        parts.append(f"판매 기록 {s['sales']:,}상자({s['sales_src']})는 필지 상한 {cap:,}상자 안쪽이고, "
                     '네 가지 사실이 모두 맞습니다.')
    return ' '.join(parts)


@st.cache_data
def ranking() -> pd.DataFrame:
    rows = []
    for s in SELLERS:
        cap = cap_of(s)
        rows.append(dict(id=s['id'], 판매처=s['name'], 채널=s['channel'], 지역=s['area'],
                         판매량=sales_text(s), 출처=s['sales_src'] or '—',
                         필지상한=f'{cap:,}상자' if cap else '미확인',
                         불일치=f'{mismatches(s)} / 4', 등급=grade_of(s), 다음조치=s['next'],
                         _n=mismatches(s),
                         _ratio=s['sales'] / cap if (cap and s['sales'] is not None) else 0.0))
    df = pd.DataFrame(rows)
    df['_g'] = df['등급'].map(GRADES.index)
    df = df.sort_values(['_g', '_n', '_ratio'], ascending=[True, False, False]).reset_index(drop=True)
    df.insert(0, '순위', range(1, len(df) + 1))
    return df.drop(columns=['_n', '_ratio', '_g'])


def seller(sid: str) -> dict:
    return next(s for s in SELLERS if s['id'] == sid)


@st.cache_data
def season_curve() -> pd.DataFrame:
    """해남 전체 위성 수확 판독 누적 (만 상자, 테스트 데이터).
    해남 전체 '해남산' 판매량은 확보할 수 있는 자료가 없어 그리지 않습니다."""
    return pd.DataFrame({
        '날짜': pd.to_datetime(['2026-11-03', '2026-11-10', '2026-11-17', '2026-11-24', '2026-12-01']),
        '위성 수확량': [32, 74, 128, 186, 248],
    })


SMS_RULES = pd.DataFrame([
    ('판매처가 적은 밭 지번이 있음', '그 밭 주인 농가', '“이 판매처에 배추를 판 적 있으세요? 1 있음 / 2 없음”', '알리지 않음'),
    ('밭 주인이 ‘2 없음’ 답장', '그 농가 + 마을 이장', '내 밭 주소가 다른 판매처에 쓰였다는 도용 알림', '알리지 않음 (점검 1순위로)'),
    ('‘확인 요청’ 등급 (정보 부족)', '판매처', '사 온 밭이 있으면 지번을 알려 달라는 소명 요청', '알림 (억울한 경우 대비)'),
    ('8~9월 위성 재배 필지 판독', '해당 농가', '올해 배추를 심은 필지가 맞는지 확인', '해당 없음'),
    ('시즌 종료', '수신 동의 농가 전체', '올해 점검 결과와 내 밭 이름이 쓰인 곳 요약', '해당 없음'),
], columns=['이럴 때 (탐지 결과)', '받는 사람', '문자 내용', '판매처에 알리나'])

SMS_LOG = pd.DataFrame([
    ('09:30', '도용 알림', '송지면 박○○ 님 · 이장', '발송됨', 's1'),
    ('09:12', '밭 주인 매입 확인', '송지면 박○○ 님', '답장 2 (판 적 없음) → 해남○○농장 도용 의심', 's1'),
    ('09:05', '소명 요청', '해남배추가상마켓', '답장 대기', 's4'),
    ('08:40', '밭 주인 매입 확인', '황산면 김○○ 님', '답장 1 (판 적 있음) → 가상영농조합 상한에 반영', 's6'),
    ('08:31', '밭 주인 매입 확인', '산이면 최○○ 님', '답장 대기 · 48시간 뒤 이장 확인 요청', 's3'),
], columns=['시각', '종류', '받는 사람', '결과', 'seller'])


def owner_sms(s: dict) -> str:
    """밭 주인에게 보내는 매입 확인 문자. 링크·개인정보 요구 없이 숫자 하나로 답하게 합니다."""
    return (f"[BET CHU] {s['owner'].replace(' 님', '')} 님, ‘{s['name']}’이 어르신 밭({s['parcel']})에서 "
            '배추를 샀다고 적었습니다.\n\n판 적이 있으시면 1, 없으시면 2로 답장 주세요.\n\n'
            '문의: BET CHU 담당 061-○○○-○○○○')


@st.cache_data
def parcels() -> pd.DataFrame:
    """판매처가 '재배지'로 적은 필지와 위성 판독 결과."""
    rows = []
    for s in SELLERS:
        if s['parcel'] is None:
            continue
        rows.append(dict(지번=s['parcel'], 면적_ha=s['ha'], 지목=s['jimok'],
                         위성판독=s['sat'] if s['jimok'] == '전' else '배추밭 아님',
                         수확일=s['harvest'], 적은판매처=s['name'], 소유농가=s['owner'],
                         소유자답장=s['reply'] or '답장 대기'))
    return pd.DataFrame(rows)


def field_map_svg(s: dict) -> str:
    """위성으로 본 신고 필지 도식. 빨간 테두리 = 판매처가 '우리 배추밭'이라 적은 지번."""
    lot = (s['parcel'] or '').split()[-1]
    claimed_fill = '#CFC6B8' if s['jimok'] != '전' else ('#8DB86B' if s['sat'] == '수확 전' else '#BCD3A2')
    claimed_text = f"{lot} ({s['jimok']})" if s['jimok'] != '전' else f"{lot} · {s['sat']}"
    return f"""
<svg viewBox="0 0 400 240" role="img" aria-label="신고 필지 위성 판독 도식: {claimed_text}" style="width:100%;height:auto;border-radius:4px;background:#EEF2EA">
  <rect x="25" y="20" width="135" height="95" fill="#8DB86B" stroke="#fff" stroke-width="3"/>
  <text x="92" y="72" text-anchor="middle" font-size="13" fill="#15301F">배추 · 수확 전</text>
  <rect x="170" y="20" width="110" height="95" fill="#8DB86B" stroke="#fff" stroke-width="3"/>
  <text x="225" y="72" text-anchor="middle" font-size="13" fill="#15301F">배추 · 수확 전</text>
  <rect x="290" y="20" width="85" height="95" fill="#BCD3A2" stroke="#fff" stroke-width="3"/>
  <text x="332" y="72" text-anchor="middle" font-size="13" fill="#15301F">수확 완료</text>
  <path d="M0 140 Q 200 120 400 140" stroke="#D9CDB4" stroke-width="12" fill="none"/>
  <rect x="60" y="165" width="95" height="55" fill="{claimed_fill}" stroke="#B03A2E" stroke-width="5"/>
  <text x="107" y="198" text-anchor="middle" font-size="13" font-weight="700" fill="#15301F">{claimed_text}</text>
  <rect x="175" y="165" width="195" height="55" fill="#8DB86B" stroke="#fff" stroke-width="3"/>
</svg>"""
