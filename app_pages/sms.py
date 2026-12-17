import streamlit as st

from guard_data import SMS_LOG, SMS_RULES, owner_sms, seller
from staff_ui import page_head, style

style()
page_head('이상이 잡히면 규칙대로 자동 발송', '자동 문자', '발신 번호: 해남군 공식 번호 (발표용)')
with st.container(horizontal=True, horizontal_alignment='right', vertical_alignment='center'):
    st.markdown(':green-badge[SOLAPI 연동 · 발표용 설계 (미구현)]', width='content')
    st.caption('이번 달 312건 · 약 1.4만 원 (장문 45원)', width='content')

st.subheader('언제, 누구에게 보내나', anchor=False)
st.dataframe(SMS_RULES, hide_index=True, alt='탐지 결과별 문자 받는 사람과 내용, 판매처에 알리는지 여부')

left, right = st.columns([1, 1.8], gap='large')
example = seller('s1')
with left:
    with st.container(border=True):
        with st.container(horizontal=True, vertical_alignment='center'):
            st.markdown('**AI가 쓴 문장 미리보기**')
            st.caption('LLM · 탐지 이유를 쉬운 말로', width='content')
        text = owner_sms(example)
        st.caption(f"받는 사람: {example['owner']} (지번 {example['parcel'].split()[-1]} 소유) · "
                   f"장문 문자 {len(text)}자")
        with st.container(border=True):
            st.markdown(text.replace('\n', '  \n'))
        st.markdown(':green-badge[링크 없음] :green-badge[개인정보·금융정보 요구 없음] '
                    ':green-badge[답은 숫자 하나] :green-badge[근거는 규칙의 사실 그대로]')
        st.caption('※ 발표용: 문장 틀에 사실을 넣어 만들었어요. 운영 시 LLM이 쓰고, 발송 전에 위 네 가지를 자동 검사합니다.')

with right:
    st.subheader('오늘 발송 기록', anchor=False)
    st.dataframe(SMS_LOG.drop(columns=['seller']), hide_index=True,
                 alt='오늘 나간 자동 문자와 답장 결과, 박○○ 님 답장 2로 해남○○농장 도용 의심')

st.subheader('어르신 휴대폰에서는 이렇게 보여요', anchor=False)
with st.container(horizontal_alignment='center'):
    with st.container(border=True, width=440):
        with st.container(horizontal=True, vertical_alignment='center'):
            st.markdown('### 해남군')
            st.caption('공식 번호 · 마을방송 때 안내받은 번호')
        st.caption('12월 1일 (화) 오전 9:12')
        with st.chat_message('해남군', avatar=':material/account_balance:'):
            st.markdown(text.replace('\n', '  \n').replace('1,', '**1**,').replace('2로', '**2**로'))
        with st.chat_message('user', avatar=':material/person:'):
            st.markdown('**2**')
        st.caption('오전 9:30')
        with st.chat_message('해남군', avatar=':material/account_balance:'):
            st.markdown('[해남군] 답장 고맙습니다. 어르신 밭 주소가 다른 판매처에 쓰인 것으로 보여 '
                        '**점검반이 확인**합니다.  \n\n따로 하실 일은 없습니다. 이장님께도 같은 내용을 알려 드렸습니다.')
