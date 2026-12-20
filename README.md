# monitor-license-on-github

GitHub 전체 공개 레포지토리의 **라이선스 분포 추이**를 GitHub Search API로 수집·시각화한다.

## 방법

`search/repositories`에 `license:<key> created:<연도 범위>`로 검색해 `total_count`(개수)만 기록한다.
같은 기간의 전체 개수(라이선스 조건 없음)도 함께 받아 비율을 계산한다.

- 연도: 2008 ~ 2026 (2026년은 12/20 수집 시점까지의 부분 집계)
- 라이선스 18종: mit, apache-2.0, gpl-3.0, gpl-2.0, agpl-3.0, lgpl-3.0, lgpl-2.1, bsd-3-clause,
  bsd-2-clause, mpl-2.0, isc, unlicense, cc0-1.0, cc-by-4.0, epl-2.0, bsl-1.0, wtfpl, other
  - `other`: GitHub이 라이선스 파일은 찾았지만 종류를 판별하지 못한 경우
- 모든 조회에서 `incomplete_results=false` (개수가 잘리지 않음)

### 해석상 주의 (한계)

- **"그 해에 만들어져서 지금도 남아 있는 레포의 현재 라이선스"** 분포다. 삭제된 레포는 빠지고, 라이선스가 바뀐 레포는 현재 라이선스로 잡힌다.
- 검색 기본값에 따라 **포크는 제외**된다.
- 연습용·빈 레포까지 모두 포함한다. `--min-stars` 옵션으로 "실사용 레포"만 따로 볼 수 있다(아직 미수집).

## 결과 (연 단위, 2026-12-20 수집)

### 1. 연도별 신규 공개 레포 수
![new repos](charts/01_new_repos.png)

### 2. 신규 레포 중 라이선스가 있는 비율
![licensed ratio](charts/02_licensed_ratio.png)

### 3. 라이선스별 점유율 (라이선스가 있는 레포 = 100%)
![license share](charts/03_license_share.png)

### 관찰 요약

- 신규 레포 수는 2020년 2,100만 → 2024년 4,300만 → 2025년 5,800만 → **2026년 9,400만(12/20 기준)**으로 최근 급증했다.
- 라이선스가 있는 비율은 2008년 30%에서 꾸준히 떨어져 2022~2025년 약 9%였고, 2026년에는 12%로 반등했다.
- **MIT**는 2011년 31%에서 계속 늘어 2025~2026년 약 65%를 차지한다.
- **Apache-2.0**은 2016년 15%로 정점을 찍은 뒤 10~12% 수준이다.
- **GPL-3.0**은 2016~2024년 11~13%였다가 2025년 8%, 2026년 5.5%로 줄었다.
- **GPL-2.0**은 2015년 12%에서 2016년 4%로 급감한 뒤 1% 안팎이다. 같은 해 GPL-3.0이 두 배로 늘어, 실제 선호 변화인지 GitHub 판별 방식의 영향인지 확인이 필요하다.
- **other(미판별)**는 초기에 25~31%로 컸다가 7% 안팎까지 줄었지만, 2026년에 14%로 다시 늘었다.

전체 수치: [`data/license_share_yearly.csv`](data/license_share_yearly.csv) (원자료: [`data/license_counts_yearly.csv`](data/license_counts_yearly.csv))

## 실행

```bash
pip install -r requirements.txt
gh auth login                 # 또는 GH_TOKEN 환경변수
python collect.py             # 2008~올해 연 단위 수집 (약 360회 호출, 20~30분)
python plot.py                # charts/*.png, data/license_share_yearly.csv 생성
```

`collect.py`는 이미 받은 (연도, 라이선스) 조합을 건너뛰므로, 중단돼도 다시 실행하면 이어서 수집한다.

| 파일 | 내용 |
|---|---|
| `collect.py` | 연도 × 라이선스별 개수 수집 (`--start`, `--end`, `--min-stars`, `--out`) |
| `plot.py` | 차트 3종과 요약 CSV 생성 |
| `data/license_counts_yearly.csv` | 원자료 (long 형식) |
| `data/license_share_yearly.csv` | 연도별 전체/라이선스 보유 수, 비율, 라이선스별 점유율 |
| `charts/` | 시각화 결과 |
