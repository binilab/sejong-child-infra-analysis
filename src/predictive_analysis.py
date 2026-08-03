from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.linear_model import LinearRegression, LogisticRegression, RidgeCV
from sklearn.metrics import mean_absolute_error, r2_score, silhouette_score
from sklearn.model_selection import LeaveOneOut, cross_val_predict
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler


BASE_DIR = Path(__file__).resolve().parents[1]
OUTPUT_DIR = BASE_DIR / "data" / "processed"
VIZ_DIR = BASE_DIR / "assets" / "figures"
DATA_DIR = BASE_DIR / "data" / "raw"

GROUPED_PATH = OUTPUT_DIR / "05_grouped_myeon_analysis.csv"
CHANGE_PATH = DATA_DIR / "clean_population_change.csv"

FORECAST_PATH = OUTPUT_DIR / "07_child_population_forecast.csv"
RISK_PATH = OUTPUT_DIR / "07_infra_maintenance_risk.csv"
PRIORITY_PATH = OUTPUT_DIR / "07_predictive_priority.csv"
METRICS_PATH = OUTPUT_DIR / "07_ml_model_metrics.csv"
CLUSTER_PATH = OUTPUT_DIR / "07_ml_risk_clusters.csv"

YEARS = [2027, 2028, 2029]
MYEON_LIST = ["연기면", "연동면", "부강면", "금남면", "장군면", "연서면", "전의면", "전동면", "소정면"]

CHILD_MODEL_FEATURES = [
    "total_pop_2026",
    "household_2026",
    "family_household_ratio",
    "pop_growth_analysis",
    "household_growth_analysis",
    "education_score",
    "play_score",
    "childcare_access_score",
]

RISK_MODEL_FEATURES = [
    "pred_child_pop_0_12",
    "pred_child_growth_rate",
    "family_household_ratio",
    "future_education_facility_per_1000_child",
    "future_library_per_1000_child",
    "future_direct_play_per_1000_child",
    "future_park_play_per_1000_child",
    "future_childcare_facility_per_1000_infant",
    "pred_childcare_capacity_pressure",
    "education_score",
    "play_score",
    "childcare_access_score",
]


def setup_plot_style() -> None:
    sns.set_theme(style="whitegrid")
    plt.rcParams["font.family"] = "AppleGothic"
    plt.rcParams["axes.unicode_minus"] = False


def analysis_unit(dong: str) -> str:
    return "면지역" if dong in MYEON_LIST else dong


def safe_per_1000(count: pd.Series, population: pd.Series) -> pd.Series:
    return np.where(population > 0, count / population * 1000, 0)


def make_population_history() -> pd.DataFrame:
    change = pd.read_csv(CHANGE_PATH)
    change["analysis_unit"] = change["dong"].map(analysis_unit)
    sum_cols = [
        "pop_2023_03", "pop_2024_03", "pop_2025_03", "pop_2026_03",
        "household_2023_03", "household_2024_03", "household_2025_03", "household_2026_03",
    ]
    grouped = change.groupby("analysis_unit", as_index=False)[sum_cols].sum()
    grouped = grouped.rename(columns={
        "pop_2023_03": "total_pop_2023",
        "pop_2024_03": "total_pop_2024",
        "pop_2025_03": "total_pop_2025",
        "pop_2026_03": "total_pop_2026",
        "household_2023_03": "household_2023",
        "household_2024_03": "household_2024",
        "household_2025_03": "household_2025",
        "household_2026_03": "household_2026",
    })
    return grouped


def load_model_data() -> pd.DataFrame:
    base = pd.read_csv(GROUPED_PATH)
    history = make_population_history()
    df = base.merge(history, on="analysis_unit", how="left")
    df["total_pop_2026"] = df["total_pop_2026"].fillna(df["total_pop"])
    df["household_2026"] = df["household_2026"].fillna(df["household_total"])
    numeric_cols = df.columns.difference(["analysis_unit", "education_play_balance_type", "recommended_focus"])
    df[numeric_cols] = df[numeric_cols].apply(pd.to_numeric, errors="coerce").fillna(0)
    return df


