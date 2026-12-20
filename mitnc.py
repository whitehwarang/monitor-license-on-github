"""MITNC-1.0("MIT + NO CLAUDE") 확산 추이 수집.

MITNC는 GitHub이 인식하는 라이선스가 아니므로(검색에서 license:other / NOASSERTION으로 잡힘)
license: 검색으로는 셀 수 없다. 대신 다음 세 가지를 쓴다.

1) 스냅샷 (실행할 때마다 data/mitnc_snapshots.csv에 한 줄 추가 -> 정기 실행하면 시계열)
   - code_license : 코드 검색 '"MITNC-1.0" filename:LICENSE'  (LICENSE류 파일 수)
   - code_any     : 코드 검색 'MITNC-1.0'                       (파일 어디서든 언급)
   - repo_mention : 레포 검색 'mitnc in:name,description,readme' (레포 수)
   - commits      : 커밋 검색 'MITNC'                            (커밋 메시지 언급 수)
2) 커밋 타임라인 (data/mitnc_commits.csv)
   - 커밋 메시지에 'MITNC'가 들어간 커밋을 1시간 단위로 모두 받아 레포별 '처음 등장 시각'을 구한다.
   - 과거로 거슬러 올라갈 수 있는 유일한 지표 (레포가 언제 MITNC로 바꿨는지 근사).

한계: 검색 인덱스는 기본 브랜치만 대상이고, 커밋 메시지에 MITNC를 쓰지 않고 라이선스를 바꾼 레포는
커밋 타임라인에서 빠진다. 코드 검색 개수는 근사값이다.
"""
import argparse
import csv
import datetime as dt
import json
import os
import subprocess
import sys
import time

SNAP = "data/mitnc_snapshots.csv"
COMMITS = "data/mitnc_commits.csv"


def gh(path, params, retries=6):
    args = ["gh", "api", "-X", "GET", path]
    for k, v in params.items():
        args += ["-f", f"{k}={v}"]
    delay = 30
    for i in range(retries):
        p = subprocess.run(args, capture_output=True, text=True)
        if p.returncode == 0:
            return json.loads(p.stdout)
        print(f"  ! {path} 실패({i + 1}): {(p.stderr or p.stdout)[:160]} -> {delay}s", file=sys.stderr)
        time.sleep(delay)
        delay = min(delay * 2, 300)
    raise RuntimeError(path)


def count(path, q):
    d = gh(path, {"q": q, "per_page": 1})
    return d["total_count"], d.get("incomplete_results", False)


def snapshot():
    now = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    row = {"collected_at": now}
    specs = [
        ("code_license", "search/code", '"MITNC-1.0" filename:LICENSE', 7),
        ("code_any", "search/code", "MITNC-1.0", 7),
        ("repo_mention", "search/repositories", "mitnc in:name,description,readme", 2.2),
        ("commits", "search/commits", "MITNC", 2.2),
    ]
    for key, path, q, wait in specs:
        try:
            row[key], _ = count(path, q)
            print(f"{key:>13}: {row[key]:,}")
        except RuntimeError:  # 한 지표가 실패해도 나머지는 기록
            row[key] = ""
            print(f"{key:>13}: 실패", file=sys.stderr)
        time.sleep(wait)
    if all(row[k] == "" for k, *_ in specs):
        sys.exit("모든 지표 수집 실패")
    new = not os.path.exists(SNAP)
    with open(SNAP, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)


def commits(since: str, until: dt.datetime):
    """since(UTC)부터 until까지 1시간 단위로 MITNC 커밋을 모두 받는다 (버킷당 1000건 이하 가정)."""
    t = dt.datetime.fromisoformat(since).replace(tzinfo=dt.timezone.utc)
    rows = {}
    while t < until:
        e = t + dt.timedelta(hours=1)
        rng = f"{t:%Y-%m-%dT%H:%M:%SZ}..{(e - dt.timedelta(seconds=1)):%Y-%m-%dT%H:%M:%SZ}"
        page, got, total = 1, 0, None
        while True:
            d = gh("search/commits", {"q": f"MITNC committer-date:{rng}", "per_page": 100,
                                      "page": page, "sort": "committer-date", "order": "asc"})
            total = d["total_count"]
            for it in d["items"]:
                r = it["repository"]
                rows[it["sha"] + r["full_name"]] = {
                    "committed_at": it["commit"]["committer"]["date"],
                    "repo": r["full_name"], "fork": r["fork"], "sha": it["sha"],
                    "message": it["commit"]["message"].splitlines()[0][:120],
                }
            got += len(d["items"])
            time.sleep(2.2)
            if got >= min(total, 1000) or not d["items"]:
                break
            page += 1
        warn = "  (1000건 초과: 일부 누락)" if total > 1000 else ""
        print(f"{rng}: {total:>5}{warn}")
        t = e
    os.makedirs("data", exist_ok=True)
    with open(COMMITS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["committed_at", "repo", "fork", "sha", "message"])
        w.writeheader()
        for r in sorted(rows.values(), key=lambda r: r["committed_at"]):
            w.writerow(r)
    print(f"커밋 {len(rows):,}건 저장 -> {COMMITS}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot-only", action="store_true")
    ap.add_argument("--since", default="2026-12-18T00:00:00", help="커밋 타임라인 시작(UTC)")
    a = ap.parse_args()
    snapshot()
    if not a.snapshot_only:
        commits(a.since, dt.datetime.now(dt.timezone.utc))
