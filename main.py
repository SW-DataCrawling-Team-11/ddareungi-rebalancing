"""따릉이 날씨 상관분석 실행 파일

1단계: 원본 CSV → 분석용 CSV 저장 (이미 저장된 파일이 있으면 재사용)
2단계: 저장된 분석용 CSV로 상관분석
"""
from src.preprocess import build_bike_hourly, build_weather_hourly, get_processed
from src.weather_corr import (
    merge_data, correlation_table, rain_test, temp_group_anova, save_plots,
)
from src.utils import ensure_dir

# 원본 파일을 새로 추가했을 때만 True로 바꾸고 한 번 실행한 뒤 다시 False로 두세요
REBUILD = False

BIKE_PROCESSED = "data/processed/bike_hourly.csv"
WEATHER_PROCESSED = "data/processed/weather_hourly.csv"
MERGED_PROCESSED = "data/processed/merged_hourly.csv"

ensure_dir("data/processed")
ensure_dir("results")

# ── 1단계: 원본 → 분석용 CSV ──────────────────────────
bike = get_processed(BIKE_PROCESSED, build_bike_hourly, REBUILD)
weather = get_processed(WEATHER_PROCESSED, build_weather_hourly, REBUILD)

# ── 2단계: 분석 ──────────────────────────────────────
df = merge_data(bike, weather)

if df.empty:
    print("\n오류: 따릉이 데이터와 기상 데이터의 기간이 겹치지 않습니다.")
    print(f"따릉이 기간: {bike['datetime'].min()} ~ {bike['datetime'].max()}")
    print(f"기상 기간:   {weather['datetime'].min()} ~ {weather['datetime'].max()}")
    print("data/raw/에 겹치는 기간의 기상 CSV를 추가한 뒤 REBUILD = True로 한 번 실행하세요.")
    raise SystemExit(1)

df.to_csv(MERGED_PROCESSED, index=False)
print(f"\n분석 데이터: {len(df)}시간 ({df['datetime'].min()} ~ {df['datetime'].max()})")

print("\n[상관분석]")
corr = correlation_table(df)
corr.to_csv("results/correlation.csv", index=False)
print(corr)

print("\n[강수 유무 t검정]")
print(rain_test(df))

print("\n[기온 구간별 평균 대여량]")
means, f, p = temp_group_anova(df)
print(means)
print(f"ANOVA F = {f:.3f}, p = {p:.4f}")

save_plots(df)
print("\n결과가 results 폴더에 저장되었습니다.")