def linear_forecast_by_unit(row: pd.Series, prefix: str, years: list[int]) -> dict[int, float]:
    train_years = np.array([2023, 2024, 2025, 2026]).reshape(-1, 1)
    values = np.array([row[f"{prefix}_{year}"] for year in [2023, 2024, 2025, 2026]], dtype=float)
    model = LinearRegression()
    model.fit(train_years, values)
    preds = model.predict(np.array(years).reshape(-1, 1))
    return {year: max(float(pred), 0.0) for year, pred in zip(years, preds)}


def train_child_population_model(df: pd.DataFrame):
    X = df[CHILD_MODEL_FEATURES]
    y = df["child_pop_0_12"]
    alphas = np.logspace(-2, 4, 30)
    model = make_pipeline(
        StandardScaler(),
        RidgeCV(alphas=alphas, cv=LeaveOneOut(), scoring="neg_mean_absolute_error"),
    )
    loo_pred = cross_val_predict(model, X, y, cv=LeaveOneOut())
    model.fit(X, y)
    metrics = {
        "model": "RidgeCV",
        "target": "child_pop_0_12",
        "mae": mean_absolute_error(y, loo_pred),
        "r2": r2_score(y, loo_pred),
        "note": "Leave-One-Out CV on grouped analysis units",
    }
    return model, metrics, loo_pred


def build_forecast(df: pd.DataFrame, child_model) -> pd.DataFrame:
    rows = []
    for _, row in df.iterrows():
        pop_future = linear_forecast_by_unit(row, "total_pop", YEARS)
        household_future = linear_forecast_by_unit(row, "household", YEARS)
        for year in YEARS:
            future = row.copy()
            future["total_pop_2026"] = pop_future[year]
            future["household_2026"] = household_future[year]
            future["pop_growth_analysis"] = (
                pop_future[year] / row["total_pop_2026"] - 1 if row["total_pop_2026"] > 0 else 0
            )
            future["household_growth_analysis"] = (
                household_future[year] / row["household_2026"] - 1 if row["household_2026"] > 0 else 0
            )
            X_future = pd.DataFrame([future[CHILD_MODEL_FEATURES]])
            pred_child = max(float(child_model.predict(X_future)[0]), 0.0)
            infant_share = row["infant_pop_0_5"] / row["child_pop_0_12"] if row["child_pop_0_12"] > 0 else 0
            pred_infant = pred_child * infant_share
            rows.append({
                "analysis_unit": row["analysis_unit"],
                "model": "RidgeCV",
                "year": year,
                "base_child_pop_0_12": row["child_pop_0_12"],
                "base_infant_pop_0_5": row["infant_pop_0_5"],
                "pred_total_pop": round(pop_future[year]),
                "pred_household": round(household_future[year]),
                "pred_child_pop_0_12": round(pred_child),
                "pred_infant_pop_0_5": round(pred_infant),
                "pred_child_growth_rate": pred_child / row["child_pop_0_12"] - 1 if row["child_pop_0_12"] > 0 else 0,
            })
    return pd.DataFrame(rows)


def add_future_infra_metrics(risk: pd.DataFrame) -> pd.DataFrame:
    pred_child = risk["pred_child_pop_0_12"].clip(lower=1)
    pred_infant = risk["pred_infant_pop_0_5"].clip(lower=1)
    risk["future_education_facility_per_1000_child"] = safe_per_1000(risk["education_facility_total"], pred_child)
    risk["future_private_education_per_1000_child"] = safe_per_1000(risk["private_education_facility_count"], pred_child)
    risk["future_academy_course_per_1000_child"] = safe_per_1000(risk["academy_course_count"], pred_child)
    risk["future_library_per_1000_child"] = safe_per_1000(risk["library_count"], pred_child)
    risk["future_direct_play_per_1000_child"] = safe_per_1000(risk["direct_play_facility_total"], pred_child)
    risk["future_park_play_per_1000_child"] = safe_per_1000(risk["integrated_total_count"], pred_child)
    risk["future_childcare_facility_per_1000_infant"] = safe_per_1000(risk["childcare_facility_total"], pred_infant)
    risk["pred_childcare_capacity_pressure"] = np.where(
        risk["childcare_capacity"] > 0,
        risk["pred_infant_pop_0_5"] / risk["childcare_capacity"] * 100,
        999.0,
    )
    return risk


