from pathlib import Path

import streamlit as st

from guard_data import STAFF_CODE

# 로고: assets/logo.png를 넣으면 헤더·브라우저 탭에 자동으로 쓰입니다. 없으면 글자 로고만 보여요.
LOGO = Path('assets/logo.png')
HAS_LOGO = LOGO.exists()

st.set_page_config(page_title='BET CHU', page_icon=str(LOGO) if HAS_LOGO else ':material/eco:', layout='wide')
if HAS_LOGO:
    st.logo(str(LOGO), size='large')
st.html(Path('assets/style.css'))

farmer = st.Page('app_pages/farmer.py', title='농가', icon=':material/agriculture:', default=True,
                 help='내 배추 판매량, 내 농가 이름으로 파는 곳, 받을 수 있는 지원을 확인합니다.')
staff_pages = [
    st.Page('app_pages/dashboard.py', title='대시보드', icon=':material/dashboard:',
            help='오늘 점검할 판매처, AI 이상 탐지 요약, 자동 문자 현황'),
    st.Page('app_pages/seller.py', title='판매처', icon=':material/storefront:',
            help='판매처 한 곳의 사실 대조, 판매 기록과 필지 상한, AI 결과, 조치'),
    st.Page('app_pages/sms.py', title='자동 문자', icon=':material/sms:',
            help='발송 규칙, 문장 미리보기, 오늘 발송 기록'),
    st.Page('app_pages/parcels.py', title='필지·농가', icon=':material/map:',
            help='판매처가 재배지로 적은 필지와 밭 주인 답장'),
    st.Page('app_pages/ai_lab.py', title='AI 시연·검증', icon=':material/tune:',
            help='값을 바꿔 모델 추론을 확인하고, 가상 테스트 데이터 검증 결과를 봅니다.'),
    st.Page('app_pages/results.py', title='점검 결과', icon=':material/fact_check:',
            help='판매처별로 정한 조치 모아 보기'),
]
page = st.navigation({'': [farmer], '점검반': staff_pages}, position='top')
is_staff_page = page.url_path in {p.url_path for p in staff_pages}

# 모든 화면 맨 위 브랜드 줄
with st.container(key='brandbar', horizontal=True, vertical_alignment='center'):
    st.markdown(('' if HAS_LOGO else '**BET CHU** 🥬　')
                + (':gray[해남 배추 원산지 점검 지원]' if is_staff_page else ':gray[해남 배추 농가 판매 확인]'),
                width='content')
    st.space('stretch')
    st.caption('시연용 서비스 · 화면의 모든 데이터는 가상입니다', width='content')

# 점검반 화면은 직원만 (시연용 코드 · 운영 시 직원 계정 로그인으로 교체)
if is_staff_page and not st.session_state.get('staff'):
    with st.container(horizontal_alignment='center'):
        with st.container(border=True, width=420):
            st.subheader('점검반 로그인', anchor=False)
            st.markdown('판매처 점검 정보와 농가 정보가 있어 점검반 직원만 볼 수 있습니다.')
            with st.form('staff_login', border=False):
                code = st.text_input('점검반 코드', type='password', placeholder='코드 입력')
                if st.form_submit_button('로그인', type='primary', width='stretch'):
                    if code.strip() == STAFF_CODE:
                        st.session_state.staff = True
                        st.rerun()
                    st.error('코드가 맞지 않습니다.')
            st.caption(f'시연용 코드: {STAFF_CODE}')
    st.stop()

page.run()
