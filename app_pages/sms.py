import streamlit as st

from guard_data import SMS_LOG, SMS_RULES, owner_sms, seller
from staff_ui import page_head

page_head('자동 문자', '문자 발송 연동(SOLAPI)은 설계만 했고 아직 구현하지 않았습니다 · 이번 달 312건, 약 1.4만 원 (장문 45원)')

st.subheader('발송 규칙', anchor=False)
st.dataframe(SMS_RULES, hide_index=True, alt='탐지 결과별 문자 받는 사람과 내용, 판매처에 알리는지 여부')

left, right = st.columns([1, 1.7], gap='large')
example = seller('s1')
text = owner_sms(example)
with left:
    st.subheader('문장 미리보기', anchor=False)
    st.caption(f"받는 사람: {example['owner']} (지번 {example['parcel'].split()[-1]} 소유) · 장문 {len(text)}자")
    with st.container(key='note_sms'):
        st.markdown(text.replace('\n', '  \n'))
    st.markdown('**발송 전 자동 검사**')
    st.markdown('- 링크 없음\n- 개인정보·금융정보를 묻지 않음\n- 답은 숫자 하나\n- 규칙이 찾은 사실만 넣음')
    st.caption('정해진 문장 틀에 탐지된 사실을 넣어 만듭니다. AI가 쓰는 문장이 아닙니다.')

with right:
    st.subheader('오늘 발송 기록', anchor=False)
    st.dataframe(SMS_LOG.drop(columns=['seller']), hide_index=True,
                 alt='오늘 나간 자동 문자와 답장 결과, 박○○ 님 답장 2로 해남○○농장 도용 의심')

st.subheader('받는 사람 휴대폰 화면', anchor=False)
with st.container(horizontal_alignment='center'):
    with st.container(border=True, width=420):
        st.markdown('**BET CHU 안내**')
        st.caption('12월 1일 (화) 오전 9:12 · 미리 안내한 발신 번호')
        with st.chat_message('assistant', avatar=':material/sms:'):
            st.markdown(text.replace('\n', '  \n').replace('1,', '**1**,').replace('2로', '**2**로'))
        with st.chat_message('user', avatar=':material/person:'):
            st.markdown('**2**')
        st.caption('오전 9:30')
        with st.chat_message('assistant', avatar=':material/sms:'):
            st.markdown('[BET CHU] 답장 고맙습니다. 어르신 밭 주소가 다른 판매처에 쓰인 것으로 보여 점검반이 확인합니다.  \n\n'
                        '따로 하실 일은 없습니다. 이장님께도 같은 내용을 알려 드렸습니다.')
