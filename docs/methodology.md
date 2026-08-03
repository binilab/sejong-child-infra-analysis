# 분석 방법론

이 문서는 세종시 아동·육아 인프라 접근성 분석에서 사용한 지표 정의, 점수 산식, 보정 방식을 정리한 것이다.

---

## 1. 분석 단위

| 구분 | 내용 |
|---|---|
| 공간 단위 | 세종특별자치시 행정동 24개 (조치원읍 + 9개 면 + 14개 동) |
| 인구 기준 | 2026년 3월 31일 주민등록 기준 |
| 아동 정의 | `child_pop_0_12` (0~12세) — 전체 육아 수요 기준 |
| 영유아 정의 | `infant_pop_0_5` (0~5세) — 보육 수요 기준 |
| 보정 단위 | 면 지역 9개를 `면지역` 1개로 통합한 16개 단위 (2차 분석) |

### 왜 면지역을 통합했는가

면 지역은 아동 인구와 시설 수가 모두 작아, **시설 1개 차이가 1,000명당 지표에서는 극단적인 차이로 계산**된다.

예를 들어 소정면은 0~12세 아동이 49명이므로 도서관 1개만 있어도 `도서관_아동1000명당 = 20.4`가 되어 세종시 평균(2.09)의 10배가 된다. 이런 소표본 왜곡이 순위를 지배하는 것을 막기 위해, 최종 정책 해석에서는 9개 면을 `면지역` 하나로 묶은 보정 분석 결과를 기준으로 삼았다.

> 세부 행정동 분석을 버린 것이 아니라, **두 기준을 함께 제시하고 정책 결론은 보정 기준으로 내린 것**이다. 두 기준의 상위 5개 지역은 순서만 다를 뿐 구성은 거의 같아 결론의 강건성을 확인할 수 있다.

---

## 2. 지표 설계

### 2.1 규모 보정 — 1,000명당 지표

시설의 절대 개수는 인구 규모에 비례하므로 그대로 비교할 수 없다. 모든 시설 지표를 수요 인구로 나누어 정규화했다.

```
아동 1,000명당 시설 수  = 시설 수 / child_pop_0_12  × 1,000
영유아 1,000명당 시설 수 = 시설 수 / infant_pop_0_5  × 1,000
```

| 지표 | 산식 | 분모 |
|---|---|---|
| `education_facility_per_1000_child` | 학교 + 도서관 + 학원·교습소 | 0~12세 |
| `private_education_per_1000_child` | 학원 + 교습소 시설 수 | 0~12세 |
| `academy_course_per_1000_child` | 학원·교습소 강좌 수 | 0~12세 |
| `library_per_1000_child` | 도서관 수 | 0~12세 |
| `direct_play_per_1000_child` | 어린이공원 + 놀이터 | 0~12세 |
| `park_play_total_per_1000_child` | 전체 공원 통합 수 | 0~12세 |
| `childcare_facility_per_1000_infant` | 어린이집 + 공동육아나눔터 | 0~5세 |

### 2.2 상대 점수화 — Min-Max 정규화

단위가 서로 다른 지표를 하나의 점수로 합치기 위해 0~100 범위로 변환했다.

```python
def minmax_score(series):
    min_value, max_value = series.min(), series.max()
    if pd.isna(min_value) or pd.isna(max_value) or min_value == max_value:
        return pd.Series(50, index=series.index)   # 전 지역이 동일하면 중립값
    return (series - min_value) / (max_value - min_value) * 100
```

**해석 시 주의**: Min-Max는 상대 점수다. `해밀동 교육 점수 4.34점`은 "교육 인프라가 4.34% 수준"이 아니라 **세종시 안에서 최하위권**이라는 뜻이다. 절대 충족도가 아닌 지역 간 상대 위치를 나타낸다.

---

## 3. 점수 체계

### 3.1 교육 인프라 점수

학교·도서관·사교육 접근성을 아동 1,000명당 기준으로 점수화한 뒤 평균.

```
education_score = mean(
    minmax(education_facility_per_1000_child),
    minmax(private_education_per_1000_child),
    minmax(academy_course_per_1000_child),
    minmax(library_per_1000_child),
)
```

### 3.2 놀이·여가 환경 점수

아동이 실제로 이용하는 직접 놀이시설과 공원형 여가 공간을 구분해서 반영.

```
play_score = mean(
    minmax(direct_play_per_1000_child),      # 어린이공원 + 놀이터
    minmax(park_play_total_per_1000_child),  # 전체 공원
)
```

### 3.3 보육 접근성 점수

```
childcare_access_score = minmax(childcare_facility_per_1000_infant)
```

> 이 점수는 종합 인프라 점수를 구성하기 위한 **간단한 접근성 지표**다. 보육·의료 취약도 상세 분석은 다른 팀원이 별도로 수행했으며 본 분석과 구분된다.

### 3.4 종합 육아친화 인프라 점수 (공급)

```
child_friendly_infra_score = mean(education_score, play_score, childcare_access_score)
```

### 3.5 육아 수요 점수 (수요)

