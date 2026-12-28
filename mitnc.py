"""MITNC-1.0("MIT + NO CLAUDE") 확산 추이 수집.

MITNC는 GitHub이 인식하는 라이선스가 아니므로(검색에서 license:other / NOASSERTION으로 잡힘)
license: 검색으로는 셀 수 없다. 대신 다음 세 가지를 쓴다.

1) 스냅샷 (실행할 때마다 data/mitnc_snapshots.csv에 한 줄 추가 -> 정기 실행하면 시계열)
   - code_license : 코드 검색 '"MITNC-1.0" filename:LICENSE'  (LICENSE류 파일 수)
   - code_any     : 코드 검색 'MITNC-1.0'                       (파일 어디서든 언급)
   - repo_mention : 레포 검색 'mitnc in:name,description,readme' (레포 수)
   - commits      : 커밋 검색 'MITNC'                            (커밋 메시지 언급 수)
2) 레포 타임라인 (data/mitnc_repos.csv)
   - 커밋 메시지에 'MITNC'가 들어간 커밋을 모두 받아 레포별 '처음 등장 시각'(first_seen_at)을 구한다.
   - 과거로 거슬러 올라갈 수 있는 유일한 지표 (레포가 언제 MITNC로 바꿨는지 근사).
   - 기본은 증분 수집: 지난 수집 시각에서 OVERLAP_HOURS만큼 앞에서부터 다시 받아 합친다
     (검색 인덱싱이 늦게 반영되는 커밋 대비). --full 이면 --since부터 전부 다시 받는다.
   - 하루 구간마다 저장하므로, --full이 중간에 끊기면 '--since <state의 collected_until>'로 이어 받는다
     (--since가 '지난 수집 시각 - 48시간'보다 늦으면 --since부터 시작).
   - 검색 결과는 질의당 1000건까지만 받을 수 있으므로, 1000건이 넘는 구간은 반으로 나눠 다시 질의한다.

한계: 검색 인덱스는 기본 브랜치만 대상이고, 커밋 메시지에 MITNC를 쓰지 않고 라이선스를 바꾼 레포는
타임라인에서 빠진다. committer-date가 겹침 구간보다 과거로 찍힌 채 늦게 인덱싱된 커밋은 증분 수집에서
빠질 수 있다(--full로 보정). 코드 검색 개수는 근사값이다.
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import subprocess
import sys
import time

SNAP = "data/mitnc_snapshots.csv"
REPOS = "data/mitnc_repos.csv"
STATE = "data/mitnc_timeline_state.json"
OVERLAP_HOURS = 24
FMT = "%Y-%m-%dT%H:%M:%SZ"


def retry_after(msg: str):
    """'try again in 13.4s' / '700ms' 형태의 대기 시간을 초로 읽는다."""
    m = re.search(r"try again in ([\d.]+)(ms|s)", msg)
    if not m:
        return None
    v = float(m.group(1))
    return v / 1000 if m.group(2) == "ms" else v


def gh(path, params, retries=6):
    args = ["gh", "api", "-X", "GET", path]
    for k, v in params.items():
        args += ["-f", f"{k}={v}"]
    delay = 30
    for i in range(retries):
        p = subprocess.run(args, capture_output=True, text=True)
        if p.returncode == 0:
            return json.loads(p.stdout)
        if i == retries - 1:
            break
        err = (p.stderr or p.stdout).strip().replace("\n", " ")
        ra = retry_after(err)
        wait = ra + 2 if ra is not None else delay  # 서버가 알려준 대기 시간이 있으면 그만큼만
        print(f"  ! {path} 실패({i + 1}/{retries}): {err[:160]} -> {wait:.0f}s", file=sys.stderr)
        time.sleep(wait)
        delay = min(delay * 2, 300)
    raise RuntimeError(path)


def count(path, q, retries=6):
    d = gh(path, {"q": q, "per_page": 1}, retries)
    return d["total_count"], d.get("incomplete_results", False)


def snapshot(code_retries=6):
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
            row[key], _ = count(path, q, code_retries if path == "search/code" else 6)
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


def load_repos():
    if not os.path.exists(REPOS):
        return {}
    with open(REPOS, newline="") as f:
        return {r["repo"]: r for r in csv.DictReader(f)}


def save_repos(repos):
    with open(REPOS, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["first_seen_at", "repo", "fork"])
        w.writeheader()
        for r in sorted(repos.values(), key=lambda r: (r["first_seen_at"], r["repo"])):
            w.writerow({k: r[k] for k in ("first_seen_at", "repo", "fork")})


def to_utc(s: str) -> str:
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(dt.timezone.utc).strftime(FMT)


def fetch_range(t0: dt.datetime, t1: dt.datetime, repos: dict, stats: dict):
    """[t0, t1) 구간의 MITNC 커밋을 받아 repos에 레포별 최초 시각으로 합친다."""
    rng = f"{t0:{FMT}}..{(t1 - dt.timedelta(seconds=1)):{FMT}}"
    q = f"MITNC committer-date:{rng}"
    page, got = 1, 0
    while True:
        d = gh("search/commits", {"q": q, "per_page": 100, "page": page,
                                  "sort": "committer-date", "order": "asc"})
        total = d["total_count"]
        time.sleep(2.2)
        if page == 1 and total > 1000 and t1 - t0 > dt.timedelta(minutes=2):
            # 구간당 약 800건이 되도록 한 번에 나눈다 (반씩 나누면 헛질의가 많아짐)
            n = -(-total // 800)
            step = (t1 - t0) / n
            cuts = [t0 + step * i for i in range(n)] + [t1]
            cuts = [c.replace(microsecond=0) for c in cuts]
            for a, b in zip(cuts, cuts[1:]):
                if b > a:
                    fetch_range(a, b, repos, stats)
            return
        for it in d["items"]:
            name = it["repository"]["full_name"]
            t = to_utc(it["commit"]["committer"]["date"])
            stats["commits"] += 1
            old = repos.get(name)
            if old is None:
                stats["new_repos"] += 1
            if old is None or t < old["first_seen_at"]:
                repos[name] = {"first_seen_at": t, "repo": name, "fork": it["repository"]["fork"]}
        got += len(d["items"])
        if got >= min(total, 1000) or not d["items"]:
            break
        page += 1
    print(f"{rng}: {total:>5}{'  (1000건 초과: 일부 누락)' if total > 1000 else ''}")


def timeline(since: str, full: bool):
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    repos = {} if full else load_repos()
    start = dt.datetime.fromisoformat(since).replace(tzinfo=dt.timezone.utc)
    if not full and os.path.exists(STATE):
        last = dt.datetime.fromisoformat(json.load(open(STATE))["collected_until"])
        start = max(start, last - dt.timedelta(hours=OVERLAP_HOURS))
    print(f"타임라인 수집: {start:{FMT}} ~ {now:{FMT}} ({'전체' if full else '증분'}, 기존 레포 {len(repos):,}개)")
    stats = {"commits": 0, "new_repos": 0}
    t = start
    os.makedirs("data", exist_ok=True)
    while t < now:  # 하루 단위로 질의하고, 1000건이 넘으면 fetch_range가 쪼갠다
        e = min(t + dt.timedelta(days=1), now)
        fetch_range(t, e, repos, stats)
        t = e
        # 구간마다 저장: 중간에 끊겨도 '--since <collected_until>'로 이어서 받을 수 있다
        save_repos(repos)
        with open(STATE, "w") as f:
            json.dump({"collected_until": t.isoformat(), "since": since}, f, indent=2)
            f.write("\n")
    print(f"커밋 {stats['commits']:,}건 확인, 새 레포 {stats['new_repos']:,}개 -> 누적 {len(repos):,}개 ({REPOS})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--snapshot-only", action="store_true")
    ap.add_argument("--code-retries", type=int, default=6,
                    help="코드 검색 시도 횟수. 기본 GITHUB_TOKEN처럼 코드 검색이 계속 429로 막히는 환경에서는 줄인다")
    ap.add_argument("--timeline-only", action="store_true", help="스냅샷 없이 레포 타임라인만")
    ap.add_argument("--full", action="store_true", help="타임라인을 --since부터 전부 다시 수집")
    ap.add_argument("--since", default="2026-12-18T00:00:00", help="타임라인 시작(UTC)")
    a = ap.parse_args()
    if not a.timeline_only:
        snapshot(a.code_retries)
    if not a.snapshot_only:
        timeline(a.since, a.full)
