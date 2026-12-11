import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from pathlib import Path
from scipy.stats import spearmanr, mannwhitneyu
from statsmodels.stats.multitest import multipletests


# ==========================================
# 1. 경로 및 데이터 불러오기
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_PATH = BASE_DIR / "data" / "성북구_따릉이_최종분석통합데이터.csv"
RESULT_DIR = BASE_DIR / "results"

RESULT_DIR.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(DATA_PATH)

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

print("전체 대여소:", len(df))


# ==========================================
# 2. 이용량 변수 생성
# ==========================================

months = [
    "202601", "202602", "202603",
    "202604", "202605", "202606"
]

rent_cols = [f"rent_{m}" for m in months]

# 6개월 대여량과 거치대 수가 모두 있는 대여소만 사용
data = df.dropna(
    subset=rent_cols + ["rack_count"]
).copy()

data = data[data["rack_count"] > 0].copy()

# 6개월 월평균 대여량
data["avg_monthly_rent"] = data[rent_cols].mean(axis=1)

# 거치대당 월평균 대여량
data["avg_monthly_rent_per_rack"] = (
    data["avg_monthly_rent"] / data["rack_count"]
)

print("상관분석 대상 대여소:", len(data))


# ==========================================
# 3. 분석 변수 설정
# ==========================================

facility_names = {
    "rail_station": "철도역",
    "bus_stop": "버스정류장",
    "education": "교육시설",
    "food": "음식점",
    "commercial": "상업시설",
    "park": "공원",
    "sports_pitch": "체육시설",
    "medical": "의료시설",
    "culture_public": "문화·공공시설",
    "office": "업무시설",
    "university": "대학교"
}

housing_names = {
    "single_family_count": "단독주택 동수",
    "single_family_area": "단독주택 면적",
    "multi_family_count": "공동주택 동수",
    "multi_family_area": "공동주택 면적"
}

distance_list = [100, 300, 500]

variable_names = {}

# 일반 시설 및 주거환경 변수
for distance in distance_list:

    for key, name in facility_names.items():

        col = f"{key}_count_{distance}m"
        variable_names[col] = name

    for key, name in housing_names.items():

        col = f"{key}_{distance}m"
        variable_names[col] = name


# ==========================================
# 4. 대학교·업무시설 0/1 변환
# ==========================================

for distance in distance_list:

    for key in ["university", "office"]:

        col = f"{key}_count_{distance}m"

        # 시설 존재 여부: 있음 1 / 없음 0
        exists_col = f"{key}_exists_{distance}m"

        data[exists_col] = (
            data[col] > 0
        ).astype(int)

        variable_names[exists_col] = facility_names[key]

        # 기존 시설 개수 변수 제거
        variable_names.pop(col, None)


# ==========================================
# 5. Spearman 상관분석 함수
# ==========================================

targets = {
    "avg_monthly_rent": "월평균 대여량",
    "avg_monthly_rent_per_rack": "거치대당 월평균 대여량"
}


def run_spearman(data, columns, target, distance):

    results = []

    for col in columns:

        rho, p_value = spearmanr(
            data[col],
            data[target]
        )

        results.append({
            "거리": distance,
            "이용량 지표": targets[target],
            "변수": variable_names[col],
            "변수명": col,
            "Spearman_rho": rho,
            "p_value": p_value
        })

    result_df = pd.DataFrame(results)

    # FDR 다중검정 보정
    valid = result_df["p_value"].notna()

    result_df["adjusted_p_value"] = np.nan

    if valid.any():

        result_df.loc[valid, "adjusted_p_value"] = (
            multipletests(
                result_df.loc[valid, "p_value"],
                method="fdr_bh"
            )[1]
        )

    return result_df


# ==========================================
# 6. 2번 분석
# 300m 주변환경과 이용량 상관분석
# ==========================================

print("\n========== 2번: 300m 상관분석 ==========")

correlation_results = []

columns_300 = [
    col for col in variable_names
    if col.endswith("_300m")
]

for target in targets:

    result = run_spearman(
        data,
        columns_300,
        target,
        300
    )

    correlation_results.append(result)

    print(f"\n[{targets[target]}]")

    print(
        result.sort_values(
            "Spearman_rho",
            key=lambda x: x.abs(),
            ascending=False
        )[
            [
                "변수",
                "Spearman_rho",
                "p_value",
                "adjusted_p_value"
            ]
        ].round(4).to_string(index=False)
    )


# ==========================================
# 7. 3번 분석
# 이용량 상위 25%와 하위 25% 비교
# ==========================================

