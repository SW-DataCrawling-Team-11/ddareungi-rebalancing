import pandas as pd
import requests

from shapely.geometry import shape, Point
from pathlib import Path


# 1. 대여소 CSV 읽기

# 프로젝트 최상위 폴더
base_dir = Path(__file__).resolve().parent.parent

df = pd.read_csv(
    base_dir / "data" / "stations_20261126_171500_KST.csv"
)

print("전체 대여소 수:", len(df))


# 2. 좌표 데이터 정리

df["latitude"] = pd.to_numeric(
    df["latitude"], errors="coerce"
)

df["longitude"] = pd.to_numeric(
    df["longitude"], errors="coerce"
)

# 좌표가 없거나 0인 행 제거
df = df.dropna(subset=["latitude", "longitude"])

df = df[
    (df["latitude"] != 0) &
    (df["longitude"] != 0)
].copy()


# 3. 성북구 행정구역 경계 가져오기

url = "https://nominatim.openstreetmap.org/search"

params = {
    "q": "성북구, 서울특별시, 대한민국",
    "format": "jsonv2",
    "polygon_geojson": 1,
    "limit": 10
}

headers = {
    "User-Agent": "Ttareungi-Facilities-Crawler/1.0"
}

response = requests.get(
    url,
    params=params,
    headers=headers,
    timeout=30
)

response.raise_for_status()

results = response.json()


# Nominatim 검색 결과 확인
print("\n[Nominatim 검색 결과]")

for result in results:
    print(
        "name:", result.get("name"),
        "| category:", result.get("category"),
        "| type:", result.get("type"),
        "| geojson:", "geojson" in result,
        "| display_name:", result.get("display_name")
    )


# 성북구 행정구역 경계 찾기
boundary_data = None

for result in results:
    if (
        result.get("category") == "boundary"
        and result.get("type") == "administrative"
        and "geojson" in result
        and "성북구" in result.get("display_name", "")
    ):
        boundary_data = result["geojson"]
        break

if boundary_data is None:
    raise ValueError("성북구 행정구역 경계를 찾지 못했습니다.")

# GeoJSON을 Shapely 도형으로 변환
boundary = shape(boundary_data)

print("\n성북구 경계 데이터 수신 성공")


# 4. 대여소 좌표가 경계 안에 있는지 확인 

def is_in_seongbuk(row):

    point = Point(
        row["longitude"],
        row["latitude"]
    )

    return boundary.covers(point)


df["is_seongbuk"] = df.apply(
    is_in_seongbuk,
    axis=1
)


# 5. 성북구 대여소만 추출

seongbuk_df = df[
    df["is_seongbuk"]
].copy()

seongbuk_df = seongbuk_df.drop(
    columns=["is_seongbuk"]
)


# 6. 결과 출력 및 저장 

print("\n전체 유효 대여소:", len(df))
print("성북구 대여소:", len(seongbuk_df))

print("\n성북구 대여소 목록:")

print(
    seongbuk_df[
        ["station_id", "station_name", "latitude", "longitude"]
    ].head(20)
)

output_path = base_dir / "data" / "seongbuk_stations.csv"

seongbuk_df.to_csv(
    output_path,
    index=False,
    encoding="utf-8-sig"
)

print("\n저장 완료:", output_path)
