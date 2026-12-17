BET CHU 실행 방법 (Windows VS Code 터미널)
1. 압축 해제 후 해당 폴더 열기
2. python -m pip install -r requirements.txt
3. python -m streamlit run app.py
가상 데이터가 자동으로 표시됩니다.

화면 구성 (위쪽 메뉴)
- 어르신 · 내 농가 판매량 (app_pages/farmer.py)  체험 계정: 김순자 · 010-1234-5678 · 인증번호 123456
- 점검반 > 대시보드 / 판매처 / 자동 문자 / 필지·농가 / 점검 결과 (app_pages/*.py)  체험 코드: HN2026

Streamlit Community Cloud 배포
1. 이 폴더를 GitHub 저장소에 올리기 (.venv 등은 .gitignore로 제외됨)
2. https://share.streamlit.io 에서 GitHub 계정으로 로그인 → Create app
3. Repository: 올린 저장소 / Branch: main / Main file path: app.py
4. Advanced settings → Python version: 3.12
5. Deploy

파일
- app.py        메뉴와 점검반 입장 확인
- guard_data.py 점검반 가상 데이터와 판정 규칙 (필지 상한 = 면적 × ha당 4,500상자, 네 가지 사실 대조)
- staff_ui.py   점검반 화면 공통 꾸밈
