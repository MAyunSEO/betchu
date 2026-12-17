"""AI 이상 탐지: scikit-learn IsolationForest (비지도 학습).

⚠️ 학습·검증 데이터는 모두 시연용 '가상 판매처' 500곳입니다. 실제 판매처나 실제 원산지 위반 자료가
아니며, 여기서 나오는 이상치는 '점검해 볼 만한 판매처'라는 뜻이지 위반 확정이 아닙니다.

흐름
1. make_virtual_sellers(): 판매처 자료와 같은 칸(reviews, ha, ext, growth, harvest, first_review …)으로
   가상 판매처 500곳을 만들고, 패턴(정상 판매·초과 판매 등)과 정답(is_anomaly)을 따로 붙입니다.
2. features_of(): 판매처 한 곳의 사실을 모델 입력 변수 3개로 바꿉니다. 정답·패턴은 넣지 않습니다.
3. train_test_split → IsolationForest.fit(학습 데이터 입력 변수만) → predict / decision_function
4. 테스트 데이터에서만 Precision · Recall · F1 · 혼동행렬을 계산합니다 (가상 시나리오 검증).
"""
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.ensemble import IsolationForest
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split

from guard_data import AS_OF, MAX_BOX_PER_HA, SELLERS, grade_of, mismatches

SEED = 42
N_VIRTUAL = 500
TEST_SIZE = 0.3
CONTAMINATION = 0.12       # 이상으로 볼 비율 = 점검 여력에 맞춘 운영값 (상위 12%를 점검 후보로)
N_TREES = 300

FEATURES = ['sales_supply_ratio', 'review_growth', 'pre_harvest_days']
FEATURE_KO = {
    'sales_supply_ratio': '공급 대비 판매율',
    'review_growth': '리뷰 증가율',
    'pre_harvest_days': '수확 전 판매 일수',
}

# 가상 판매처 패턴: (이름, 개수, 정답 이상 여부). 정답은 검증에만 쓰고 모델 입력에는 넣지 않습니다.
PATTERNS = [
    ('정상 판매', 360, 0),
    ('정상 외부 매입', 80, 0),
    ('초과 판매', 20, 1),
    ('수확 시기 불일치', 15, 1),
    ('리뷰 급증', 15, 1),
    ('복합 이상', 10, 1),            # 이상 패턴 합계 60곳 = 12% (현실처럼 드물게)
]

RULE_POINTS = {'우선 점검': 100, '확인 요청': 60, '관찰': 30, '정상': 0}


# ── 1. 입력 변수 ───────────────────────────────────────────────────────
def features_of(s: dict) -> dict:
    """판매처 사실 → 모델 입력 변수. 기존 판매처 자료(guard_data.SELLERS)와 같은 칸 이름을 씁니다."""
    parcel_cap = (s.get('ha') or 0) * MAX_BOX_PER_HA
    ext = float(s.get('ext') or 0)
    supply = parcel_cap + ext
    if s.get('sat') == '수확 전':
        pre = (AS_OF - s['first_review']).days               # 밭은 아직 수확 전인데 이미 팔림
    elif s.get('harvest') is not None:
        pre = max(0, (s['harvest'] - s['first_review']).days)  # 수확일보다 먼저 '받았다' 후기
    else:
        pre = 0
    # 적게 판 것·리뷰가 줄어든 것은 의심할 일이 아니므로 아래쪽은 잘라 '많은 쪽'만 드물게 보이게 합니다.
    # 외부 매입은 따로 변수로 두지 않고 공급에 더해요: 정상 매입이 많다고 의심받지 않도록.
    return {
        'sales_supply_ratio': max(s['reviews'] / max(supply, 100.0), 0.5),  # 확인된 공급(밭+매입) 대비 판매
        'review_growth': max(float(s.get('growth', 1.0)), 1.0),
        'pre_harvest_days': float(max(pre, 0)),
    }


