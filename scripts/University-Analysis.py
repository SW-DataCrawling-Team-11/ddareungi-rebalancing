import requests
import pandas as pd
import geopandas as gpd

from pathlib import Path
from shapely.geometry import Polygon
from shapely.ops import unary_union


# 1. 경로 설정
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

STATIONS_FILE = DATA_DIR / "seongbuk_stations.csv"
ANALYSIS_FILE = DATA_DIR / "seongbuk_facilities_analysis.csv"

OVERPASS_URL = "https://overpass-api.de/api/interpreter"

RADII = [100, 300, 500]


# 2. 대학별 OSM Way ID
UNIVERSITY_WAYS = {
    "고려대학교": [26253960],
    "국민대학교": [173018858],
    "동덕여자대학교": [649380298],
    "서경대학교": [380851207],
    "성신여자대학교": [26323743, 475332792],
    "한성대학교": [
        223434839,
        1160652007,
        1160652009,
        1160683105,
    ],
    "한국예술종합학교": [330535350],
}


# 3. Overpass API 요청
import time
import requests


def get_overpass_data(query):

    urls = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    ]

    headers = {
        "User-Agent": "TtareungiUniversityAnalysis/1.0",
        "Accept": "application/json",
    }

    for attempt in range(3):

        url = urls[attempt % len(urls)]

        print(f"Overpass 요청 ({attempt + 1}/3): {url}")

        try:
            response = requests.post(
                url,
                data={"data": query},
                headers=headers,
                timeout=180,
            )

            if response.status_code == 200:
                data = response.json()

                if "remark" in data:
                    raise RuntimeError(data["remark"])

                return data["elements"]

            # 406은 재시도하지 않음
            if response.status_code == 406:
                raise RuntimeError(
                    "406 오류: 서버에서 요청을 차단했습니다."
                )

            # 서버 과부하일 때만 재시도
            if response.status_code in [429, 502, 503, 504]:
                wait = 30 * (2 ** attempt)

                print(
                    f"서버 응답 {response.status_code}. "
                    f"{wait}초 후 재시도합니다."
                )

                if attempt < 2:
                    time.sleep(wait)
                    continue

            response.raise_for_status()

        except requests.RequestException as e:

            if attempt == 2:
                raise RuntimeError(
                    f"Overpass API 요청 실패: {e}"
                )

            wait = 30 * (2 ** attempt)

            print(f"연결 실패. {wait}초 후 재시도합니다.")
            time.sleep(wait)

    raise RuntimeError("Overpass API 요청을 3회 시도했지만 실패했습니다.")

# 4. Way를 Polygon으로 변환
def make_polygon(element):

    coordinates = [
        (point["lon"], point["lat"])
        for point in element["geometry"]
    ]

    if coordinates[0] != coordinates[-1]:
        coordinates.append(coordinates[0])

    polygon = Polygon(coordinates)

    if not polygon.is_valid:
        polygon = polygon.buffer(0)

    return polygon


def main():

    # 5. 데이터 불러오기
    stations = pd.read_csv(STATIONS_FILE)
    result = pd.read_csv(ANALYSIS_FILE)

    if stations["station_id"].duplicated().any():
        raise ValueError("대여소 ID 중복")

    if result["station_id"].duplicated().any():
        raise ValueError("분석 데이터 ID 중복")

    if set(stations["station_id"]) != set(result["station_id"]):
        raise ValueError("두 파일의 대여소 ID가 일치하지 않습니다.")

    # 6. 대학 Way ID 전체 조회
    all_way_ids = [
        way_id
        for ids in UNIVERSITY_WAYS.values()
        for way_id in ids
    ]

    query = f"""
    [out:json][timeout:180];
    way(id:{",".join(map(str, all_way_ids))});
    out geom;
    """

    elements = get_overpass_data(query)

    returned_ids = {
        element["id"]
        for element in elements
    }

    missing_ids = set(all_way_ids) - returned_ids

    if missing_ids:
        raise ValueError(f"조회 실패한 Way ID: {missing_ids}")

    # 7. 대학별 캠퍼스 폴리곤 통합
    universities = {}

    for name, way_ids in UNIVERSITY_WAYS.items():

        polygons = [
            make_polygon(element)
            for element in elements
            if element["id"] in way_ids
        ]

        universities[name] = unary_union(polygons)

    # 8. 좌표계 변환
    station_gdf = gpd.GeoDataFrame(
        stations,
        geometry=gpd.points_from_xy(
            stations["longitude"],
            stations["latitude"]
        ),
        crs="EPSG:4326"
    ).to_crs("EPSG:5186")

    university_gdf = gpd.GeoSeries(
        list(universities.values()),
        crs="EPSG:4326"
    ).to_crs("EPSG:5186")

    # 9. 대여소별 대학 최단거리 계산
    counts = {radius: [] for radius in RADII}

    for station in station_gdf.geometry:

        distances = [
            university.distance(station)
            for university in university_gdf
        ]

        for radius in RADII:
            counts[radius].append(
                sum(distance <= radius for distance in distances)
            )

    # 10. 기존 분석 데이터에 대학 변수 반영
    result = result.set_index("station_id")
    result = result.loc[stations["station_id"]]

    for radius in RADII:
        result[f"university_count_{radius}m"] = counts[radius]

    result = result.reset_index()

    # 11. 결과 저장
    if len(result) != len(stations):
        raise ValueError("대여소 개수가 변경되었습니다.")

    result.to_csv(
        ANALYSIS_FILE,
        index=False,
        encoding="utf-8-sig"
    )

    # 12. 결과 출력
    print("\n===== 대학 주변 분석 결과 =====")
    print(f"대여소 수: {len(result)}")
    print(f"대학 수: {len(universities)}")

    for radius in RADII:

        column = f"university_count_{radius}m"

        zero = (result[column] == 0).sum()
        nonzero = (result[column] > 0).sum()

        print(
            f"{radius}m: "
            f"0개 {zero}개 / "
            f"1개 이상 {nonzero}개"
        )

    print(f"\n저장 완료: {ANALYSIS_FILE}")


if __name__ == "__main__":
    main()