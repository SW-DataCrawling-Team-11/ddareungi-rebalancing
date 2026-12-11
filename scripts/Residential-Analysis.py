import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd


# ==========================================
# 1. 경로 및 설정
# ==========================================

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

ZIP_PATH = DATA_DIR / "AL_D010_11_20261109.zip"
EXTRACT_DIR = DATA_DIR / "raw_residential_gis"

SHP_PATH = EXTRACT_DIR / "AL_D010_11_20261109.shp"
STATION_PATH = DATA_DIR / "seongbuk_stations.csv"

OUTPUT_PATH = DATA_DIR / "seongbuk_residential_analysis.csv"

RADII = [100, 300, 500]


# ==========================================
# 2. SHP 압축 해제
# ==========================================

if not SHP_PATH.exists():
    EXTRACT_DIR.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(ZIP_PATH, "r") as zip_ref:
        zip_ref.extractall(EXTRACT_DIR)

print("GIS 건물 데이터 준비 완료")


# ==========================================
# 3. 대여소 데이터 불러오기
# ==========================================

stations = pd.read_csv(
    STATION_PATH,
    encoding="utf-8-sig"
)


def find_column(df, candidates):
    for col in candidates:
        if col in df.columns:
            return col

    raise ValueError(
        f"컬럼을 찾을 수 없습니다: {candidates}\n"
        f"현재 컬럼: {df.columns.tolist()}"
    )


id_col = find_column(
    stations,
    ["station_id", "대여소번호", "대여소 ID"]
)

name_col = find_column(
    stations,
    ["station_name", "대여소명", "대여소 이름"]
)

lat_col = find_column(
    stations,
    ["latitude", "위도", "lat"]
)

lon_col = find_column(
    stations,
    ["longitude", "경도", "lon", "lng"]
)

stations[lat_col] = pd.to_numeric(
    stations[lat_col], errors="coerce"
)

stations[lon_col] = pd.to_numeric(
    stations[lon_col], errors="coerce"
)

stations = stations.dropna(
    subset=[lat_col, lon_col]
).copy()


# ==========================================
# 4. GIS 건물 데이터 불러오기
# ==========================================

buildings = gpd.read_file(
    SHP_PATH,
    engine="pyogrio"
)

print(f"전체 건물 데이터: {len(buildings):,}")


# 성북구 법정동코드 앞 5자리: 11290
buildings = buildings[
    buildings["A3"]
    .astype(str)
    .str.startswith("11290")
].copy()

print(f"성북구 건물 데이터: {len(buildings):,}")


# ==========================================
# 5. 주거용 건물 필터링
# ==========================================

# A9: 건축물용도명
# A14: 연면적(m²)

buildings["A9"] = (
    buildings["A9"]
    .fillna("")
    .astype(str)
    .str.strip()
)

residential = buildings[
    buildings["A9"].isin([
        "단독주택",
        "공동주택"
    ])
].copy()

residential["A14"] = pd.to_numeric(
    residential["A14"],
    errors="coerce"
).fillna(0)

# 유효한 건물 도형만 사용
residential = residential[
    residential.geometry.notna()
    & ~residential.geometry.is_empty
].copy()

print("\n주거용 건물 분류")
print(residential["A9"].value_counts())
print(f"주거용 건물 합계: {len(residential):,}")


# ==========================================
# 6. 좌표계 통일 및 건물 중심점 생성
# ==========================================

# GIS 원본 좌표계는 EPSG:5186
# 미터 단위 거리 계산을 위해 그대로 사용

if residential.crs is None:
    raise ValueError("건물 데이터의 좌표계를 확인할 수 없습니다.")

residential = residential.to_crs(epsg=5186)

# 유효하지 않은 건물 도형 보정
residential.geometry = residential.geometry.make_valid()

# 각 건물 폴리곤의 중심점 생성
residential["center"] = residential.geometry.centroid

# 중심점만 담은 GeoDataFrame 생성
building_centers = gpd.GeoDataFrame(
    residential[["A9", "A14"]].copy(),
    geometry=residential["center"],
    crs=residential.crs
)

# 대여소 좌표를 동일한 좌표계로 변환
station_gdf = gpd.GeoDataFrame(
    stations.copy(),
    geometry=gpd.points_from_xy(
        stations[lon_col],
        stations[lat_col]
    ),
    crs="EPSG:4326"
)

station_gdf = station_gdf.to_crs(
    building_centers.crs
)


# ==========================================
# 7. 대여소별 거리 계산 및 집계
# ==========================================

results = []

for _, station in station_gdf.iterrows():

    # 대여소와 각 건물 중심점 사이의 직선거리
    distances = building_centers.geometry.distance(
        station.geometry
    )

    result = {
        "station_id": station[id_col],
        "station_name": station[name_col]
    }

    for radius in RADII:

        # 해당 반경 안에 있는 건물
        within = distances <= radius

        # 단독주택 / 공동주택 각각 집계
        for house_type, label in [
            ("단독주택", "single_family"),
            ("공동주택", "multi_family")
        ]:

            selected = (
                within
                & building_centers["A9"].eq(house_type)
            )

            # 건물 개수
            result[
                f"{label}_count_{radius}m"
            ] = int(selected.sum())

            # 연면적 합계(m²)
            result[
                f"{label}_area_{radius}m"
            ] = round(
                building_centers.loc[selected, "A14"].sum(),
                2
            )

    results.append(result)

    print(f"완료: {station[name_col]}")


# ==========================================
# 8. CSV 하나로 저장
# ==========================================

result_df = pd.DataFrame(results)

result_df.to_csv(
    OUTPUT_PATH,
    index=False,
    encoding="utf-8-sig"
)

print("\n주거시설 분석 완료")
print(f"저장 파일: {OUTPUT_PATH}")
print(f"대여소 수: {len(result_df)}")
print(f"결과 크기: {result_df.shape}")

print("\n결과 미리보기")
print(result_df.head())