print("\n========== 3번: 상위·하위 25% 비교 ==========")

sorted_data = data.sort_values(
    "avg_monthly_rent"
).copy()

group_size = int(len(sorted_data) * 0.25)

bottom_group = sorted_data.iloc[:group_size].copy()
top_group = sorted_data.iloc[-group_size:].copy()

print("하위 그룹:", len(bottom_group))
print("상위 그룹:", len(top_group))

group_results = []

for col in columns_300:

    bottom_values = bottom_group[col]
    top_values = top_group[col]

    statistic, p_value = mannwhitneyu(
        bottom_values,
        top_values,
        alternative="two-sided"
    )

    group_results.append({

        "변수": variable_names[col],
        "변수명": col,

        "하위25% 중앙값": bottom_values.median(),
        "상위25% 중앙값": top_values.median(),

        "하위25% 평균": bottom_values.mean(),
        "상위25% 평균": top_values.mean(),

        "Mann_Whitney_U": statistic,
        "p_value": p_value
    })


group_result = pd.DataFrame(group_results)

valid = group_result["p_value"].notna()

group_result["adjusted_p_value"] = np.nan

if valid.any():

    group_result.loc[valid, "adjusted_p_value"] = (
        multipletests(
            group_result.loc[valid, "p_value"],
            method="fdr_bh"
        )[1]
    )

group_result = group_result.sort_values(
    "adjusted_p_value"
)

print("\n[상위·하위 그룹 비교 결과]")

print(
    group_result[
        [
            "변수",
            "하위25% 중앙값",
            "상위25% 중앙값",
            "p_value",
            "adjusted_p_value"
        ]
    ].round(4).to_string(index=False)
)


# ==========================================
# 8. 4번 분석
# 거리별 상관관계 비교
# ==========================================

print("\n========== 4번: 거리별 상관분석 ==========")

for distance in distance_list:

    columns = [
        col for col in variable_names
        if col.endswith(f"_{distance}m")
    ]

    for target in targets:

        result = run_spearman(
            data,
            columns,
            target,
            distance
        )

        correlation_results.append(result)


# 거리별 결과 통합
correlation_df = pd.concat(
    correlation_results,
    ignore_index=True
)

# 300m 결과 중복 제거
correlation_df = correlation_df.drop_duplicates(
    subset=["거리", "이용량 지표", "변수명"]
)


# ==========================================
# 9. 결과 CSV 저장
# ==========================================

correlation_df.to_csv(
    RESULT_DIR / "correlation_all_distances.csv",
    index=False,
    encoding="utf-8-sig"
)

group_result.to_csv(
    RESULT_DIR / "top_bottom_comparison.csv",
    index=False,
    encoding="utf-8-sig"
)


# ==========================================
# 10. 300m 상관분석 시각화
# ==========================================

fig, axes = plt.subplots(
    1, 2,
    figsize=(16, 8)
)

# 왼쪽 그래프의 변수 순서를 기준으로 설정
base = correlation_df[
    (correlation_df["거리"] == 300) &
    (correlation_df["이용량 지표"] == targets["avg_monthly_rent"])
]

order = (
    base.sort_values("Spearman_rho")["변수"].tolist()
)

for ax, target in zip(axes, targets):

    plot_df = correlation_df[
        (correlation_df["거리"] == 300) &
        (correlation_df["이용량 지표"] == targets[target])
    ].copy()

    # 두 그래프의 변수 순서 통일
    plot_df = (
        plot_df.set_index("변수")
        .loc[order]
        .reset_index()
    )

    ax.barh(
        plot_df["변수"],
        plot_df["Spearman_rho"]
    )

    ax.axvline(
        0,
        color="black",
        linewidth=1
    )

    ax.set_xlim(-1, 1)
    ax.set_xlabel("Spearman 상관계수")
    ax.set_title(targets[target])
    ax.grid(axis="x", alpha=0.3)

fig.suptitle(
    "300m 주변환경과 따릉이 이용량의 상관관계"
)

plt.tight_layout()

plt.savefig(
    RESULT_DIR / "correlation_300m.png",
    dpi=200,
    bbox_inches="tight"
)

plt.show()
plt.close()


# ==========================================
# 11. 분석 완료
# ==========================================

print("\n========== 전체 분석 완료 ==========")

print("분석 대상:", len(data), "개")
print("상위 그룹:", len(top_group), "개")
print("하위 그룹:", len(bottom_group), "개")

print("\n생성 파일:")
print("- correlation_all_distances.csv")
print("- top_bottom_comparison.csv")
print("- correlation_300m.png")
