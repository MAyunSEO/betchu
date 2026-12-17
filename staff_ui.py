"""화면 공통 요소: 페이지 머리, 기준일, 등급 표시, 그래프 색."""
import streamlit as st

from guard_data import AS_OF, GRADE_BADGE

WEEKDAY = '월화수목금토일'

# 그래프 색: 테마(config.toml)와 같은 값. 빨강·주황은 위험 표시에만 씁니다.
GREEN = '#2E6B3F'
GREEN_LIGHT = '#8FB28A'
BEIGE = '#C9B98F'
GRAY = '#6E776F'
GRAY_LIGHT = '#C8CCC5'
RED = '#B23A2B'
ORANGE = '#B86E14'
AXIS = {'axisLine': {'lineStyle': {'color': '#D5D0C2'}}, 'axisLabel': {'color': '#4A544C'},
        'splitLine': {'lineStyle': {'color': '#ECE8DD'}}}


def page_head(title: str, note: str = '') -> None:
    """페이지 제목과 오른쪽 기준 안내 한 줄."""
    with st.container(horizontal=True, vertical_alignment='bottom'):
        st.title(title, anchor=False, width='content')
        st.space('stretch')
        if note:
            st.caption(note, width='content')


def as_of_text() -> str:
    return f"{AS_OF.month}월 {AS_OF.day}일({WEEKDAY[AS_OF.weekday()]}) 기준 · 가상 데이터"


def grade_badge(grade: str) -> str:
    return f':{GRADE_BADGE[grade]}-badge[{grade}]'


def note_key(grade: str) -> str:
    """판정 근거 글 왼쪽 선 색: 등급에 맞춰."""
    return {'우선 점검': 'note_red', '확인 요청': 'note_orange', '관찰': 'note_gray'}.get(grade, 'note')
