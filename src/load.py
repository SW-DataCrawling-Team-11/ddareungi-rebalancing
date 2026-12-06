import glob

import pandas as pd


def read_csv_auto(path):
    """UTF-8 또는 CP949 인코딩을 자동으로 판별해서 읽기"""
    for enc in ["utf-8-sig", "cp949"]:
        try:
            return pd.read_csv(path, encoding=enc)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"인코딩을 알 수 없습니다: {path}")


def read_raw_folder(pattern):
    """패턴에 맞는 원본 CSV를 모두 읽어서 하나로 합치기"""
    files = sorted(glob.glob(pattern))
    if not files:
        raise FileNotFoundError(f"원본 파일이 없습니다: {pattern}")

    print("원본 파일 읽는 중:")
    for f in files:
        print(f"  - {f}")

    return pd.concat([read_csv_auto(f) for f in files], ignore_index=True)


def load_processed(path):
    """분석용 CSV 읽기 (datetime 컬럼은 날짜로 변환)"""
    return pd.read_csv(path, parse_dates=["datetime"])