from pathlib import Path
from itertools import combinations
import math
import re

import pandas as pd


BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

INPUT_PATH = DATA_DIR / "seongbuk_facilities.csv"
OUTPUT_PATH = DATA_DIR / "seongbuk_facilities_analysis.csv"

RADII = [100, 300, 500]

TAG_COLUMNS = [
    "amenity",
    "shop",
    "leisure",
    "tourism",
    "public_transport",
    "railway",
    "station",
    "highway",
    "office",
]

CATEGORY_ORDER = [
    "rail_station",
    "bus_stop",
    "university",
    "education",
    "food",
    "commercial",
    "park",
    "sports_pitch",
    "medical",
    "culture_public",
    "office",
]

CATEGORY_MAP = {
    # 도시철도역
    ("station", "subway"): "rail_station",
    ("station", "light_rail"): "rail_station",

    # 버스정류장
    ("highway", "bus_stop"): "bus_stop",

    # 대학교
    ("amenity", "university"): "university",

    # 교육시설
    ("amenity", "school"): "education",
    ("amenity", "kindergarten"): "education",
    ("amenity", "prep_school"): "education",
    ("amenity", "language_school"): "education",
    ("amenity", "music_school"): "education",
    ("amenity", "childcare"): "education",
    ("office", "educational_institution"): "education",

    # 음식점·외식
    ("amenity", "restaurant"): "food",
    ("amenity", "cafe"): "food",
    ("amenity", "fast_food"): "food",
    ("amenity", "bar"): "food",
    ("amenity", "pub"): "food",
    ("amenity", "ice_cream"): "food",
    ("amenity", "food_court"): "food",
    ("shop", "bakery"): "food",
    ("shop", "confectionery"): "food",
    ("shop", "pastry"): "food",
    ("shop", "pasta"): "food",

    # 상업·생활편의
    ("shop", "convenience"): "commercial",
    ("shop", "supermarket"): "commercial",
    ("shop", "grocery"): "commercial",
    ("shop", "greengrocer"): "commercial",
    ("shop", "butcher"): "commercial",
    ("shop", "department_store"): "commercial",
    ("amenity", "marketplace"): "commercial",

    # 공원·체육
    ("leisure", "park"): "park",
    ("leisure", "playground"): "park",
    ("leisure", "fitness_station"): "park",

    # 운동장 별도 집계
    ("leisure", "pitch"): "sports_pitch",

    # 의료
    ("amenity", "pharmacy"): "medical",
    ("amenity", "doctors"): "medical",
    ("amenity", "dentist"): "medical",
    ("amenity", "clinic"): "medical",
    ("amenity", "hospital"): "medical",

    # 문화·공공
    ("amenity", "library"): "culture_public",
    ("amenity", "theatre"): "culture_public",
    ("amenity", "cinema"): "culture_public",
    ("amenity", "arts_centre"): "culture_public",
    ("amenity", "townhall"): "culture_public",
    ("amenity", "community_centre"): "culture_public",
    ("tourism", "museum"): "culture_public",
    ("tourism", "gallery"): "culture_public",

    # 업무
    ("office", "company"): "office",
    ("office", "government"): "office",
    ("office", "it"): "office",
    ("office", "graphic_design"): "office",
    ("office", "architect"): "office",
    ("office", "telecommunication"): "office",
    ("office", "research"): "office",
    ("office", "newspaper"): "office",
    ("office", "forestry"): "office",
    ("office", "accountant"): "office",
    ("office", "moving_company"): "office",
    ("office", "diplomatic"): "office",
}

# 같은 중복 OSM 객체의 태그 값을 합치는 함수
def combine_values(series):
    values = set()

    for value in series:
        if pd.notna(value):
            for item in str(value).split("|"):
                item = item.strip()
                if item:
                    values.add(item)

    return "|".join(sorted(values))


def first_nonempty(series):
    for value in series:
        if pd.notna(value) and str(value).strip():
            return value
    return None


def parse_bool(value):
    if isinstance(value, bool):
        return value

    if pd.isna(value):
        return False

    return str(value).strip().lower() in [
        "true", "1", "yes"
    ]


def classify_row(row):
    categories = set()

    for key in TAG_COLUMNS:
        value = row.get(key)

        if pd.isna(value):
            continue

        for tag_value in str(value).split("|"):
            tag = (key, tag_value.strip())

            if tag in CATEGORY_MAP:
                categories.add(CATEGORY_MAP[tag])

    return sorted(categories)


def normalize_name(value):
    if pd.isna(value):
        return ""

    value = str(value).strip().casefold()
    return re.sub(r"\s+", "", value)


