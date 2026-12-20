"""mitnc.py 결과로 MITNC 확산 차트를 만든다 (시간 표시는 KST)."""
import matplotlib
import matplotlib.ticker
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from plot import GRID, SERIES, TEXT, TEXT2, style  # 폰트·스타일 공유

KST = "Asia/Seoul"

c = pd.read_csv("data/mitnc_commits.csv")
c["t"] = pd.to_datetime(c["committed_at"], utc=True, format="ISO8601").dt.tz_convert(KST)
c = c[~c["fork"]]  # 포크 제외
first = c.groupby("repo")["t"].min().sort_values()
hourly = first.dt.floor("h").value_counts().sort_index()
idx = pd.date_range(hourly.index.min() - pd.Timedelta(hours=3), c["t"].max().floor("h"), freq="h", tz=KST)
hourly = hourly.reindex(idx, fill_value=0)
cum = hourly.cumsum()

snaps = pd.read_csv("data/mitnc_snapshots.csv")
snap = snaps.iloc[-1]

fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 7), dpi=150, sharex=True,
                             gridspec_kw={"height_ratios": [1, 1.2], "hspace": 0.35})
for a in (a1, a2):
    style(a)
a1.bar(hourly.index, hourly.values, width=1 / 24 * 0.8, color=SERIES[0])
a1.set_title("시간당 새로 MITNC를 언급한 레포 수", loc="left", fontsize=11, color=TEXT)
a2.plot(cum.index, cum.values, color=SERIES[0], linewidth=2)
a2.annotate(f"{cum.iloc[-1]:,}개", (cum.index[-1], cum.iloc[-1]), xytext=(-4, 6),
            textcoords="offset points", ha="right", fontsize=10, color=TEXT)
a2.set_title("누적 레포 수", loc="left", fontsize=11, color=TEXT)
a2.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 6, 12, 18], tz=KST))
a2.xaxis.set_major_formatter(mdates.DateFormatter("%m/%d %H시", tz=KST))
fig.suptitle("MITNC-1.0 (MIT + NO CLAUDE) 확산 추이", x=0.075, ha="left", fontsize=14,
             fontweight=600, color=TEXT, y=0.985)
fig.text(0.075, 0.925, f"커밋 메시지에 'MITNC'가 처음 등장한 시각 기준, 포크 제외, KST · 레포 {len(first):,}개 / 계정 {first.index.str.split('/').str[0].nunique():,}개", fontsize=10, color=TEXT2)
fig.text(0.01, 0.01,
         f"출처: GitHub Search API ({snap['collected_at'][:16]} UTC 수집). "
         f"참고 스냅샷: LICENSE 파일 {snap['code_license']:,}개, 레포 언급 {snap['repo_mention']:,}개",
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

print(f"레포 {len(first):,}개 (포크 제외), 첫 등장 {first.iloc[0]}, 최근 {c['t'].max()}")
print(hourly[hourly > 0].tail(40).to_string())