아동 인구 규모, 가족 세대 비율, 인구 증가 흐름을 결합.

```
childcare_demand_score = mean(
    minmax(child_pop_0_12),           # 현재 아동 규모
    minmax(family_household_ratio),   # 3인 이상 세대 비율 → 가족 밀집도
    minmax(pop_growth_analysis),      # 보정 기준 시점 → 2026.03 인구 증가율 → 미래 압력
)
```

세 축은 각각 **현재 수요 · 가구 구조 · 증가 추세**를 나타낸다. 신도시인 세종시는 개발 시기에 따라 동별 성장 속도가 크게 다르므로, 현재 인구만 보면 "지금은 작지만 빠르게 커지는 동"(해밀동)을 놓치게 된다.

### 3.6 수요 대비 부족 점수 — 이 분석의 핵심 지표

```
demand_minus_infra = childcare_demand_score − child_friendly_infra_score
```

| 값 | 해석 |
|---|---|
| 큰 양수 | 아동·가족 수요에 비해 생활 인프라가 부족 → **보완 우선 후보** |
| 0 근처 | 수요와 공급이 균형 |
| 음수 | 수요에 비해 인프라가 상대적으로 여유 |

**왜 비율이 아니라 차이인가**: 두 점수 모두 이미 0~100 스케일로 정규화되어 있어 뺄셈으로 직접 비교가 가능하다. 비율(`demand / infra`)을 쓰면 인프라 점수가 0에 가까운 지역에서 값이 발산한다 — 실제로 해밀동의 보육 접근성 점수는 0.00이다.

---

## 4. 형평성 진단 — 지니계수

인프라 분포의 지역 간 불평등을 측정.

```python
def gini_coefficient(values):
    values = pd.Series(values).dropna().astype(float)
    values = values[values >= 0]
    if len(values) == 0:
        return np.nan
    if values.sum() == 0:
        return 0
    sorted_values = np.sort(values)
    n = len(sorted_values)
    index = np.arange(1, n + 1)
    return (2 * np.sum(index * sorted_values) / (n * np.sum(sorted_values))) - ((n + 1) / n)
```

| 지니계수 | 해석 |
|---|---|
| 0에 가까움 | 모든 행정동에 균등 분포 |
| 1에 가까움 | 특정 지역에 집중 |
| 0.6 이상 | 본 분석에서 "높은 불평등"으로 분류한 기준선 |

소득 분배 분석에서 쓰는 지표를 **시설 공급 분포**에 적용한 것으로, "총량은 충분한데 배분이 편중된 항목"을 찾아내는 데 사용했다.

---

## 5. 교육-놀이 균형도

교육 점수와 놀이 점수를 따로 계산한 뒤 차이로 유형을 분류했다.

```
education_play_gap = education_score − play_score
```

| 유형 | 조건 | 정책 함의 |
|---|---|---|
| 교육 우세·놀이 보완 필요 | gap ≥ +20 | 학교·학원은 있으나 놀이터·공원 부족 |
| 교육·놀이 비교적 균형 | −20 < gap < +20 | 두 영역이 비슷한 수준 |
| 놀이 우세·교육 보완 필요 | gap ≤ −20 | 여가 공간은 있으나 교육 접근성 부족 |

단일 종합 점수만 보면 "교육은 상위권인데 놀이가 최하위"인 지역이 평균에 묻힌다. 이 지역들은 **신규 시설 종류가 다르게 처방되어야** 하므로 분리해서 보았다.

### 5.1 보완 분야 자동 처방

우선순위 지역마다 "무엇을 지어야 하는가"를 구분하기 위해, 세부 점수가 30점 미만인 영역을 보완 대상으로 표시했다.

```python
def recommend_policy_focus(row):
    focus = []
    if row['education_score'] < 30:        focus.append('교육 인프라')
    if row['play_score'] < 30:             focus.append('놀이·여가 공간')
    if row['childcare_access_score'] < 30: focus.append('보육 인프라')
    return ', '.join(focus) if focus else '종합 인프라 균형'
```

결과는 `05_grouped_myeon_priority.csv`의 `recommended_focus` 컬럼에 담겨 있다. 예를 들어 고운동은 `교육 인프라, 놀이·여가 공간`으로 분류되어 보육은 제외되는데, 이는 보육 접근성 점수(31.8)만 기준선을 넘었기 때문이다.

---

## 6. 면지역 통합 보정의 계산 순서

통합 분석에서 **점수를 평균내지 않았다**는 점이 중요하다. 점수 평균은 이미 왜곡된 값을 다시 섞을 뿐이다.

```
1) 원자료 합산       9개 면의 시설 수·인구·세대 수를 먼저 더한다
2) 비율 재계산       family_household_ratio = 합산 3인이상세대 / 합산 전체세대
                     인구 증가율은 인구/세대 수 가중평균
3) 1,000명당 재계산   합산 시설 수 / 합산 아동 인구 × 1,000
4) 재정규화          16개 단위 안에서 Min-Max를 다시 수행
```

