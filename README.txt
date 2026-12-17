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
- ai_model.py   AI 이상 탐지 (scikit-learn IsolationForest, 비지도 학습)

AI 이상 탐지 (점검반 > 대시보드 아래쪽, AI 모델 검증 메뉴)
- 시연용 가상 판매처 500곳(정상 판매·정상 외부 매입·초과 판매·수확 시기 불일치·저가 판매·복합 이상)을
  만들어 학습 350 / 테스트 150으로 나누고, 학습 데이터 입력 변수만으로 IsolationForest를 학습합니다.
- 모델 2개: 판매량 포함 모델(공급 대비 판매율·수확 전 판매 일수·시세 대비 가격),
  판매량 미확보 모델(수확 전 판매 일수·시세 대비 가격). 판매량이 없는 판매처는 숫자를 지어내지 않고 미확보 모델로 판정.
- 판매량은 확보된 판매 기록(해남미소 판매 기록·농협 출하 기록·판매처 제출 자료)만 씁니다. 정답·패턴은 입력에 없음.
- AI 이상 점수 = 100 / (1 + e^(decision_function / 0.05)). 50점 이상 = 모델의 이상치(−1) 판정.
- 검증 지표(Precision·Recall·F1·Accuracy·혼동행렬, 모델별 따로)는 가상 테스트 데이터 결과이며 실제 원산지 위반 탐지 정확도가 아닙니다.
- AI 이상치는 '점검해 볼 만한 곳'이라는 뜻이며 원산지 위반 확정이 아닙니다.
- 모델은 서버 시작 후 한 번만 학습합니다(st.cache_resource). 코드를 바꿨다면 Streamlit을 다시 시작하세요.
