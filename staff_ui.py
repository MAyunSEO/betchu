"""점검반 화면 공통 꾸밈: 발표자료처럼 짙은 초록 강조 카드."""
import streamlit as st

from guard_data import AS_OF, GRADE_BADGE

WEEKDAY = '월화수목금토일'


def style() -> None:
    st.html("""<style>
.st-key-dark_card, .st-key-ai_note { background:#15301F; border-color:#15301F !important; }
.st-key-dark_card p, .st-key-dark_card div, .st-key-ai_note p { color:#F3F1E8 !important; }
.st-key-ai_note { border-radius:1rem; padding:1.1rem 1.5rem; }
.st-key-dark_card strong, .st-key-ai_note strong { color:#C8E06B !important; }
</style>""")


def page_head(kicker: str, title: str, right: str) -> None:
    """작은 머리말 + 큰 제목 + 오른쪽 안내."""
    with st.container(horizontal=True, vertical_alignment='bottom'):
        with st.container(gap=None):
            st.markdown(f':green[**{kicker}**]')
            st.title(title, anchor=False)
        st.caption(right, width='content')


def as_of_text() -> str:
    return f"{AS_OF.month}월 {AS_OF.day}일({WEEKDAY[AS_OF.weekday()]}) 기준 · 테스트(가상) 데이터"


def grade_badge(grade: str) -> str:
    return f':{GRADE_BADGE[grade]}-badge[{grade}]'
