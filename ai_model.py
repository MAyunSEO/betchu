"""AI 이상 탐지: scikit-learn IsolationForest (비지도 학습).

주의: 학습·검증 데이터는 모두 시연용 '가상 판매처' 500곳입니다. 실제 판매처나 실제 원산지 위반 자료가
아니며, 여기서 나오는 이상치는 '점검해 볼 만한 판매처'라는 뜻이지 위반 확정이 아닙니다.

흐름
1. make_virtual_sellers(): 판매처 자료와 같은 칸(ha, ext, sales, sale_start, price, harvest …)으로
   가상 판매처 500곳을 만들고, 패턴(정상 판매·초과 판매 등)과 정답(is_anomaly)을 따로 붙입니다.
   판매량은 현실처럼 일부(약 60%)만 확보된 것으로 둡니다.
2. features_of(): 판매처 사실을 모델 입력 변수로 바꿉니다. 정답·패턴은 넣지 않습니다.
3. 모델 2개를 학습합니다.
   - 판매량 포함 모델: 공급 대비 판매율 · 수확 전 판매 일수 · 시세 대비 가격 (판매량이 확보된 곳)
   - 판매량 미확보 모델: 수확 전 판매 일수 · 시세 대비 가격 (판매량이 없는 곳)
   판매처마다 자료가 있는 쪽 모델로 추론합니다. 없는 판매량을 지어내 채우지 않기 위해서예요.
4. 테스트 데이터에서만 Precision · Recall · F1 · Accuracy · 혼동행렬을 계산합니다 (가상 시나리오 검증).
   모델별(판매량 포함 / 미확보) 성능도 따로 계산합니다.
"""
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.ensemble import IsolationForest
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split

from guard_data import AS_OF, MARKET_PRICE, MAX_BOX_PER_HA, SELLERS, grade_of, mismatches

SEED = 42
TEST_SIZE = 0.3
CONTAMINATION = 0.12       # 이상으로 볼 비율 = 점검 여력에 맞춘 운영값 (상위 12%를 점검 후보로)
N_TREES = 300
SALES_KNOWN_RATE = 0.6     # 가상 데이터에서 판매량이 확보된 판매처 비율

FEATURES_FULL = ['sales_supply_ratio', 'pre_harvest_days', 'price_ratio']
FEATURES_NOSALES = ['pre_harvest_days', 'price_ratio']
FEATURES = FEATURES_FULL
FEATURE_KO = {
    'sales_supply_ratio': '공급 대비 판매율',
    'pre_harvest_days': '수확 전 판매 일수',
    'price_ratio': '시세 대비 가격',
}
MODEL_KO = {'full': '판매량 포함 모델', 'nosales': '판매량 미확보 모델'}

# 가상 판매처 패턴: (이름, 개수, 정답 이상 여부). 정답은 검증에만 쓰고 모델 입력에는 넣지 않습니다.
PATTERNS = [
    ('정상 판매', 300, 0),
    ('정상 외부 매입', 60, 0),       # 다른 농가 배추를 사 와서 판매량이 밭 상한보다 큼 (매입 확인됨)
    ('대량 판매', 40, 0),            # 큰 농가·법인: 물량은 많지만 밭 면적에 맞음
    ('할인 판매', 40, 0),            # 끝물·대량 구매 할인: 시세보다 조금 쌈
    ('초과 판매', 20, 1),
    ('수확 시기 불일치', 15, 1),
    ('저가 판매', 15, 1),
    ('복합 이상', 10, 1),            # 이상 패턴 합계 60곳 = 12% (현실처럼 드물게)
]

SCORE_SCALE = 0.05         # decision_function → 0~100 점수 환산 폭
REASON_MIN_SCORE = 30      # 점수가 이보다 낮으면 '주요 이상 변수'를 표시하지 않음
MIN_GAIN = 0.02            # 이 이상 decision_function을 움직인 변수만 '주요 이상 변수'로 표시

RULE_POINTS = {'우선 점검': 100, '확인 요청': 60, '관찰': 30, '정상': 0}


# ── 1. 입력 변수 ───────────────────────────────────────────────────────
def features_of(s: dict) -> dict:
    """판매처 사실 → 모델 입력 변수. 판매량이 없으면 공급 대비 판매율은 NaN (모델 선택에 씀)."""
    parcel_cap = (s.get('ha') or 0) * MAX_BOX_PER_HA
    supply = parcel_cap + float(s.get('ext') or 0)       # 외부 매입은 공급에 더함: 정상 매입은 의심하지 않도록
    if s.get('sat') == '수확 전':
        pre = (AS_OF - s['sale_start']).days              # 밭은 아직 수확 전인데 이미 판매 중
    elif s.get('harvest') is not None:
        pre = max(0, (s['harvest'] - s['sale_start']).days)  # 수확일보다 먼저 판매 시작
    else:
        pre = 0
    sales = s.get('sales')
    # 적게 판 것·비싸게 판 것은 의심할 일이 아니므로 그쪽 끝은 잘라 '수상한 쪽'만 드물게 보이게 합니다.
    return {
        'sales_supply_ratio': np.nan if sales is None else max(sales / max(supply, 100.0), 0.5),
        'pre_harvest_days': float(max(pre, 0)),
        'price_ratio': min(s['price'] / MARKET_PRICE, 1.0),
    }