def train_risk_model(df: pd.DataFrame):
    current = df.copy()
    current = current.rename(columns={
        "child_pop_0_12": "pred_child_pop_0_12",
        "infant_pop_0_5": "pred_infant_pop_0_5",
        "education_facility_per_1000_child": "future_education_facility_per_1000_child",
        "library_per_1000_child": "future_library_per_1000_child",
        "direct_play_per_1000_child": "future_direct_play_per_1000_child",
        "park_play_total_per_1000_child": "future_park_play_per_1000_child",
        "childcare_facility_per_1000_infant": "future_childcare_facility_per_1000_infant",
    })
    current["pred_child_growth_rate"] = current["pop_growth_analysis"]
    current["pred_childcare_capacity_pressure"] = np.where(
        current["childcare_capacity"] > 0,
        current["pred_infant_pop_0_5"] / current["childcare_capacity"] * 100,
        999.0,
    )
    threshold = current["demand_minus_infra"].quantile(0.67)
    y = (current["demand_minus_infra"] >= threshold).astype(int)
    X = current[RISK_MODEL_FEATURES]
    model = make_pipeline(
        StandardScaler(),
        LogisticRegression(class_weight="balanced", max_iter=2000, random_state=42),
    )
    loo_pred = cross_val_predict(model, X, y, cv=LeaveOneOut(), method="predict_proba")[:, 1]
    model.fit(X, y)
    pred_label = (loo_pred >= 0.5).astype(int)
    metrics = {
        "model": "LogisticRegression",
        "target": "current_high_shortage_top_33pct",
        "mae": mean_absolute_error(y, loo_pred),
        "r2": r2_score(y, loo_pred),
        "note": f"Label is demand_minus_infra >= {threshold:.4f}; Leave-One-Out predicted probability",
    }
    return model, metrics, threshold, current.assign(high_shortage_label=y, loo_high_risk_probability=loo_pred, loo_pred_label=pred_label)


def add_kmeans_clusters(risk_2029: pd.DataFrame):
    cluster_features = pd.DataFrame(
        {
            "child_demand": risk_2029["pred_child_pop_0_12"],
            "child_growth": risk_2029["pred_child_growth_rate"],
            "childcare_capacity_pressure": risk_2029["pred_childcare_capacity_pressure"],
            "education_shortage": -risk_2029["future_education_facility_per_1000_child"],
            "library_shortage": -risk_2029["future_library_per_1000_child"],
            "direct_play_shortage": -risk_2029["future_direct_play_per_1000_child"],
            "park_play_shortage": -risk_2029["future_park_play_per_1000_child"],
            "childcare_shortage": -risk_2029["future_childcare_facility_per_1000_infant"],
            "low_education_score": -risk_2029["education_score"],
            "low_play_score": -risk_2029["play_score"],
            "low_childcare_score": -risk_2029["childcare_access_score"],
        }
    )
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(cluster_features)
    candidates = []
    for k in range(2, min(6, len(risk_2029))):
        labels = KMeans(n_clusters=k, random_state=42, n_init=20).fit_predict(X_scaled)
        candidates.append((k, silhouette_score(X_scaled, labels)))
    best_k = max(candidates, key=lambda item: item[1])[0]
    kmeans = KMeans(n_clusters=best_k, random_state=42, n_init=20)
    labels = kmeans.fit_predict(X_scaled)
    clustered = risk_2029.copy()
    clustered["kmeans_cluster"] = labels
    clustered["kmeans_k"] = best_k
    clustered["kmeans_silhouette"] = dict(candidates)[best_k]

    pca = PCA(n_components=1, random_state=42)
    clustered["pca_risk_axis"] = pca.fit_transform(X_scaled)[:, 0]
    clustered["_cluster_risk_axis"] = X_scaled.mean(axis=1)
    cluster_order = (
        clustered.groupby("kmeans_cluster")["_cluster_risk_axis"]
        .mean()
        .sort_values(ascending=False)
        .index.tolist()
    )
    labels_map = {}
    names = (
        ["생활권 압박 군집", "상대 안정 군집"]
        if best_k == 2
        else ["고위험 군집", "중위험 군집", "저위험 군집", "관찰 군집", "기타 군집"]
    )
    for idx, cluster_id in enumerate(cluster_order):
        labels_map[cluster_id] = names[idx]
    clustered["risk_cluster_label"] = clustered["kmeans_cluster"].map(labels_map)
    clustered = clustered.drop(columns=["_cluster_risk_axis"])
    return clustered, pd.DataFrame(candidates, columns=["k", "silhouette"])


