# 따릉이 재배치 알고리즘 — 날씨 상관분석

## 프로젝트 개요
성북구 따릉이 대여·반납 데이터와 기상 데이터를 이용해 날씨에 따른 대여 패턴을 분석합니다.

## 데이터
- 기간: 2026.11.13 ~
- 출처: 직접 크롤링 (따릉이 대여/반납, 서울시 기상)
- 원본은 `data/raw/`에 두며 깃에는 올리지 않습니다.

## 실행 방법
```bash
pip install -r requirements.txt
python main.py
```

## 모듈 설명
- `src/load.py`: 데이터 로딩
- `src/preprocess.py`: 시간·대여소 단위 집계, 기상 결합
- `src/weather_corr.py`: 날씨 상관분석 (담당: 본인)

## 결과
`results/weather_corr_summary.csv`에 날씨 변수별 상관계수가 저장됩니다.

## 한계
분석 기간이 약 20일로 짧아 표본이 제한적입니다.