import pandas as pd
import requests
import math
import time
from pathlib import Path


# 1. 파일 경로 및 대여소 데이터 불러오기

base_dir = Path(__file__).resolve().parent.parent

df = pd.read_csv(
    base_dir / "data" / "seongbuk_stations.csv"
)

print("성북구 대여소 수:", len(df))


# 2. 두 지점 사이의 거리 계산 함수

def calculate_distance(lat1, lon1, lat2, lon2):

    R = 6371000

    lat1 = math.radians(lat1)
    lat2 = math.radians(lat2)

    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    distance = 2 * R * math.asin(math.sqrt(a))

    return distance


# 3. Overpass API 설정

url = "https://ovp.dresel.systems/api-as/interpreter"

headers = {
    "User-Agent": "Ttareungi-Facilities-Crawler/1.0",
    "Accept": "application/json"
}

session = requests.Session()


# 4. 전체 수집 결과 저장 공간

poi_list = []

output_path = base_dir / "data" / "seongbuk_facilities.csv"

failed_stations = []


# 5. 대여소별 주변 시설 수집

for index, station in df.iterrows():

    station_id = station["station_id"]
    station_name = station["station_name"]

    lat = float(station["latitude"])
    lon = float(station["longitude"])

    print(f"\n[{index + 1}/{len(df)}] {station_name} 수집 시작")


    # 500m 주변 시설 검색

    query = f"""
    [out:json][timeout:60];

    (
      nwr(around:500,{lat},{lon})["amenity"];
      nwr(around:500,{lat},{lon})["shop"];
      nwr(around:500,{lat},{lon})["leisure"];
      nwr(around:500,{lat},{lon})["tourism"];
      nwr(around:500,{lat},{lon})["public_transport"];
      nwr(around:500,{lat},{lon})["railway"="station"];
      nwr(around:500,{lat},{lon})["highway"="bus_stop"];
      nwr(around:500,{lat},{lon})["office"];
    );

    out center;
    """


    # API 요청 및 오류 재시도

    elements = None

    for attempt in range(3):

        try:
            response = session.post(
                url,
                data={"data": query},
                headers=headers,
                timeout=120
            )

            response.raise_for_status()

            elements = response.json()["elements"]

            break

        except (requests.RequestException, ValueError, KeyError) as e:

            print(f"요청 실패 ({attempt + 1}/3):", e)

            if attempt < 2:
                time.sleep(10)


    # 세 번 모두 실패한 경우 다음 대여소로 이동

    if elements is None:

        print("이 대여소 수집 실패:", station_name)
        failed_stations.append(station_name)
        continue

    print("수집된 OSM 객체:", len(elements))


    # 시설 데이터 정리

    for element in elements:

        tags = element.get("tags", {})

        # 노드 좌표
        if "lat" in element and "lon" in element:

            poi_lat = element["lat"]
            poi_lon = element["lon"]

        # way / relation 중심 좌표
        elif "center" in element:

            poi_lat = element["center"]["lat"]
            poi_lon = element["center"]["lon"]

        else:
            continue


        # 대여소와 시설 사이 거리 계산

        distance = calculate_distance(
            lat,
            lon,
            poi_lat,
            poi_lon
        )

        # 500m 초과 객체 제외
        if distance > 500:
            continue


        poi_list.append({

            "station_id": station_id,
            "station_name": station_name,

            "osm_type": element["type"],
            "osm_id": element["id"],

            "facility_name": tags.get("name"),

            "amenity": tags.get("amenity"),
            "shop": tags.get("shop"),
            "leisure": tags.get("leisure"),
            "tourism": tags.get("tourism"),

            "public_transport": tags.get("public_transport"),
            "railway": tags.get("railway"),
            "station": tags.get("station"),
            "highway": tags.get("highway"),

            "office": tags.get("office"),

            "latitude": poi_lat,
            "longitude": poi_lon,

            "distance_m": round(distance, 1),

            # 거리별 포함 여부
            "within_100m": distance <= 100,
            "within_300m": distance <= 300,
            "within_500m": distance <= 500

        })


    # 중간 저장

    poi_df = pd.DataFrame(poi_list)

    poi_df.to_csv(
        output_path,
        index=False,
        encoding="utf-8-sig"
    )

    print("현재까지 누적 수집:", len(poi_df))

    time.sleep(2)


# 6. 최종 결과 저장

poi_df = pd.DataFrame(poi_list)

poi_df.to_csv(
    output_path,
    index=False,
    encoding="utf-8-sig"
)


# 7. 수집 결과 확인

print("\n================================")
print("전체 대여소 수집 작업 종료")
print("최종 수집 객체 수:", len(poi_df))
print("100m 이내 객체:", poi_df["within_100m"].sum())
print("300m 이내 객체:", poi_df["within_300m"].sum())
print("500m 이내 객체:", poi_df["within_500m"].sum())
print("저장 위치:", output_path)
print("수집 실패 대여소 수:", len(failed_stations))
print("================================")

if failed_stations:
    print("수집 실패 대여소:")
    for name in failed_stations:
        print("-", name)

print(poi_df.head(10))