def build_risk_outputs(df: pd.DataFrame, forecast: pd.DataFrame, risk_model) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    base_cols = [
        "analysis_unit", "family_household_ratio", "education_facility_total",
        "private_education_facility_count", "academy_course_count", "library_count",
        "direct_play_facility_total", "integrated_total_count", "childcare_facility_total",
        "childcare_capacity", "education_score", "play_score", "childcare_access_score",
        "demand_minus_infra", "child_friendly_infra_score", "recommended_focus",
    ]
    risk = forecast.merge(df[base_cols], on="analysis_unit", how="left")
    risk = add_future_infra_metrics(risk)
    risk["logistic_high_risk_probability"] = risk_model.predict_proba(risk[RISK_MODEL_FEATURES])[:, 1]
    risk["logistic_high_risk_label"] = (risk["logistic_high_risk_probability"] >= 0.5).astype(int)

    risk_2029 = risk[risk["year"] == 2029].copy()
    clustered_2029, silhouette_df = add_kmeans_clusters(risk_2029)
    risk = risk.merge(
        clustered_2029[["analysis_unit", "kmeans_cluster", "kmeans_k", "kmeans_silhouette", "pca_risk_axis", "risk_cluster_label"]],
        on="analysis_unit", how="left",
    )
    priority = clustered_2029.sort_values(
        ["logistic_high_risk_probability", "pred_child_pop_0_12"], ascending=[False, False]
    ).copy()
    priority.insert(0, "future_priority_rank", range(1, len(priority) + 1))
    priority = priority[[
        "future_priority_rank", "analysis_unit", "pred_child_pop_0_12", "pred_infant_pop_0_5",
        "pred_child_growth_rate", "logistic_high_risk_probability", "logistic_high_risk_label",
        "risk_cluster_label", "kmeans_cluster", "kmeans_k", "kmeans_silhouette",
        "pred_childcare_capacity_pressure", "education_score", "play_score", "childcare_access_score",
        "recommended_focus",
    ]]
    return risk, priority, silhouette_df


