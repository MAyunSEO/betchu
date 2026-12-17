import streamlit as st

from guard_data import STAFF_CODE

st.set_page_config(page_icon='🥬', layout='wide')

farmer = st.Page('app_pages/farmer.py', title='어르신 · 내 농가 판매량', icon=':material/agriculture:',
                 default=True, help='어르신이 내 농가 판매량과 내 이름으로 파는 곳, 받을 수 있는 도움을 확인하는 화면이에요.')
staff_pages = [
    st.Page('app_pages/dashboard.py', title='대시보드', icon=':material/dashboard:',
            help='오늘 먼저 볼 판매처 순위, 위성 수확 판독, 방금 나간 자동 문자, AI 이상 탐지 요약을 봅니다.'),
    st.Page('app_pages/seller.py', title='판매처', icon=':material/storefront:',
            help='판매처 한 곳의 네 가지 사실 불일치, 위성 필지, 판매 기록과 필지 상한, AI 결과를 보고 조치를 정합니다.'),
    st.Page('app_pages/sms.py', title='자동 문자', icon=':material/sms:',
            help='탐지 결과에 따라 누구에게 어떤 문자를 보내는지와 오늘 발송 기록을 봅니다.'),
    st.Page('app_pages/parcels.py', title='필지·농가', icon=':material/map:',
            help='판매처가 재배지로 적은 필지의 지목·위성 판독과 소유 농가 답장을 봅니다.'),
    st.Page('app_pages/ai_lab.py', title='AI 시연·검증', icon=':material/neurology:',
            help='가상 데이터로 학습한 IsolationForest 모델에 값을 바꿔 넣어 실시간으로 추론하고, 가상 테스트 데이터 검증 결과를 봅니다.'),
    st.Page('app_pages/results.py', title='점검 결과', icon=':material/fact_check:',
            help='점검반이 정한 조치와 판매처별 진행 상황을 모아 봅니다.'),
]
page = st.navigation({'': [farmer], '점검반': staff_pages}, position='top')

# 점검반 페이지는 직원만: 들어오기 전에 코드를 확인합니다 (발표용 · 운영 시 직원 계정 로그인)
if page.url_path in {p.url_path for p in staff_pages} and not st.session_state.get('staff'):
    with st.container(horizontal_alignment='center'):
        with st.container(border=True, width=460):
            st.header(':material/lock: 점검반 들어가기', anchor=False)
            st.markdown('판매처 의심 순위와 농가 정보가 있어 **점검반 직원만** 볼 수 있어요.')
            with st.form('staff_login', border=False):
                code = st.text_input('점검반 코드', type='password', placeholder='코드를 넣어 주세요')
                if st.form_submit_button('들어가기', type='primary', width='stretch'):
                    if code.strip() == STAFF_CODE:
                        st.session_state.staff = True
                        st.rerun()
                    st.error('코드가 맞지 않아요.')
            st.caption(f'※ 발표용 체험 코드: {STAFF_CODE}')
    st.stop()

page.run()
