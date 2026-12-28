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

라이선스별 차이는 [`docs/licenses.md`](docs/licenses.md)에 정리했다.

전체 수치: [`data/license_share_yearly.csv`](data/license_share_yearly.csv) (원자료: [`data/license_counts_yearly.csv`](data/license_counts_yearly.csv))

## MITNC-1.0 ("MIT + NO CLAUDE") 확산 추이

2026-12-19 공개된 MIT 변형 라이선스. Anthropic만 사용을 금지한다 (설명: [`docs/licenses.md`](docs/licenses.md#mitnc-10-mit--no-claude)).
GitHub이 표준 라이선스로 인식하지 않아(`other`/NOASSERTION) `license:` 검색으로는 셀 수 없으므로 `mitnc.py`가 아래 지표를 따로 수집한다.

![MITNC adoption](charts/04_mitnc_adoption.png)

- 막대: KST 날짜별로 MITNC를 처음 언급한 커밋이 나온 레포 수. 마지막 날은 수집 시각까지의 값이라 옅게 표시한다.
- 선: 누적 레포 수와 누적 계정 수. 한 계정이 레포 수백 개를 한꺼번에 바꾸기도 해서 계정 수를 함께 본다.

| 지표 (2026-12-28 기준) | 값 | 12-20 기준 (첫 측정) |
|---|---|---|
| 커밋 메시지에 MITNC를 언급한 레포 (포크 제외) | 22,634개 (계정 5,522개) | 4,770개 (계정 868개) |
| 코드 검색 `"MITNC-1.0" filename:LICENSE` | 4,920개 파일 | 1,148개 |
| 레포 검색 `mitnc in:name,description,readme` | 13,982개 | 3,038개 |
| 커밋 검색 `MITNC` | 27,795건 | 5,387건 |

커밋 기준 레포 수는 07:39 UTC, 나머지 세 줄은 01:13 UTC 스냅샷 값이다.

- 일별 신규 레포는 12-21(KST)에 6,757개로 정점을 찍고 줄어, 12-25부터는 하루 약 1,000개로 일정하다.
- 공개 9일 만에 누적 약 2만 2천 개 레포, 5,500여 계정으로 늘었다. 계정의 56%는 레포 1개만 바꿨고,
  50개 이상을 바꾼 계정은 29개다(상위 10개 계정이 레포의 약 8%).
- 12-20 표본에서는 커밋 메시지의 82%가 license/licence를 포함하는 채택 커밋(예: `chore: adopt MITNC-1.0 license`)이었다.
- 코드 검색의 LICENSE 파일 수는 일주일 내내 커밋 기준 레포 수의 22~26%에 머문다. 인덱싱 지연만으로는 설명되지 않으며,
  코드 검색이 일부 레포만 색인하거나 개수가 근사값인 영향으로 보인다(원인은 확인하지 않음).
- 연간 통계의 2026년 `other` 급증(약 158만 개)은 MITNC(수만 개)로는 설명되지 않는다.

### 정기 수집 (GitHub Actions)

[`.github/workflows/mitnc-snapshot.yml`](.github/workflows/mitnc-snapshot.yml)이 **3시간마다**(UTC 0·3·6…시 17분) `mitnc.py`를 실행해 다음을 갱신하고 커밋한다.
Actions 탭에서 수동 실행(workflow_dispatch)도 된다.

- 스냅샷: `data/mitnc_snapshots.csv`에 한 줄 추가 → `charts/05_mitnc_snapshots.png`
- 레포 타임라인: 지난 수집 시각 24시간 전부터 새 커밋을 받아 `data/mitnc_repos.csv`에 합침 → `charts/04_mitnc_adoption.png`
  (어디까지 받았는지는 `data/mitnc_timeline_state.json`에 기록. 한 번에 약 5~10분)

![MITNC snapshots](charts/05_mitnc_snapshots.png)

- 코드 검색(`code_license`, `code_any`)이 HTTP 429로 거부되면 3번만 시도하고 해당 칸을 비워 둔 채 나머지 지표를 기록한다.
- 코드 검색까지 받으려면 저장소 **Settings → Secrets and variables → Actions**에 `SEARCH_TOKEN`을 추가한다.
  Fine-grained 개인 토큰, Repository access는 "Public repositories (read-only)"면 충분하다.
- GitHub의 예약 실행은 기본 브랜치에서만 돌고, 부하에 따라 몇 분~수십 분 늦을 수 있다.
- 공개 저장소이므로 GitHub 호스팅 러너 사용 시간은 과금되지 않는다.

## 실행

```bash
pip install -r requirements.txt
gh auth login                 # 또는 GH_TOKEN 환경변수
python collect.py             # 2008~올해 연 단위 수집 (약 360회 호출, 20~30분)
python plot.py                # charts/*.png, data/license_share_yearly.csv 생성
python mitnc.py               # MITNC 스냅샷 + 레포 타임라인 증분 수집
python mitnc.py --timeline-only --full   # 타임라인을 12-18부터 처음부터 다시 수집 (약 1~2시간)
python plot_mitnc.py          # charts/04_mitnc_adoption.png, charts/05_mitnc_snapshots.png
```

`collect.py`는 이미 받은 (연도, 라이선스) 조합을 건너뛰므로, 중단돼도 다시 실행하면 이어서 수집한다.
`mitnc.py`도 하루 단위로 중간 저장하므로, 중단되면 `python mitnc.py --timeline-only`로 이어서 받는다.

| 파일 | 내용 |
|---|---|
| `collect.py` | 연도 × 라이선스별 개수 수집 (`--start`, `--end`, `--min-stars`, `--out`) |
| `plot.py` | 차트 3종과 요약 CSV 생성 |
| `data/license_counts_yearly.csv` | 원자료 (long 형식) |
| `data/license_share_yearly.csv` | 연도별 전체/라이선스 보유 수, 비율, 라이선스별 점유율 |
| `mitnc.py` / `plot_mitnc.py` | MITNC 확산 수집 / 차트 |
| `data/mitnc_snapshots.csv` | MITNC 지표 스냅샷 (실행할 때마다 한 줄 추가) |
| `data/mitnc_repos.csv` | MITNC를 언급한 레포와 첫 언급 시각 (`first_seen_at`, `repo`, `fork`) |
| `data/mitnc_timeline_state.json` | 레포 타임라인을 어디까지 받았는지 |
| `.github/workflows/mitnc-snapshot.yml` | 3시간마다 스냅샷·타임라인 수집과 차트 갱신 후 커밋 |
| `docs/licenses.md` | 라이선스별 차이 요약 |
| `charts/` | 시각화 결과 |