def feature_frame(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame([features_of(r) for r in rows], columns=FEATURES)


def fmt_feature(name: str, v: float) -> str:
    if name == 'sales_supply_ratio':
        return f'{v:.2f}배'
    if name == 'review_growth':
        return f'{v:.1f}배'
    return f'{v:.0f}일'


# ── 2. 가상 판매처 500곳 ───────────────────────────────────────────────
def make_virtual_sellers(seed: int = SEED) -> pd.DataFrame:
    """시연용 가상 판매처. 판매처 자료와 같은 칸 + pattern / is_anomaly (검증용 정답)."""
    rng = np.random.default_rng(seed)
    rows = []
    for pattern, count, label in PATTERNS:
        for _ in range(count):
            ha = round(float(rng.uniform(0.15, 3.0)), 2)
            cap = ha * MAX_BOX_PER_HA
            ext = 0.0
            harvest = date(2026, 11, 1) + timedelta(days=int(rng.integers(0, 20)))
            first = harvest + timedelta(days=int(rng.integers(1, 10)))
            if rng.random() < 0.1:                                   # 배송 일정 오차 (정상 범위의 잡음)
                first = harvest - timedelta(days=int(rng.integers(1, 4)))
            growth = float(rng.lognormal(0, 0.3))
            sell_rate = float(rng.uniform(0.2, 0.95))
            if pattern == '정상 판매' and rng.random() < 0.15:          # 경계 사례: 수율 좋은 해 · 김장 성수기
                sell_rate = float(rng.uniform(0.9, 1.25))
                growth = float(rng.uniform(1.4, 2.6))
            if pattern == '정상 외부 매입':
                ext = cap * float(rng.uniform(0.6, 3.0))             # 매입이 많아 판매량도 큼 (정상)
                growth = float(rng.lognormal(0.1, 0.3))
            elif pattern == '초과 판매':
                sell_rate = float(rng.uniform(1.25, 3.5))
            elif pattern == '수확 시기 불일치':
                first = harvest - timedelta(days=int(rng.integers(6, 21)))
            elif pattern == '리뷰 급증':
                growth = float(rng.uniform(2.6, 7.0))
            elif pattern == '복합 이상':
                sell_rate = float(rng.uniform(1.1, 2.5))
                first = harvest - timedelta(days=int(rng.integers(3, 15)))
                growth = float(rng.uniform(1.6, 5.0))
            rows.append(dict(name=f'가상판매처-{len(rows) + 1:03d}', ha=ha, ext=int(round(ext)),
                             reviews=int((cap + ext) * sell_rate), growth=round(growth, 2),
                             sat='수확 완료', harvest=harvest, first_review=first,
                             pattern=pattern, is_anomaly=label))
    return pd.DataFrame(rows).sample(frac=1, random_state=seed).reset_index(drop=True)


# ── 3. 학습 · 추론 ─────────────────────────────────────────────────────
@dataclass
class AIBundle:
    model: IsolationForest
    data: pd.DataFrame          # 가상 판매처 + 입력 변수 + split + AI 결과
    medians: pd.Series          # 학습 데이터 입력 변수 중앙값 (설명용)
    train_neg_sorted: np.ndarray
    metrics: dict
    cm: np.ndarray
    by_pattern: pd.DataFrame


@st.cache_resource(show_spinner='AI 모델 학습 중…')
def get_bundle() -> AIBundle:
    """가상 데이터 생성 → 학습/테스트 분리 → IsolationForest 학습 → 테스트 검증. 서버에서 한 번만 실행."""
    data = make_virtual_sellers()
    X = feature_frame(data.to_dict('records'))
    train_idx, test_idx = train_test_split(data.index, test_size=TEST_SIZE, stratify=data['pattern'],
                                           random_state=SEED)
    model = IsolationForest(n_estimators=N_TREES, contamination=CONTAMINATION, random_state=SEED)
    model.fit(X.loc[train_idx, FEATURES])                     # 정답(is_anomaly)·패턴은 입력에 없음

    dec = model.decision_function(X[FEATURES])                # 낮을수록 이상
    pred = model.predict(X[FEATURES]) == -1
    train_neg_sorted = np.sort(-dec[train_idx])
    data = pd.concat([data, X], axis=1)
    data['split'] = np.where(data.index.isin(test_idx), '테스트', '학습')
    data['decision'] = dec
    data['ai_score'] = _to_score(-dec, train_neg_sorted)
    data['ai_anomaly'] = pred

    test = data.loc[test_idx]
    y_true, y_pred = test['is_anomaly'].astype(int), test['ai_anomaly'].astype(int)
    metrics = dict(precision=precision_score(y_true, y_pred, zero_division=0),
                   recall=recall_score(y_true, y_pred, zero_division=0),
                   f1=f1_score(y_true, y_pred, zero_division=0),
                   n_train=len(train_idx), n_test=len(test_idx))
    by_pattern = (test.groupby('pattern', sort=False)
                  .agg(테스트_수=('ai_anomaly', 'size'), AI_이상_판정=('ai_anomaly', 'sum'))
                  .reindex([p for p, _, _ in PATTERNS]).reset_index())
    by_pattern['AI 이상 판정 비율'] = by_pattern['AI_이상_판정'] / by_pattern['테스트_수']
    by_pattern['정답'] = by_pattern['pattern'].map({p: '이상' if l else '정상' for p, _, l in PATTERNS})
    return AIBundle(model, data, X.loc[train_idx].median(), train_neg_sorted, metrics,
                    confusion_matrix(y_true, y_pred, labels=[0, 1]), by_pattern)


def _to_score(neg_dec: np.ndarray, train_neg_sorted: np.ndarray) -> np.ndarray:
    """AI 이상 점수 0~100: 학습 데이터 중 이 판매처보다 덜 이상한 곳의 비율(백분위)."""
    return np.round(np.searchsorted(train_neg_sorted, neg_dec, side='right') / len(train_neg_sorted) * 100, 1)


def assess(b: AIBundle, s: dict) -> dict:
    """판매처 한 곳을 학습된 모델로 추론하고, 이상 점수를 올린 변수를 찾습니다.

    주요 이상 변수: 변수 하나를 학습 데이터 중앙값으로 바꿔 다시 추론했을 때 decision_function이
    얼마나 정상 쪽으로 움직이는지 (값이 클수록 그 변수가 이상 판정에 크게 기여).
    """
    x = pd.DataFrame([features_of(s)], columns=FEATURES)
    dec = float(b.model.decision_function(x)[0])
    probe = pd.concat([x] * len(FEATURES), ignore_index=True)
    for i, f in enumerate(FEATURES):
        probe.loc[i, f] = b.medians[f]
    gain = b.model.decision_function(probe) - dec
    reasons = [dict(변수=FEATURE_KO[f], 값=fmt_feature(f, x.loc[0, f]), 보통=fmt_feature(f, b.medians[f]),
                    기여=round(float(g), 4))
               for f, g in sorted(zip(FEATURES, gain), key=lambda t: -t[1]) if g > 0.005]
    return dict(features=x.iloc[0].to_dict(), decision=dec,
                score=float(_to_score(np.array([-dec]), b.train_neg_sorted)[0]),
                anomaly=bool(b.model.predict(x)[0] == -1), reasons=reasons)


def priority_of(grade: str, ai_score: float) -> float:
    """점검 우선순위 점수 = 규칙 등급 점수 50% + AI 이상 점수 50%."""
    return round(0.5 * RULE_POINTS[grade] + 0.5 * ai_score, 1)


def seller_table(b: AIBundle, override: dict | None = None) -> pd.DataFrame:
    """대시보드용: 판매처마다 규칙 판정과 AI 판정을 나란히. override로 한 곳의 값을 바꿔 다시 계산."""
    rows = []
    for s in SELLERS:
        s = override if override and override['id'] == s['id'] else s
        a, grade = assess(b, s), grade_of(s)
        rule_flag = grade in ('우선 점검', '확인 요청')
        rows.append(dict(id=s['id'], 판매처=s['name'], 규칙등급=grade, 규칙불일치=f'{mismatches(s)} / 4',
                         AI점수=a['score'], AI판정='이상' if a['anomaly'] else '정상',
                         주요변수=', '.join(f"{r['변수']} {r['값']}" for r in a['reasons'][:2]) or '—',
                         비교=('둘 다 점검' if rule_flag and a['anomaly'] else '규칙만 점검' if rule_flag
                             else 'AI만 이상' if a['anomaly'] else '둘 다 정상'),
                         우선순위점수=priority_of(grade, a['score'])))
    df = pd.DataFrame(rows).sort_values('우선순위점수', ascending=False).reset_index(drop=True)
    df.insert(0, '우선순위', range(1, len(df) + 1))
    return df
