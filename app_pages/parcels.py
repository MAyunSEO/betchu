import streamlit as st

from guard_data import parcels
from staff_ui import as_of_text, page_head, style

style()
page_head('판매처가 ‘재배지’라고 적은 밭', '필지·농가', as_of_text())

df = parcels()
not_field = int((df['지목'] != '전').sum())
denied = int(df['소유자답장'].str.startswith('2').sum())
waiting = int((df['소유자답장'] == '답장 대기').sum())
with st.container(horizontal=True):
    st.metric('판매처가 적은 필지', f'{len(df)}곳', border=True)
    st.metric('배추밭이 아닌 지번', f'{not_field}곳', border=True)
    st.metric('밭 주인 “판 적 없음”', f'{denied}곳', border=True)
    st.metric('밭 주인 답장 대기', f'{waiting}곳', border=True)

only = st.segmented_control('보기', ['전체', '확인 필요만'], default='전체', required=True,
                            label_visibility='collapsed', key='parcel_view')
if only == '확인 필요만':
    df = df[(df['지목'] != '전') | df['소유자답장'].str.startswith('2') | (df['소유자답장'] == '답장 대기')]
st.dataframe(df, hide_index=True, column_config={
    '면적_ha': st.column_config.NumberColumn('면적', format='%.2f ha'),
    '위성판독': '위성 판독',
    '수확일': st.column_config.DateColumn('위성 수확일', format='MM/DD'),
    '적은판매처': '이 지번을 적은 판매처',
    '소유농가': '소유 농가',
    '소유자답장': '밭 주인 답장',
}, alt='판매처가 재배지로 적은 필지와 지목, 위성 판독, 밭 주인 답장')
st.caption('지목·소유자는 지적 자료, 수확일은 농림위성 판독, 답장은 매입 확인 문자 기록입니다. 모두 발표용 가상 데이터예요.')