def feature_frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([features_of(r) for r in rows], columns=FEATURES_FULL)


def fmt_feature(name: str, v: float) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return '미확보'
    if name == 'sales_supply_ratio':
        return f'{v:.2f}배'
    if name == 'price_ratio':
        return f'{v:.0%}'
    return f'{v:.0f}일'


# ── 2. 가상 판매처 500곳 ───────────────────────────────────────────────
def make_virtual_sellers(seed: int = SEED) -> pd.DataFrame:
    """시연용 가상 판매처. 판매처 자료와 같은 칸 + pattern / is_anomaly (검증용 정답)."""
    rng = np.random.default_rng(seed)
    rows = []
    for pattern, count, label in PATTERNS:
        for _ in range(count):
            ha = round(float(rng.uniform(0.15, 3.0)), 2)
            if pattern == '대량 판매':
                ha = round(float(rng.uniform(3.0, 10.0)), 2)
            cap = ha * MAX_BOX_PER_HA
            ext = 0.0
            harvest = date(2026, 11, 1) + timedelta(days=int(rng.integers(0, 20)))
            start = harvest + timedelta(days=int(rng.integers(1, 10)))
            if rng.random() < 0.1:                                   # 상품을 미리 등록해 둔 정상 범위의 잡음
                start = harvest - timedelta(days=int(rng.integers(1, 4)))
            sell_rate = float(rng.uniform(0.2, 0.95))
            price_ratio = float(rng.uniform(0.9, 1.15))
            if pattern == '정상 판매' and rng.random() < 0.15:          # 경계 사례: 수율 좋은 해 · 할인 판매
                sell_rate = float(rng.uniform(0.9, 1.25))
                price_ratio = float(rng.uniform(0.82, 0.92))
            if pattern == '정상 외부 매입':
                ext = cap * float(rng.uniform(0.6, 3.0))             # 매입이 많아 판매량도 큼 (정상)
                sell_rate = float(rng.uniform(0.5, 0.95))
            elif pattern == '대량 판매':
                sell_rate = float(rng.uniform(0.7, 1.1))
            elif pattern == '할인 판매':
                price_ratio = float(rng.uniform(0.75, 0.9))
            elif pattern == '초과 판매':
                sell_rate = float(rng.uniform(1.25, 3.5))
            elif pattern == '수확 시기 불일치':
                start = harvest - timedelta(days=int(rng.integers(6, 21)))
            elif pattern == '저가 판매':
                price_ratio = float(rng.uniform(0.5, 0.75))
            elif pattern == '복합 이상':
                sell_rate = float(rng.uniform(1.1, 2.5))
                start = harvest - timedelta(days=int(rng.integers(3, 15)))
                price_ratio = float(rng.uniform(0.65, 0.88))
            known = rng.random() < SALES_KNOWN_RATE
            rows.append(dict(name=f'가상판매처-{len(rows) + 1:03d}', ha=ha, ext=int(round(ext)),
                             sales=int((cap + ext) * sell_rate) if known else None,
                             price=int(round(MARKET_PRICE * price_ratio, -2)),
                             sat='수확 완료', harvest=harvest, sale_start=start,
                             pattern=pattern, is_anomaly=label))
    return pd.DataFrame(rows).sample(frac=1, random_state=seed).reset_index(drop=True)


# ── 3. 학습 · 추론 ─────────────────────────────────────────────────────
@dataclass
class AIBundle:
    models: dict               # {'full': IsolationForest, 'nosales': IsolationForest}
    data: pd.DataFrame         # 가상 판매처 + 입력 변수 + split + AI 결과
    medians: pd.Series         # 학습 데이터 입력 변수 중앙값 (설명용)
    metrics: dict
    cm: np.ndarray
    model_metrics: pd.DataFrame
    by_pattern: pd.DataFrame
    model_cm: dict             # {'full': 혼동행렬, 'nosales': 혼동행렬}
    checks: dict               # 데이터 누수 점검 결과


def _fit(X: pd.DataFrame) -> IsolationForest:
    return IsolationForest(n_estimators=N_TREES, contamination=CONTAMINATION, random_state=SEED).fit(X)


