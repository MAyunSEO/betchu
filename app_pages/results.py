import streamlit as st

from guard_data import GRADE_COLORS, GRADES, ranking
from staff_ui import as_of_text, page_head

page_head('점검 결과', f'판매처 화면에서 정한 조치 · {as_of_text()}')

done = st.session_state.get('actions', {})
df = ranking()
df['점검반 조치'] = df['id'].map(lambda i: done.get(i, '—'))

with st.container(horizontal=True, key='kpi_results'):
    st.metric('조치를 정한 판매처', f'{len(done)}곳')
    st.metric('농관원에 넘김', f"{sum(v == '농관원에 넘기기' for v in done.values())}곳")
    st.metric('현장 점검 배정', f"{sum(v.startswith('현장') for v in done.values())}곳")
    st.metric('이상 없음', f"{sum(v == '이상 없음' for v in done.values())}곳")

if not done:
    st.caption('아직 정한 조치가 없습니다. 판매처 화면에서 조치 버튼을 누르면 여기에 모입니다.')

st.dataframe(
    df.assign(등급=df['등급'].map(lambda g: [g]))[['순위', '판매처', '채널', '등급', '불일치', '다음조치', '점검반 조치']],
    hide_index=True,
    column_config={
        '순위': st.column_config.NumberColumn(width=50),
        '등급': st.column_config.MultiselectColumn('등급', options=GRADES, color=GRADE_COLORS),
        '불일치': '사실 불일치',
        '다음조치': '자동 제안 조치',
    },
    alt='판매처별 등급과 자동 제안 조치, 점검반이 정한 조치',
)
st.caption('조치 기록은 화면을 연 동안만 남습니다 (시연용). 운영 시 점검 기록 데이터베이스에 저장합니다.')
