"""mitnc.py 결과로 MITNC 확산 차트를 만든다 (시간 표시는 KST)."""
import matplotlib
import matplotlib.ticker
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from plot import GRID, SERIES, TEXT, TEXT2, style  # 폰트·스타일 공유

KST = "Asia/Seoul"

import json

repos = pd.read_csv("data/mitnc_repos.csv")
repos = repos[~repos["fork"].astype(str).str.lower().eq("true")]  # 포크 제외
first = pd.to_datetime(repos["first_seen_at"], utc=True).dt.tz_convert(KST)
first.index = repos["repo"].values
first = first.sort_values()
until = pd.Timestamp(json.load(open("data/mitnc_timeline_state.json"))["collected_until"]).tz_convert(KST)
owners = pd.Series(first.index).str.split("/").str[0].nunique()

# 누적 곡선은 1시간 해상도, 막대는 기간이 3일을 넘으면 일 단위(KST)
hourly = first.dt.floor("h").value_counts().sort_index()
hidx = pd.date_range(hourly.index.min() - pd.Timedelta(hours=3), until.floor("h"), freq="h", tz=KST)
cum = hourly.reindex(hidx, fill_value=0).cumsum()
# 한 계정이 레포 수백 개를 일괄 변경하기도 하므로 계정 기준 누적도 함께 본다
owner_first = first.groupby(pd.Series(first.index, index=first.index).str.split("/").str[0]).min()
cum_owner = owner_first.dt.floor("h").value_counts().reindex(hidx, fill_value=0).cumsum()
daily_mode = (until - first.iloc[0]) > pd.Timedelta(days=3)
if daily_mode:
    bars = first.dt.floor("D").value_counts().sort_index()
    bars = bars.reindex(pd.date_range(bars.index.min(), until.floor("D"), freq="D", tz=KST), fill_value=0)
    width, unit = 0.8, "일"
    centers = bars.index + pd.Timedelta(hours=12)
else:
    bars = hourly.reindex(hidx, fill_value=0)
    width, unit = 1 / 24 * 0.8, "시간"
    centers = bars.index + pd.Timedelta(minutes=30)
partial = until < bars.index[-1] + (pd.Timedelta(days=1) if daily_mode else pd.Timedelta(hours=1))

snaps = pd.read_csv("data/mitnc_snapshots.csv")
snap = snaps.iloc[-1]


def num(v):
    return "-" if pd.isna(v) or v == "" else f"{int(float(v)):,}"


fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 7), dpi=150, sharex=True,
                             gridspec_kw={"height_ratios": [1, 1.2], "hspace": 0.35})
for a in (a1, a2):
    style(a)
colors = [SERIES[0]] * len(bars)
if partial:
    colors[-1] = "#9dc8f7"  # 진행 중인 마지막 구간은 옅게
a1.bar(centers, bars.values, width=width, color=colors)
if daily_mode:
    peak = bars.idxmax()
    a1.annotate(f"{bars[peak]:,}", (peak + pd.Timedelta(hours=12), bars[peak]), xytext=(0, 3),
                textcoords="offset points", ha="center", fontsize=9, color=TEXT)
    if partial:
        a1.annotate(f"{bars.iloc[-1]:,} (진행 중)", (centers[-1], bars.iloc[-1]), xytext=(0, 3),
                    textcoords="offset points", ha="center", fontsize=8, color=TEXT2)
a1.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
a1.set_title(f"{unit}별 새로 MITNC를 언급한 레포 수", loc="left", fontsize=11, color=TEXT)
for series, col, name in ((cum, SERIES[0], "레포"), (cum_owner, SERIES[1], "계정")):
    a2.plot(series.index, series.values, color=col, linewidth=2)
    a2.annotate(f"{name} {series.iloc[-1]:,}개", (series.index[-1], series.iloc[-1]), xytext=(-4, 6),
                textcoords="offset points", ha="right", fontsize=10, color=TEXT)
a2.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
a2.set_title("누적 레포·계정 수", loc="left", fontsize=11, color=TEXT)
if daily_mode:
    a2.xaxis.set_major_locator(mdates.AutoDateLocator(tz=KST, minticks=4, maxticks=12))
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d", tz=KST))
else:
    a2.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 6, 12, 18], tz=KST))
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d %H시", tz=KST))
fig.suptitle("MITNC-1.0 (MIT + NO CLAUDE) 확산 추이", x=0.075, ha="left", fontsize=14,
             fontweight=600, color=TEXT, y=0.985)
fig.text(0.075, 0.925, f"커밋 메시지에 'MITNC'가 처음 등장한 시각 기준, 포크 제외, KST · "
         f"레포 {len(first):,}개 / 계정 {owners:,}개", fontsize=10, color=TEXT2)
fig.text(0.01, 0.01,
         f"출처: GitHub Search API ({until:%Y-%m-%d %H:%M} KST까지 수집). "
         f"참고 스냅샷: LICENSE 파일 {num(snap['code_license'])}개, 레포 언급 {num(snap['repo_mention'])}개",
         fontsize=8, color=TEXT2)
fig.subplots_adjust(top=0.86, bottom=0.1, left=0.075, right=0.97)
fig.savefig("charts/04_mitnc_adoption.png")
plt.close(fig)

# ---- 스냅샷 시계열 (정기 수집이 2회 이상 쌓이면) ----
SNAP_LABEL = {"commits": "MITNC 언급 커밋", "code_license": "MITNC LICENSE 파일",
              "repo_mention": "MITNC 언급 레포"}
if len(snaps) >= 2:
    snaps["t"] = pd.to_datetime(snaps["collected_at"], utc=True).dt.tz_convert(KST)
    fig, ax = plt.subplots(figsize=(10, 5), dpi=150)
    style(ax)
    keys = list(SNAP_LABEL)
    for k, col in zip(keys, SERIES):
        s_ = pd.to_numeric(snaps[k], errors="coerce")
        ax.plot(snaps["t"], s_, color=col, linewidth=2, marker="o", markersize=4, label=SNAP_LABEL[k])
        last = s_.dropna()
        if len(last):
            ax.annotate(f"{SNAP_LABEL[k]} {int(last.iloc[-1]):,}", (snaps["t"][last.index[-1]], last.iloc[-1]),
                        xytext=(6, 0), textcoords="offset points", va="center", fontsize=9, color=TEXT)
    ax.set_ylim(bottom=0)  # 세 선 모두 끝에 이름표가 있으므로 범례는 생략
    loc = mdates.AutoDateLocator(tz=KST, maxticks=7)
    ax.xaxis.set_major_locator(loc)
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d %H:%M", tz=KST))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_xlim(right=snaps["t"].max() + (snaps["t"].max() - snaps["t"].min()) * 0.25)
    ax.set_title("MITNC 지표 스냅샷 추이", loc="left", fontsize=14, fontweight=600, color=TEXT, pad=26)
    ax.text(0, 1.035, "GitHub Actions 정기 수집, 누적 개수, KST", transform=ax.transAxes, fontsize=10, color=TEXT2)
    fig.text(0.01, 0.01, "출처: GitHub Search API. 코드 검색은 근사값이며 인덱싱 지연이 있다.", fontsize=8, color=TEXT2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig("charts/05_mitnc_snapshots.png")

print(f"레포 {len(first):,}개 / 계정 {owners:,}개 (포크 제외), 첫 등장 {first.iloc[0]}, 수집 {until}")
print(bars.tail(14).to_string())