def _to_score(dec: np.ndarray) -> np.ndarray:
    """AI 이상 점수 0~100 = 100 / (1 + e^(decision_function / 0.05)).

    decision_function이 0(모델의 이상 판정 경계)이면 50점, 음수(더 이상함)일수록 100에 가깝고
    양수(정상 쪽)일수록 0에 가까워요. 그래서 '50점 이상 = predict −1(이상치)'과 정확히 같습니다.
    """
    return np.round(100 / (1 + np.exp(np.asarray(dec, dtype=float) / SCORE_SCALE)), 1)


def _scores(y_true: pd.Series, y_pred: pd.Series) -> dict:
    """실제 예측값(predict = −1 → 1)과 정답 라벨로 계산. 이상(1)을 양성으로 봅니다."""
    y_true, y_pred = np.asarray(y_true, dtype=int), np.asarray(y_pred, dtype=int)
    return dict(precision=precision_score(y_true, y_pred, zero_division=0),
                recall=recall_score(y_true, y_pred, zero_division=0),
                f1=f1_score(y_true, y_pred, zero_division=0),
                accuracy=accuracy_score(y_true, y_pred))


@st.cache_resource(show_spinner='AI 모델 학습 중…')
def get_bundle() -> AIBundle:
    """가상 데이터 생성 → 학습/테스트 분리 → 모델 2개 학습 → 테스트 검증. 서버에서 한 번만 실행."""
    data = make_virtual_sellers()
    X = feature_frame(data.to_dict('records'))
    known = X['sales_supply_ratio'].notna()
    train_idx, test_idx = train_test_split(data.index, test_size=TEST_SIZE, stratify=data['pattern'],
                                           random_state=SEED)
    is_train = data.index.isin(train_idx)
    # 정답(is_anomaly)·패턴은 입력에 없음. 판매량 포함 모델은 판매량이 있는 학습 데이터로만 학습.
    models = {'full': _fit(X.loc[is_train & known, FEATURES_FULL]),
              'nosales': _fit(X.loc[is_train, FEATURES_NOSALES])}
    cols = {'full': FEATURES_FULL, 'nosales': FEATURES_NOSALES}

    data = pd.concat([data, X], axis=1)
    data['model'] = np.where(known, 'full', 'nosales')
    data['decision'] = np.nan
    data['ai_anomaly'] = False
    for key, model in models.items():
        rows = data['model'] == key
        data.loc[rows, 'decision'] = model.decision_function(data.loc[rows, cols[key]])
        data.loc[rows, 'ai_anomaly'] = model.predict(data.loc[rows, cols[key]]) == -1
    data['ai_score'] = _to_score(data['decision'])
    data['ai_anomaly'] = data['ai_anomaly'].astype(bool)
    data['split'] = np.where(is_train, '학습', '테스트')

    test = data[~is_train]
    y_true, y_pred = test['is_anomaly'].astype(int), test['ai_anomaly'].astype(int)
    metrics = _scores(y_true, y_pred) | dict(n_train=int(is_train.sum()), n_test=len(test))
    model_metrics = pd.DataFrame([
        dict(모델=MODEL_KO[k], 테스트_수=int((test['model'] == k).sum()),
             정답_이상=int(test.loc[test['model'] == k, 'is_anomaly'].sum()),
             **_scores(test.loc[test['model'] == k, 'is_anomaly'], test.loc[test['model'] == k, 'ai_anomaly']))
        for k in models])
    model_cm = {k: confusion_matrix(test.loc[test['model'] == k, 'is_anomaly'].astype(int),
                                    test.loc[test['model'] == k, 'ai_anomaly'].astype(int), labels=[0, 1])
                for k in models}
    # 데이터 누수 점검: 학습·테스트가 겹치지 않는지, 정답·패턴이 모델 입력에 없는지 실제 모델에서 확인
    used = {k: list(mdl.feature_names_in_) for k, mdl in models.items()}
    checks = dict(overlap=len(set(train_idx) & set(test_idx)),
                  features=used,
                  label_in_features=any(c in ('is_anomaly', 'pattern') for cols_ in used.values() for c in cols_),
                  n_train_full=int((is_train & known).sum()), n_train_nosales=int(is_train.sum()))
    by_pattern = (test.assign(확보=test['model'] == 'full')
                  .groupby('pattern', sort=False)
                  .apply(lambda g: pd.Series({
                      '테스트 수': len(g),
                      'AI 이상 판정': int(g['ai_anomaly'].sum()),
                      '판매량 확보 시 판정 비율': g.loc[g['확보'], 'ai_anomaly'].mean() if g['확보'].any() else np.nan,
                      '판매량 미확보 시 판정 비율': g.loc[~g['확보'], 'ai_anomaly'].mean() if (~g['확보']).any() else np.nan,
                  }), include_groups=False)
                  .reindex([p for p, _, _ in PATTERNS]).reset_index())
    by_pattern['정답'] = by_pattern['pattern'].map({p: '이상' if l else '정상' for p, _, l in PATTERNS})
    return AIBundle(models, data, X.loc[is_train].median(), metrics,
                    confusion_matrix(y_true, y_pred, labels=[0, 1]), model_metrics, by_pattern, model_cm, checks)


