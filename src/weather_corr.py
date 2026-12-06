"""날씨 상관분석 (저장된 분석용 CSV를 사용)"""
import pandas as pd
import matplotlib.pyplot as plt
from scipy import stats

# 맥에서 한글이 깨지지 않도록 설정 (윈도우는 "Malgun Gothic")
plt.rcParams["font.family"] = "AppleGothic"
plt.rcParams["axes.unicode_minus"] = False


def merge_data(bike, weather, start="2026-11-13"):
    """따릉이와 기상 데이터를 시간 기준으로 합치고 분석 기간만 남김"""
    df = pd.merge(bike, weather, on="datetime", how="inner")
    df = df[df["datetime"] >= start]
    df = df.dropna(subset=["temp", "humidity"]).copy()

    df["net_flow"] = df["return"] - df["rent"]      # 순유입 (반납 - 대여)
    df["rain"] = (df["precip"] > 0).astype(int)     # 비 온 시간 = 1
    return df.reset_index(drop=True)


def correlation_table(df):
    """기상 변수와 대여/반납/순유입 사이의 스피어만 상관계수"""
    rows = []
    for target in ["rent", "return", "net_flow"]:
        for var in ["temp", "humidity", "precip"]:
            r, p = stats.spearmanr(df[var], df[target])
            rows.append({
                "기상변수": var,
                "종속변수": target,
                "상관계수(r)": round(r, 3),
                "p-value": round(p, 4),
            })
    return pd.DataFrame(rows)


def rain_test(df, target="rent"):
    """비 온 시간과 안 온 시간의 평균 차이 (Welch t검정)"""
    dry = df.loc[df["rain"] == 0, target]
    wet = df.loc[df["rain"] == 1, target]

    if len(dry) < 2 or len(wet) < 2:
        return {
            "메시지": "비 온 시간 또는 안 온 시간이 적어 검정할 수 없습니다",
            "비 안 온 시간 수": len(dry),
            "비 온 시간 수": len(wet),
        }

    t, p = stats.ttest_ind(wet, dry, equal_var=False)
    return {
        "비 안 온 평균": round(dry.mean(), 2),
        "비 온 평균": round(wet.mean(), 2),
        "비 안 온 시간 수": len(dry),
        "비 온 시간 수": len(wet),
        "t": round(t, 3),
        "p-value": round(p, 4),
    }


def temp_group_anova(df, target="rent"):
    """기온 구간별 평균 차이 (일원분산분석 ANOVA)"""
    df = df.copy()
    df["temp_group"] = pd.cut(
        df["temp"],
        bins=[-30, 0, 10, 20, 50],
        labels=["0도 미만", "0~10도", "10~20도", "20도 이상"],
        right=False,
    )
    means = df.groupby("temp_group", observed=True)[target].agg(["mean", "count"])

    groups = [g[target].values for _, g in df.groupby("temp_group", observed=True) if len(g) > 0]
    if len(groups) < 2:
        return means, float("nan"), float("nan")

    f, p = stats.f_oneway(*groups)
    return means, f, p


def save_plots(df, out_path="results/weather_plots.png"):
    """기온과 대여량, 강수 유무별 평균 대여량 그래프 저장"""
    fig, ax = plt.subplots(1, 2, figsize=(12, 5))

    ax[0].scatter(df["temp"], df["rent"], alpha=0.4)
    ax[0].set_xlabel("기온 (°C)")
    ax[0].set_ylabel("시간당 대여 건수")
    ax[0].set_title("기온과 대여량")

    means = df.groupby("rain")["rent"].mean()
    ax[1].bar(["비 안 옴", "비 옴"], [means.get(0, 0), means.get(1, 0)])
    ax[1].set_ylabel("평균 대여 건수")
    ax[1].set_title("강수 유무별 평균 대여량")

    plt.tight_layout()
    plt.savefig(out_path, dpi=150)
    plt.close()