4번 때문에 같은 지역의 점수가 24개 기준과 16개 기준에서 다르게 나온다. 예: 해밀동 교육 점수는 24개 기준 8.27점, 16개 기준 4.34점이다. **점수의 절대값이 아니라 순위와 격차를 비교해야 한다.**

---

## 7. 미래 위험 예측 — 머신러닝

임의 가중치 시나리오가 아니라 `scikit-learn` 모델을 사용했다.

| # | 모델 | 목적 | 검증 |
|---|---|---|---|
| 1 | `LinearRegression` | 2023–2026 인구·세대 추세 → 2027–2029 설명변수 외삽 | 지역별 개별 적합 |
| 2 | `RidgeCV` | 인구·세대·인프라 점수 → 아동 인구 회귀 | Leave-One-Out CV |
| 3 | `LogisticRegression` | 현재 부족 상위 33% 학습 → 미래 고위험 확률 | Leave-One-Out CV |
| 4 | `KMeans` (+ PCA) | 미래 위험 특성이 유사한 지역 군집화 | Silhouette score |

### 왜 RidgeCV인가

분석 단위가 16개(면지역 통합 기준)뿐인데 설명변수는 8개다. 표본 대비 변수가 많고 인구·세대 수처럼 상관이 높은 변수가 섞여 있어 일반 최소제곱은 계수가 불안정해진다. L2 정규화로 계수 크기를 억제하고, 정규화 강도(alpha)는 교차검증으로 선택했다.

### 모델 성능과 한계 — 정직하게

| 모델 | 지표 | 값 |
|---|---|---|
| RidgeCV (아동 인구) | MAE | 1,227.05명 |
| RidgeCV (아동 인구) | R² | **−0.500** |
| LogisticRegression (고위험) | MAE | 0.2200 |
| LogisticRegression (고위험) | R² | 0.5630 |
| KMeans (k=2) | Silhouette | 0.3896 |

**RidgeCV의 R²가 음수라는 것은 이 모델이 단순 평균값 예측보다 못하다는 뜻이다.** 원인은 명확하다 — 행정동별 아동 인구의 과거 시계열이 없어 학습 표본이 16개뿐이고, Leave-One-Out 검증에서 해밀동 같은 극단값이 빠지면 나머지로 그 값을 복원할 수 없다.

따라서 **07번 예측 결과는 확정 예측이 아니라 "현재 위험 구조가 유지된다면 어느 지역이 계속 위험한가"를 탐색한 정책 우선순위 참고자료**로 해석해야 한다. 상대적으로 신뢰할 수 있는 것은 R² 0.56을 기록한 로지스틱 고위험 확률과, 실루엣 0.39로 약하게나마 분리된 군집 구조다.

이 한계는 보고서와 발표에서도 명시했다.

---

## 8. 분석 파이프라인

```
[DB: PostgreSQL + PostGIS]
        │  SELECT only (읽기 전용)
        ▼
00_db_table_column_check      테이블·컬럼 존재 확인, 행정동 24개 정합성 검증
        ▼
01_make_analysis_dataset      4개 테이블 병합 → 1,000명당 지표 생성
        ▼                     → 01_df_analysis_base.csv
02_education_play_balance     교육·놀이 점수화, 균형 유형 분류
        ▼                     → 02_education_play_balance.csv
03_equity_analysis            지니계수, 종합 점수, 수요 대비 부족 점수
        ▼                     → 03_inequality_gini.csv, 03_priority_area.csv
04_final_report_outputs       최종 분석표, 정책 후보 정리
        ▼                     → 04_final_admin_dong_analysis.csv, 04_policy_candidates.csv
05_grouped_myeon_analysis     면지역 통합 보정 (최종 해석 기준)
        ▼                     → 05_grouped_myeon_priority.csv
06_visualization_outputs      차트 6종 + PostGIS 경계 기반 Folium 지도
        ▼                     → assets/figures/, assets/maps/
07_predictive_analysis        ML 4종 → 2027–2029 위험 예측
                              → 07_*.csv, assets/figures/08–11
```

DB에는 `SELECT`만 실행했고 모든 산출물은 로컬에 저장했다.

---

## 9. 분석의 한계

- 점수는 **확보된 DB 테이블·컬럼 기준의 상대 점수**이며, 절대적 충족 수준이 아니다.
- 시설의 **실제 도보 접근 거리, 규모, 운영 품질, 이용 가능 시간**은 반영하지 못했다. 행정동 경계 기준 집계이므로 경계 바로 건너편 시설은 "없는 것"으로 계산된다.
- 아동 인구가 작은 지역은 1,000명당 지표가 크게 튄다 → 면지역 통합으로 부분 완화했으나 완전히 제거되지는 않는다.
- 예측 모델은 표본 수가 작아 확정 예측이 아니다 (§7 참고).
- 따라서 본 결과는 **우선순위 판단의 출발점**이며, 실제 정책 결정에는 현장 접근성 조사, 생활권 거리 측정, 시설 수용 규모 검토가 추가로 필요하다.