def assess(b: AIBundle, s: dict) -> dict:
    """판매처 한 곳을 학습된 모델로 추론하고, 이상 점수를 올린 변수를 찾습니다.

    판매량이 있으면 '판매량 포함 모델', 없으면 '판매량 미확보 모델'을 씁니다.
    주요 이상 변수: 변수 하나를 학습 데이터 중앙값으로 바꿔 다시 추론했을 때 decision_function이
    얼마나 정상 쪽으로 움직이는지 (값이 클수록 그 변수가 이상 판정에 크게 기여).
    """
    f = features_of(s)
    key = 'nosales' if np.isnan(f['sales_supply_ratio']) else 'full'
    cols = FEATURES_FULL if key == 'full' else FEATURES_NOSALES
    model = b.models[key]
    x = pd.DataFrame([{c: f[c] for c in cols}])
    dec = float(model.decision_function(x)[0])
    probe = pd.concat([x] * len(cols), ignore_index=True)
    for i, c in enumerate(cols):
        probe.loc[i, c] = b.medians[c]
    gain = model.decision_function(probe) - dec
    reasons = [dict(변수=FEATURE_KO[c], 값=fmt_feature(c, x.loc[0, c]), 보통=fmt_feature(c, b.medians[c]),
                    기여=round(float(g), 4))
               for c, g in sorted(zip(cols, gain), key=lambda t: -t[1]) if g > MIN_GAIN]
    score = float(_to_score(dec))
    if score < REASON_MIN_SCORE:
        reasons = []
    return dict(features=f, model=key, model_ko=MODEL_KO[key], decision=dec, score=score,
                anomaly=bool(model.predict(x)[0] == -1), reasons=reasons)


def priority_of(grade: str, ai_score: float) -> float:
    """점검 우선순위 점수 = 규칙 등급 점수 50% + AI 이상 점수 50%."""
    return round(0.5 * RULE_POINTS[grade] + 0.5 * ai_score, 1)


def seller_table(b: AIBundle, override: dict | None = None) -> pd.DataFrame:
    """대시보드용: 판매처마다 규칙 판정과 AI 판정을 나란히. override로 한 곳의 값을 바꿔 다시 계산.

    override가 없으면 서버에서 한 번 계산한 표를 복사해 돌려줍니다 (입력을 바꿀 때마다 13곳을 다시
    추론하지 않도록). 원본 판매처 자료(SELLERS)는 바꾸지 않습니다.
    """
    if override is None:
        return _base_table(b).copy()
    return _build_table(b, override)


def rank_if(b: AIBundle, s: dict, priority: float) -> tuple[int, int]:
    """판매처 s의 우선순위 점수가 priority일 때 목록에서 몇 위인지 (목록에 없는 시연용 판매처도 가능)."""
    others = _base_table(b)
    others = others[others['id'] != s.get('id')]
    return int((others['우선순위점수'] > priority).sum()) + 1, len(others) + 1


@st.cache_data(show_spinner=False)
def _base_table(_b: AIBundle) -> pd.DataFrame:
    return _build_table(_b, None)


def _build_table(b: AIBundle, override: dict | None) -> pd.DataFrame:
    rows = []
    for s in SELLERS:
        s = override if override and override['id'] == s['id'] else s
        a, grade = assess(b, s), grade_of(s)
        rule_flag = grade in ('우선 점검', '확인 요청')
        rows.append(dict(id=s['id'], 판매처=s['name'], 규칙등급=grade, 규칙불일치=f'{mismatches(s)} / 4',
                         AI점수=a['score'], AI판정='이상' if a['anomaly'] else '정상', AI모델=a['model_ko'],
                         주요변수=', '.join(f"{r['변수']} {r['값']}" for r in a['reasons'][:2]) or '—',
                         비교=('둘 다 점검' if rule_flag and a['anomaly'] else '규칙만 점검' if rule_flag
                             else 'AI만 이상' if a['anomaly'] else '둘 다 정상'),
                         우선순위점수=priority_of(grade, a['score'])))
    df = pd.DataFrame(rows).sort_values('우선순위점수', ascending=False).reset_index(drop=True)
    df.insert(0, '우선순위', range(1, len(df) + 1))
    return df
