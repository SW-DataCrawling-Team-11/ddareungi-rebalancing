"""원본 CSV → 분석용 시간별 CSV 만들기"""
import os

import pandas as pd

from src.load import read_raw_folder


def find_col(df, keyword):
    """컬럼 이름에 키워드가 들어간 컬럼 찾기 (예: '기온' → '기온(°C)')"""
    matches = [c for c in df.columns if keyword in c]
    if not matches:
        raise KeyError(f"'{keyword}'가 들어간 컬럼이 없습니다. 현재 컬럼: {list(df.columns)}")
    return matches[0]


def build_weather_hourly(pattern="data/raw/OBS_ASOS*.csv"):
    """기상청 ASOS 시간자료 → datetime, temp, precip, humidity"""
    raw = read_raw_folder(pattern)

    weather = pd.DataFrame({
        "datetime": pd.to_datetime(raw[find_col(raw, "일시")]),
        "temp": pd.to_numeric(raw[find_col(raw, "기온")], errors="coerce"),
        "precip": pd.to_numeric(raw[find_col(raw, "강수량")], errors="coerce"),
        "humidity": pd.to_numeric(raw[find_col(raw, "습도")], errors="coerce"),
    })

    # 강수량 빈칸은 비가 오지 않은 것으로 보고 0으로 채움
    weather["precip"] = weather["precip"].fillna(0)

    weather = weather.drop_duplicates("datetime").sort_values("datetime")
    return weather.reset_index(drop=True)


def build_bike_hourly(pattern="data/raw/seongbuk_station_observations*.csv"):
    """대여소별 이용 가능수 스냅샷 → 시간별 대여/반납 추정 (성북구 합계)

    이용 가능수가 줄면 대여, 늘면 반납으로 추정한다.
    """
    raw = read_raw_folder(pattern)
    raw = raw.dropna(subset=["available_bikes"])

    # UTC → 한국 시간 (기상 데이터와 시간 기준을 맞춤)
    raw["time"] = (
        pd.to_datetime(raw["collected_at"], utc=True)
        .dt.tz_convert("Asia/Seoul")
        .dt.tz_localize(None)
    )

    raw = raw.drop_duplicates(["station_id", "time"])
    raw = raw.sort_values(["station_id", "time"])

    # 같은 대여소의 직전 스냅샷과 차이 계산
    raw["diff"] = raw.groupby("station_id")["available_bikes"].diff()
    raw = raw.dropna(subset=["diff"]).copy()

    raw["rent"] = (-raw["diff"]).clip(lower=0)   # 줄어든 만큼 = 대여
    raw["return"] = raw["diff"].clip(lower=0)    # 늘어난 만큼 = 반납
    raw["datetime"] = raw["time"].dt.floor("h")

    hourly = raw.groupby("datetime")[["rent", "return"]].sum()

    # 활동이 없었던 시간도 0으로 채우기
    full_range = pd.date_range(hourly.index.min(), hourly.index.max(), freq="h")
    hourly = hourly.reindex(full_range, fill_value=0)
    hourly.index.name = "datetime"

    hourly = hourly.round().astype(int).reset_index()
    return hourly


def get_processed(path, builder, rebuild=False):
    """저장된 분석용 CSV가 있으면 읽고, 없거나 rebuild=True면 만들어서 저장"""
    if os.path.exists(path) and not rebuild:
        print(f"저장된 파일 사용: {path}")
        return pd.read_csv(path, parse_dates=["datetime"])

    df = builder()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    df.to_csv(path, index=False)
    print(f"분석용 파일 저장: {path} ({len(df)}행)")
    return df