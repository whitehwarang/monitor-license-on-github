"""GitHub 전체 레포지토리의 라이선스 분포를 기간(연 단위) × 라이선스별로 수집한다.

GitHub Search API(search/repositories)의 total_count만 사용한다.
  q = "license:<key> created:<start>..<end>"
라이선스 조건 없이 같은 기간의 전체 레포 수(license='__all__')도 함께 수집한다.

- 인증/요청은 `gh api`를 사용한다 (로컬 gh 로그인 또는 GH_TOKEN/GITHUB_TOKEN).
- 검색 API 제한(분당 30회)을 넘지 않도록 호출 사이에 쉰다.
- 이미 CSV에 있는 (period, license, min_stars) 조합은 건너뛰므로 중단 후 재실행하면 이어서 수집한다.

사용 예:
  python collect.py                      # 2008~올해, 기본 라이선스 목록
  python collect.py --start 2015 --end 2020
  python collect.py --min-stars 10 --out data/license_counts_yearly_stars10.csv
"""
import argparse
import csv
import datetime as dt
import json
import os
import subprocess
import sys
import time

# GitHub 라이선스 키워드(SPDX 소문자). 'other'는 GitHub이 라이선스 파일은 찾았지만 종류를 판별하지 못한 경우.
LICENSES = [
    "mit", "apache-2.0", "gpl-3.0", "gpl-2.0", "agpl-3.0", "lgpl-3.0", "lgpl-2.1",
    "bsd-3-clause", "bsd-2-clause", "mpl-2.0", "isc", "unlicense", "cc0-1.0",
    "cc-by-4.0", "epl-2.0", "bsl-1.0", "wtfpl", "other",
]
ALL = "__all__"
FIELDS = ["period", "start", "end", "license", "min_stars", "count", "incomplete", "collected_at"]
INTERVAL = 2.2  # 초. 30회/분 제한 대비 여유


def search_count(query: str, retries: int = 6) -> tuple[int, bool]:
    delay = 30
    for attempt in range(retries):
        p = subprocess.run(
            ["gh", "api", "-X", "GET", "search/repositories",
             "-f", f"q={query}", "-f", "per_page=1",
             "--jq", "{total_count, incomplete_results}"],
            capture_output=True, text=True,
        )
        if p.returncode == 0:
            d = json.loads(p.stdout)
            return d["total_count"], d["incomplete_results"]
        err = (p.stderr or p.stdout).strip()
        print(f"  ! 실패 ({attempt + 1}/{retries}): {err[:200]} -> {delay}s 대기", file=sys.stderr)
        time.sleep(delay)
        delay = min(delay * 2, 300)
    raise RuntimeError(f"검색 실패: {query}")


def load_done(path: str) -> set:
    if not os.path.exists(path):
        return set()
    with open(path, newline="") as f:
        return {(r["period"], r["license"], r["min_stars"]) for r in csv.DictReader(f)}


def main():
    this_year = dt.date.today().year
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=2008)
    ap.add_argument("--end", type=int, default=this_year)
    ap.add_argument("--min-stars", type=int, default=0)
    ap.add_argument("--out", default="data/license_counts_yearly.csv")
    args = ap.parse_args()

    done = load_done(args.out)
    new_file = not os.path.exists(args.out)
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    stars = str(args.min_stars)

    with open(args.out, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        if new_file:
            w.writeheader()
        for year in range(args.start, args.end + 1):
            start, end = f"{year}-01-01", f"{year}-12-31"
            for lic in [ALL] + LICENSES:
                if (str(year), lic, stars) in done:
                    continue
                q = f"created:{start}..{end}"
                if lic != ALL:
                    q = f"license:{lic} " + q
                if args.min_stars > 0:
                    q += f" stars:>={args.min_stars}"
                count, incomplete = search_count(q)
                w.writerow({
                    "period": year, "start": start, "end": end, "license": lic,
                    "min_stars": stars, "count": count, "incomplete": incomplete,
                    "collected_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                })
                f.flush()
                print(f"{year} {lic:>13}: {count:>12,}{'  (incomplete)' if incomplete else ''}")
                time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
