# 데이터 사전

## 데이터 출처

원본 데이터는 PostgreSQL + PostGIS 서버에 적재된 세종특별자치시 공공데이터다. 모두 **행정동 단위로 집계된 통계값**이며 개인 식별 정보는 포함되어 있지 않다.

| 원본 테이블 (DB) | 저장소 파일 | 설명 |
|---|---|---|
| `master_infra_stats` | `data/raw/sejong_integrated_master_data.csv` * | 행정동별 인프라 원천 집계 (안전·보육·교육) |
| `clean_population` | `data/raw/clean_population.csv` | 행정동별 인구 및 연령대별 통계 |
| `clean_household` | `data/raw/clean_household.csv` | 행정동별 세대 구성 |
| `clean_population_change` | `data/raw/clean_population_change.csv` | 2023–2026 인구·세대 변화 |
| `clean_migration` | `data/raw/clean_migration.csv` | 세종시 전입·전출 (월별) |
| `clean_bus_route_stop` | `data/raw/clean_bus_route_stop.csv` | 버스 노선·정류장 좌표 |
| `sejong_boundary` | (미포함 — DB 전용) | 행정구역 경계 geometry |
| `mapping_admin_dong` | (미포함 — DB 전용) | 법정동 → 행정동 매핑 |
| `v_project_master`, `v_admin_infra_stats` | (미포함 — DB 뷰) | 요약 뷰 |