def haversine_m(lat1, lon1, lat2, lon2):
    earth_radius = 6_371_000

    lat1, lon1, lat2, lon2 = map(
        math.radians,
        [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * earth_radius * math.asin(math.sqrt(a))


def check_duplicate_candidates(df):
    # 대여소별 반복 데이터를 제거하고 고유 OSM 객체만 확인
    objects = df.drop_duplicates(
        subset=["osm_type", "osm_id"]
    ).copy()

    objects["normalized_name"] = (
        objects["facility_name"].map(normalize_name)
    )

    objects["latitude"] = pd.to_numeric(
        objects["latitude"], errors="coerce"
    )

    objects["longitude"] = pd.to_numeric(
        objects["longitude"], errors="coerce"
    )

    objects = objects.dropna(
        subset=["latitude", "longitude"]
    )

    objects = objects[
        objects["normalized_name"] != ""
    ]

    candidates = []

    for _, group in objects.groupby("normalized_name"):
        records = group.to_dict("records")

        for a, b in combinations(records, 2):

            # 같은 OSM 유형끼리는 비교하지 않음
            if a["osm_type"] == b["osm_type"]:
                continue

            distance = haversine_m(
                a["latitude"],
                a["longitude"],
                b["latitude"],
                b["longitude"]
            )

            if distance <= 10:
                candidates.append({
                    "name": a["facility_name"],
                    "osm_type_1": a["osm_type"],
                    "osm_id_1": a["osm_id"],
                    "osm_type_2": b["osm_type"],
                    "osm_id_2": b["osm_id"],
                    "distance_m": round(distance, 2)
                })

    print("\n동일 이름·10m 이내 중복 후보")

    if not candidates:
        print("후보 없음")
        return

    candidate_df = pd.DataFrame(candidates)

    print(candidate_df.to_string(index=False))
    print(f"\n중복 검토 후보: {len(candidate_df)}쌍")
    print("자동 삭제하지 않았습니다.")


def main():

    if not INPUT_PATH.exists():
        raise FileNotFoundError(
            f"원본 파일을 찾을 수 없습니다: {INPUT_PATH}"
        )

    df = pd.read_csv(
        INPUT_PATH,
        encoding="utf-8-sig",
        dtype={"osm_id": "string"},
        low_memory=False
    )

    print(f"원본 데이터: {len(df):,}행")

    required_columns = [
        "station_id",
        "station_name",
        "osm_type",
        "osm_id",
        "facility_name",
        "distance_m",
        "latitude",
        "longitude",
    ]

    for radius in RADII:
        required_columns.append(f"within_{radius}m")

    missing = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing:
        raise ValueError(f"필수 컬럼 누락: {missing}")

    for col in TAG_COLUMNS:
        if col not in df.columns:
            df[col] = pd.NA

    # 대여소별 동일 OSM 객체 중복 제거
    dedup_keys = [
        "station_id",
        "osm_type",
        "osm_id"
    ]

    original_rows = len(df)

    # 동일 객체의 태그는 합치고, 반경 포함 여부는 하나라도 True면 True
    aggregation = {
        "station_name": first_nonempty,
        "facility_name": first_nonempty,
        "latitude": first_nonempty,
        "longitude": first_nonempty,
        "distance_m": "min",
    }

    for col in TAG_COLUMNS:
        aggregation[col] = combine_values

    for radius in RADII:
        col = f"within_{radius}m"
        aggregation[col] = lambda values: any(
            parse_bool(value) for value in values
        )

    df = df.groupby(
        dedup_keys,
        as_index=False,
        sort=False
    ).agg(aggregation)

    print(f"중복 제거 후: {len(df):,}행")
    print(f"제거된 중복: {original_rows - len(df):,}행")

    # 시설 분류
    df["_categories"] = df.apply(
        classify_row,
        axis=1
    )

    # 자전거 대여시설은 분석 변수에서 제외하고 참고용으로만 확인
    bicycle_rental_count = (
        df["amenity"].fillna("").str.split("|")
        .apply(lambda values: "bicycle_rental" in values)
        .sum()
    )

    print(f"자전거 대여시설 참고 객체: {bicycle_rental_count:,}개")

    # 대여소 목록
    result = (
        df[["station_id", "station_name"]]
        .drop_duplicates(subset=["station_id"])
        .copy()
    )

    # 반경별 카테고리 시설 개수 집계
    for radius in RADII:

        within_col = f"within_{radius}m"

        selected = df[
            df[within_col].map(parse_bool)
        ].copy()

        for category in CATEGORY_ORDER:

            category_data = selected[
                selected["_categories"].apply(
                    lambda categories: category in categories
                )
            ]

            counts = category_data.groupby(
                "station_id"
            ).size()

            result[
                f"{category}_count_{radius}m"
            ] = (
                result["station_id"]
                .map(counts)
                .fillna(0)
                .astype(int)
            )

    # 컬럼 정리 및 정렬
    result = result.sort_values(
        "station_id"
    ).reset_index(drop=True)

    result.to_csv(
        OUTPUT_PATH,
        index=False,
        encoding="utf-8-sig"
    )

    # 중복 후보 확인
    check_duplicate_candidates(df)

    print("\n분석용 데이터 생성 완료")
    print(f"저장 위치: {OUTPUT_PATH}")
    print(f"대여소 수: {len(result)}")
    print(f"결과 크기: {result.shape}")

    print("\n300m 기준 시설 개수")
    for category in CATEGORY_ORDER:
        col = f"{category}_count_300m"
        print(f"{category}: {result[col].sum():,}")

    print("\n결과 미리보기")
    print(result.head().to_string(index=False))


if __name__ == "__main__":
    main()