def save_visualizations(forecast: pd.DataFrame, risk: pd.DataFrame, priority: pd.DataFrame) -> None:
    VIZ_DIR.mkdir(parents=True, exist_ok=True)
    focus_units = priority.head(6)["analysis_unit"].tolist()
    plot_forecast = forecast[forecast["analysis_unit"].isin(focus_units)]
    plt.figure(figsize=(10, 6))
    sns.lineplot(data=plot_forecast, x="year", y="pred_child_pop_0_12", hue="analysis_unit", marker="o")
    plt.title("RidgeCV 모델 기반 아동 인구 예측")
    plt.xlabel("연도")
    plt.ylabel("예측 아동 인구(0-12세)")
    plt.tight_layout()
    plt.savefig(VIZ_DIR / "08_child_population_forecast.png", dpi=200)
    plt.close()

    plt.figure(figsize=(10, 6))
    sns.barplot(data=priority.head(10), x="logistic_high_risk_probability", y="analysis_unit", hue="risk_cluster_label", dodge=False)
    plt.title("Logistic Regression 기반 2029년 고위험 확률")
    plt.xlabel("고위험 확률")
    plt.ylabel("지역")
    plt.legend(title="KMeans 군집", loc="lower right")
    plt.tight_layout()
    plt.savefig(VIZ_DIR / "09_future_risk_priority.png", dpi=200)
    plt.close()

    risk_2029 = risk[risk["year"] == 2029].copy()
    plt.figure(figsize=(8, 6))
    sns.scatterplot(
        data=risk_2029,
        x="demand_minus_infra",
        y="logistic_high_risk_probability",
        size="pred_child_pop_0_12",
        hue="risk_cluster_label",
        sizes=(40, 500),
        alpha=0.8,
    )
    for _, row in risk_2029.nlargest(6, "logistic_high_risk_probability").iterrows():
        plt.text(row["demand_minus_infra"], row["logistic_high_risk_probability"], row["analysis_unit"])
    plt.title("현재 부족도와 2029년 모델 기반 고위험 확률")
    plt.xlabel("현재 수요 대비 부족 점수")
    plt.ylabel("고위험 확률")
    plt.tight_layout()
    plt.savefig(VIZ_DIR / "10_current_vs_future_shortage.png", dpi=200)
    plt.close()

    heatmap_data = risk.pivot(index="analysis_unit", columns="year", values="logistic_high_risk_probability")
    heatmap_data = heatmap_data.loc[priority["analysis_unit"]]
    plt.figure(figsize=(8, 10))
    sns.heatmap(heatmap_data, annot=True, fmt=".2f", cmap="YlOrRd")
    plt.title("연도별 Logistic Regression 고위험 확률")
    plt.xlabel("연도")
    plt.ylabel("지역")
    plt.tight_layout()
    plt.savefig(VIZ_DIR / "11_future_risk_heatmap.png", dpi=200)
    plt.close()


def main() -> None:
    setup_plot_style()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    VIZ_DIR.mkdir(parents=True, exist_ok=True)

    df = load_model_data()
    child_model, child_metrics, child_loo_pred = train_child_population_model(df)
    df["ridge_loo_child_pred"] = child_loo_pred
    forecast = build_forecast(df, child_model)
    risk_model, risk_metrics, risk_threshold, current_risk_training = train_risk_model(df)
    risk, priority, silhouette_df = build_risk_outputs(df, forecast, risk_model)
    metrics = [child_metrics, risk_metrics]
    metrics_df = pd.DataFrame(metrics)
    clusters_df = priority[["analysis_unit", "risk_cluster_label", "kmeans_cluster", "kmeans_k", "kmeans_silhouette"]]

    forecast.to_csv(FORECAST_PATH, index=False, encoding="utf-8-sig")
    risk.to_csv(RISK_PATH, index=False, encoding="utf-8-sig")
    priority.to_csv(PRIORITY_PATH, index=False, encoding="utf-8-sig")
    metrics_df.to_csv(METRICS_PATH, index=False, encoding="utf-8-sig")
    clusters_df.to_csv(CLUSTER_PATH, index=False, encoding="utf-8-sig")
    save_visualizations(forecast, risk, priority)

    print("saved:", FORECAST_PATH)
    print("saved:", RISK_PATH)
    print("saved:", PRIORITY_PATH)
    print("saved:", METRICS_PATH)
    print("saved:", CLUSTER_PATH)
    print(metrics_df.to_string(index=False))
    print(priority.head(10).to_string(index=False))


if __name__ == "__main__":
    main()