> \* `sejong_integrated_master_data.csv`는 `master_infra_stats`의 **부분 스냅샷**이며 DB 테이블과 완전히 같지 않다.
>
> - DB에 있던 공원 관련 컬럼(`childrenpark_count`, `playground_count`, `integrated_total_count` 등)이 이 CSV에는 없다.
> - 행이 26개다. 24개 행정동 외에 `나성동(학교데이터 새롬동에 포함)`, `어진동(학교데이터 도담동에 포함)` 두 개의 **주석성 행**이 남아 있다. 세종시 신도심은 학교 데이터가 인접 동으로 귀속되는 경우가 있어 전처리 단계에서 표시해 둔 것으로, 실제 분석은 24개 행정동 기준으로 수행했다.
>
> 따라서 이 저장소의 원자료만으로는 파이프라인 1단계를 그대로 재현할 수 없다 → [재현성 안내](#재현성) 참고.

---

## 1. `clean_population.csv` — 인구 (24행)

| 컬럼 | 의미 |
|---|---|
| `admin_code` | 행정구역 코드 |
| `base_date` | 기준일자 (2026-03-31) |
| `dong` | 행정동명 |
| `total_pop` | 전체 인구 |
| `male_pop` / `female_pop` | 남성 / 여성 인구 |
| `age0_pop` | 0세 인구 |
| `infant_pop_0_5` | 0~5세 인구 — **보육 수요 기준** |
| `child_pop_0_12` | 0~12세 인구 — **전체 육아 수요 기준** |
| `elementary_pop_7_12` | 7~12세 인구 (초등 연령) |
| `child_pop_0_17` | 0~17세 인구 (아동·청소년 전체) |
| `infant_ratio_0_5` | 전체 인구 중 0~5세 비율 |
| `child_ratio_0_12` | 전체 인구 중 0~12세 비율 |

## 2. `clean_household.csv` — 세대 (24행)

| 컬럼 | 의미 |
|---|---|
| `dong` / `base_date` | 행정동명 / 기준일자 |
| `household_total` | 전체 세대 수 |
| `household_1p` ~ `household_10p_plus` | 세대원 수별 세대 수 |
| `household_3p_plus` | 3인 이상 세대 수 합계 |
| `family_household_ratio` | **3인 이상 세대 비율** — 육아 수요 점수 구성 요소 |

## 3. `clean_population_change.csv` — 인구 변화 (24행)

| 컬럼 그룹 | 컬럼 | 의미 |
|---|---|---|
| 원자료 | `pop_2023_03` ~ `pop_2026_03` | 연도별 3월 인구 |
| 원자료 | `household_2023_03` ~ `household_2026_03` | 연도별 3월 세대 수 |
| 변화량 | `pop_change_23_24` … `pop_change_3yr` | 구간별 인구 증감 |
| 증가율 | `pop_growth_23_24` … `pop_growth_3yr` | 구간별 인구 증가율 |
| 변화량 | `household_change_*` | 구간별 세대 수 증감 |
| 증가율 | `household_growth_*` | 구간별 세대 수 증가율 |
| **보정** | `pop_growth_start_period` | 분석용 증가율 계산 시작 시점 |
| **보정** | `pop_change_analysis` | 보정 시작 시점 → 2026.03 인구 증감 |
| **보정** | `pop_growth_analysis` | 보정 시작 시점 → 2026.03 인구 증가율 — **분석에 사용** |
| **보정** | `household_growth_analysis` | 보정 시작 시점 → 2026.03 세대 증가율 |
| 플래그 | `is_adjusted_growth` | 기준연도 값이 0이라 시작 시점을 보정했는지 |
| 플래그 | `is_eojin_adjusted` | 어진동 보정 여부 |

> **보정 컬럼을 쓰는 이유**: 해밀동·어진동처럼 2023년에 아직 입주가 시작되지 않아 인구가 0에 가까운 신규 동은 단순 증가율이 무한대에 가깝게 계산된다. 실제 입주 시작 시점을 기준으로 다시 계산한 `*_analysis` 컬럼을 사용했다.

## 4. `sejong_integrated_master_data.csv` — 인프라 집계 (26행)

### 안전

| 컬럼 | 의미 |
|---|---|
| `cctv_location_count` / `cctv_camera_count` | CCTV 설치 지점 수 / 카메라 총 대수 |
| `streetlight_count` | 가로등 수 |
| `schoolzone_count` | 어린이보호구역 수 |
| `schoolzone_with_cctv_count` / `schoolzone_cctv_count` | CCTV 설치 보호구역 수 / 보호구역 내 CCTV 대수 |
| `kindergarten_schoolzone_count` / `elementary_schoolzone_count` / `childcare_schoolzone_count` | 유치원·초등학교·어린이집 관련 보호구역 수 |
| `crosswalk_count` / `signal_crosswalk_count` / `traffic_island_count` | 횡단보도 수 / 보행 신호등 있는 수 / 교통섬 있는 수 |
| `avg_road_lane_count` | 횡단보도 위치 도로의 평균 차로 수 |
| `signal_crosswalk_ratio` | 신호등 있는 횡단보도 비율 |
| `safety_facility_total` | 안전시설 단순 합계 |

### 보육

| 컬럼 | 의미 |
|---|---|
| `childcare_count` | 운영 중인 어린이집 수 |
| `childcare_capacity` / `childcare_current_children` | 정원 합계 / 현원 합계 |
| `childcare_staff_count` | 보육교직원 수 |
| `childcare_room_count` / `childcare_room_area` | 보육실 수 / 면적 |
| `childcare_cctv_count` / `childcare_playground_count` | 내부 CCTV 수 / 내 놀이터 수 |
| `childcare_type_*_count` | 유형별 어린이집 수 (법인·가정·민간·국공립·사회복지법인·직장) |
| `childcare_support_count` | 공동육아나눔터 수 |
| `childcare_facility_total` | **보육시설 총합** = `childcare_count` + `childcare_support_count` |

### 교육

| 컬럼 | 의미 |
|---|---|
| `school_count` / `class_count` / `student_count` | 학교 수 / 학급 수 / 학생 수 |
| `kindergarten_count` / `elementary_count` / `middle_count` / `high_count` / `special_school_count` | 학교급별 수 |
| `library_count` / `library_seat_count` / `library_book_count` | 도서관 수 / 열람좌석 / 장서 수 |
| `private_education_facility_count` | 학원 + 교습소 전체 시설 수 |
| `academy_count` / `lesson_place_count` | 학원 수 / 교습소 수 |
| `academy_course_count` / `academy_capacity_sum` / `teacher_count_sum` | 강좌 수 / 정원 합계 / 강사 수 |
| `avg_tuition_fee` / `avg_total_fee` | 평균 교습비 / 평균 총교습비 |
| `education_facility_total` | **교육시설 총합** = `school_count` + `library_count` + `private_education_facility_count` |

### 놀이·여가 (DB 전용 — CSV 미포함)

`childrenpark_count`(어린이공원), `culturalpark_count`, `historicalpark_count`, `neighborhoodpark_count`, `playground_count`(놀이터), `smallpark_count`, `themepark_count`, `watersidepark_count`, `integrated_total_count`(공원 통합 합계)

## 5. `clean_migration.csv` — 인구 이동 (51행, 월별)

| 컬럼 | 의미 |
|---|---|
| `region` / `month` | 지역명 (세종특별자치시) / 기준 월 |
| `inter_sido_in` / `inter_sido_out` | 시도 간 전입 / 전출 |
| `net_migration` | 순이동 (전입 − 전출) |
| `total_in` / `total_out` | 총 전입 / 총 전출 |
| `within_sgg_move` | 시군구 내 이동 |
| `within_sido_sgg_in` / `within_sido_sgg_out` | 같은 시도 내 다른 시군구 전입 / 전출 |
| `net_migration_check` / `net_migration_diff` | 검산값 / 원본과의 차이 |

## 6. `clean_bus_route_stop.csv` — 버스 정류장 (4,220행)

| 컬럼 | 의미 |
|---|---|
| `route_stop_key` | 노선-정류장 고유키 |
| `route_name` / `route_no` | 노선명 / 노선 번호 |
| `route_stop_id` / `stop_id` / `stop_name` | 노선별 정류장 ID / 정류장 ID / 정류장명 |
| `stop_order` | 해당 노선에서의 정류장 순서 |
| `lat` / `lon` | 위도 / 경도 |

---

## 산출 데이터 (`data/processed/`)

| 파일 | 행 | 내용 |
|---|---:|---|
| `02_education_play_balance.csv` | 24 | 행정동별 교육·놀이 점수와 균형 유형 |
| `03_inequality_gini.csv` | 8 | 지표별 지니계수 |
| `03_priority_area.csv` | 24 | 24개 동 기준 수요 대비 부족 순위 |
| `04_final_admin_dong_analysis.csv` | 24 | 최종 행정동별 분석표 (반올림) |
| `04_policy_candidates.csv` | 10 | 정책 제안 후보 지역 + 보완 분야 |
| `05_grouped_myeon_priority.csv` | 16 | **면지역 통합 기준 최종 우선순위** |
| `07_child_population_forecast.csv` | 48 | 2027–2029 아동 인구 예측 (16단위 × 3년) |
| `07_infra_maintenance_risk.csv` | 48 | 미래 인프라 위험 전체 지표 |
| `07_predictive_priority.csv` | 16 | 미래 위험 우선순위 |
| `07_ml_model_metrics.csv` | 2 | 모델 성능 (MAE, R²) |
| `07_ml_risk_clusters.csv` | 16 | KMeans 군집 결과 |
| `08_infra_location_candidates.csv` | 15 | 해밀동·고운동 주변 인프라 후보 좌표 |

### 주요 파생 컬럼

| 컬럼 | 정의 |
|---|---|
| `analysis_unit` | 분석 단위. 면 지역 9개는 `면지역`으로 통합 |
| `education_score` | 교육 인프라 상대 점수 (0~100) |
| `play_score` | 놀이·여가 환경 상대 점수 (0~100) |
| `childcare_access_score` | 보육 접근성 상대 점수 (0~100) |
| `child_friendly_infra_score` | 위 3개의 평균 = **종합 인프라 점수 (공급)** |
| `childcare_demand_score` | 아동 인구·가족 세대 비율·인구 증가율의 평균 = **육아 수요 점수** |
| `demand_minus_infra` | 수요 − 공급 = **수요 대비 부족 점수** (핵심 지표) |
| `education_play_gap` | `education_score` − `play_score` |
| `education_play_balance_type` | 균형 유형 3분류 |
| `recommended_focus` | 세부 점수 30점 미만 영역 = 보완 필요 분야 |
| `logistic_high_risk_probability` | 로지스틱 회귀 기반 미래 고위험 확률 (0~1) |
| `risk_cluster_label` | KMeans 군집 라벨 |
| `pred_childcare_capacity_pressure` | 예측 영유아 인구 대비 보육 정원 압력 |

산식은 [`methodology.md`](methodology.md) 참고.

---

## 재현성

| 노트북 | DB 필요 | 이 저장소만으로 실행 |
|---|:---:|:---:|
| `00_db_table_column_check` | ✅ | ❌ |
| `01_make_analysis_dataset` | ✅ | ❌ |
| `02` ~ `05` | ❌ | ⚠️ 01의 출력 필요 |
| `06_visualization_outputs` | ✅ (PostGIS 경계) | ❌ |
| `07_predictive_analysis` | ❌ | ⚠️ 05의 출력 필요 |

**분석에 사용한 원본 DB 서버는 현재 접근 권한이 없어 재연결할 수 없다.** 또한 위에서 설명했듯 `sejong_integrated_master_data.csv`에는 공원 관련 컬럼이 빠져 있어, 로컬 CSV만으로 `01`을 대체 실행하는 것도 불가능하다.

대신 파이프라인의 **모든 최종 산출물**을 `data/processed/`에, **모든 시각화**를 `assets/figures/`·`assets/maps/`에 커밋해 두었다. 결과 확인과 코드 리뷰는 DB 없이 가능하다.
