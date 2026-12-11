import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
from pathlib import Path
from matplotlib.colors import TwoSlopeNorm


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
RESULT_DIR = BASE_DIR / "results"

RESULT_DIR.mkdir(exist_ok=True)

data = pd.read_csv(DATA_DIR / "성북구_따릉이_최종분석통합데이터.csv")
correlation_df = pd.read_csv(RESULT_DIR / "correlation_all_distances.csv")
comparison_df = pd.read_csv(RESULT_DIR / "top_bottom_comparison.csv")

plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False


# 1. 거리별 상관관계 히트맵

fig, axes = plt.subplots(
    1, 2,
    figsize=(15, 9),
    sharey=True,
    gridspec_kw={"wspace": 0.08}
)

distance_list = [100, 300, 500]
targets = ["월평균 대여량", "거치대당 월평균 대여량"]

base = correlation_df[
    (correlation_df["거리"] == 300) &
    (correlation_df["이용량 지표"] == "월평균 대여량")
]

variable_order = base["변수"].tolist()

norm = TwoSlopeNorm(
    vmin=-0.5,
    vcenter=0,
    vmax=0.5
)

for ax, target in zip(axes, targets):

    plot_df = correlation_df[
        correlation_df["이용량 지표"] == target
    ]

    pivot_df = plot_df.pivot(
        index="변수",
        columns="거리",
        values="Spearman_rho"
    )

    pivot_df = pivot_df.reindex(
        index=variable_order,
        columns=distance_list
    )

    values = pivot_df.to_numpy()

    image = ax.imshow(
        values,
        cmap="RdBu_r",
        norm=norm,
        aspect="auto"
    )

    ax.set_title(target, fontsize=14, pad=12)
    ax.set_xticks(range(3))
    ax.set_xticklabels(["100m", "300m", "500m"], fontsize=11)
    ax.set_yticks(range(len(variable_order)))
    ax.set_yticklabels(variable_order, fontsize=10)
    ax.set_xlabel("분석 반경", fontsize=11)

    for i in range(values.shape[0]):
        for j in range(values.shape[1]):
            ax.text(
                j, i,
                f"{values[i, j]:.2f}",
                ha="center",
                va="center",
                fontsize=9,
                color="black"
            )

axes[0].set_ylabel("주변 시설 변수", fontsize=11)

fig.suptitle(
    "주변 시설과 따릉이 이용량의 거리별 상관관계",
    fontsize=16,
    y=0.97
)

# 컬러바를 그래프 바깥 오른쪽에 배치
colorbar_ax = fig.add_axes([0.92, 0.18, 0.018, 0.65])

fig.colorbar(
    image,
    cax=colorbar_ax,
    label="Spearman 상관계수"
)

fig.subplots_adjust(
    left=0.13,
    right=0.89,
    top=0.88,
    bottom=0.10
)

plt.savefig(
    RESULT_DIR / "distance_correlation_heatmap.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close()


# 2. 상위 / 하위 25% 박스플롯

rent_columns = [
    f"rent_2026{month:02d}"
    for month in range(1, 7)
]

valid_data = data.dropna(
    subset=rent_columns + ["rack_count"]
).copy()

valid_data = valid_data[
    valid_data["rack_count"] > 0
].copy()

valid_data["avg_monthly_rent"] = valid_data[rent_columns].mean(axis=1)

sorted_data = valid_data.sort_values("avg_monthly_rent")

group_size = int(len(sorted_data) * 0.25)

bottom = sorted_data.iloc[:group_size]
top = sorted_data.iloc[-group_size:]

selected_variables = [
    ("음식점", "food_count_300m", "시설 수"),
    ("교육시설", "education_count_300m", "시설 수"),
    ("의료시설", "medical_count_300m", "시설 수"),
    ("상업시설", "commercial_count_300m", "시설 수"),
    ("철도역", "rail_station_count_300m", "역 개수"),
    ("단독주택 면적", "single_family_area_300m", "면적(㎡)")
]

fig, axes = plt.subplots(
    2, 3,
    figsize=(15, 9)
)

axes = axes.flatten()

group_colors = ["#8DB7D8", "#E99A72"]
rng = np.random.default_rng(42)

for ax, (label, column, ylabel) in zip(
    axes, selected_variables
):

    bottom_values = bottom[column].dropna().to_numpy()
    top_values = top[column].dropna().to_numpy()

    box = ax.boxplot(
        [bottom_values, top_values],
        positions=[1, 2],
        widths=0.5,
        patch_artist=True,
        showfliers=(label != "철도역")
    )

    for patch, color in zip(box["boxes"], group_colors):
        patch.set_facecolor(color)
        patch.set_alpha(0.65)

    for median in box["medians"]:
        median.set_color("#333333")
        median.set_linewidth(1.8)

    # 철도역은 개별 관측값을 겹쳐 표시
    if label == "철도역":

        for position, values, color in [
            (1, bottom_values, group_colors[0]),
            (2, top_values, group_colors[1])
        ]:

            jitter = rng.uniform(
                -0.07,
                0.07,
                size=len(values)
            )

            ax.scatter(
                position + jitter,
                values,
                color=color,
                edgecolors="black",
                linewidths=0.5,
                alpha=0.8,
                s=35,
                zorder=3
            )

        ax.set_yticks(range(5))
        ax.set_ylim(-0.3, 4.3)

    p_value = comparison_df.loc[
        comparison_df["변수명"] == column,
        "adjusted_p_value"
    ].iloc[0]

    ax.set_title(
        f"{label}\n조정 p = {p_value:.4f}",
        fontsize=11,
        pad=8
    )

    ax.set_xticks([1, 2])
    ax.set_xticklabels(["하위 25%", "상위 25%"])
    ax.set_ylabel(ylabel)

    ax.grid(
        axis="y",
        alpha=0.25
    )

    ax.set_axisbelow(True)


fig.suptitle(
    "따릉이 이용량 상·하위 대여소의 주변 시설 비교 (300m)",
    fontsize=15,
    y=0.98
)

plt.tight_layout(rect=[0, 0, 1, 0.94])

plt.savefig(
    RESULT_DIR / "top_bottom_boxplots.png",
    dpi=300,
    bbox_inches="tight"
)

plt.close()

print("시각화 2개 생성 완료")
print("results/distance_correlation_heatmap.png")
print("results/top_bottom_boxplots.png")