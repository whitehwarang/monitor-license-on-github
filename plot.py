"""collect.py가 만든 CSV로 연도별 라이선스 분포 차트와 요약표를 만든다.

  python plot.py                                   # data/license_counts_yearly.csv -> charts/*.png
  python plot.py --csv data/... --suffix _stars10  # 다른 수집본
"""
import argparse
import datetime as dt
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter, PercentFormatter
import pandas as pd

# 한글 폰트가 있으면 사용
for name in ["NanumGothic", "NanumBarunGothic", "Noto Sans CJK KR", "Malgun Gothic", "AppleGothic"]:
    if any(f.name == name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name
        break
plt.rcParams["axes.unicode_minus"] = False

# 기본 카테고리 팔레트(라이트 모드, 고정 순서)
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
GRAY = "#9c9c9c"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
TOP_N = 6  # 개별 표시할 라이선스 수 (나머지는 '그 외'로 합침)

LABEL = {
    "mit": "MIT", "apache-2.0": "Apache-2.0", "gpl-3.0": "GPL-3.0", "gpl-2.0": "GPL-2.0",
    "agpl-3.0": "AGPL-3.0", "lgpl-3.0": "LGPL-3.0", "lgpl-2.1": "LGPL-2.1",
    "bsd-3-clause": "BSD-3-Clause", "bsd-2-clause": "BSD-2-Clause", "mpl-2.0": "MPL-2.0",
    "isc": "ISC", "unlicense": "Unlicense", "cc0-1.0": "CC0-1.0", "cc-by-4.0": "CC-BY-4.0",
    "epl-2.0": "EPL-2.0", "bsl-1.0": "BSL-1.0", "wtfpl": "WTFPL", "other": "other(미판별)",
}
REST = "그 외"


def style(ax):
    for s in ["top", "right", "left"]:
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=TEXT2, length=0)


def title(ax, main, sub):
    ax.set_title(main, loc="left", fontsize=14, color=TEXT, fontweight=600, pad=26)
    ax.text(0, 1.035, sub, transform=ax.transAxes, fontsize=10, color=TEXT2)


def spread(ys, min_gap):
    """끝점 라벨이 겹치지 않도록 y 위치를 벌린다."""
    order = sorted(range(len(ys)), key=lambda i: ys[i])
    out = list(ys)
    for k in range(1, len(order)):
        a, b = order[k - 1], order[k]
        if out[b] - out[a] < min_gap:
            out[b] = out[a] + min_gap
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="data/license_counts_yearly.csv")
    ap.add_argument("--suffix", default="")
    ap.add_argument("--outdir", default="charts")
    args = ap.parse_args()
    os.makedirs(args.outdir, exist_ok=True)

    raw = pd.read_csv(args.csv)
    if raw["incomplete"].astype(str).str.lower().eq("true").any():
        print("경고: incomplete_results=True 인 행이 있습니다.")
    wide = raw.pivot_table(index="period", columns="license", values="count", aggfunc="last").sort_index()
    total = wide.pop("__all__")
    licensed = wide.sum(axis=1)
    years = wide.index.tolist()

    last_year = max(years)
    collected = pd.to_datetime(raw["collected_at"]).max().date()
    partial = collected.year == last_year and collected < dt.date(last_year, 12, 31)
    note = f"* {last_year}년은 {collected:%m/%d} 기준 부분 집계" if partial else ""
    xlabels = [str(y) + ("*" if partial and y == last_year else "") for y in years]
    src = "출처: GitHub Search API (포크 제외, 현재 남아 있는 공개 레포의 현재 라이선스 기준)"

    # ---- 표: 라이선스 보유 레포 중 점유율 ----
    share = wide.div(licensed, axis=0)
    # 전 기간 중 최고 점유율 기준 상위 N개 (과거에 컸던 라이선스도 보이도록)
    top = share.max().sort_values(ascending=False).index[:TOP_N].tolist()
    grouped = share[top].copy()
    grouped[REST] = share.drop(columns=top).sum(axis=1)

    summary = pd.DataFrame({"total_repos": total, "licensed_repos": licensed,
                            "licensed_ratio": (licensed / total).round(4)})
    summary = summary.join((share.round(4)).add_prefix("share_"))
    summary.to_csv(f"data/license_share_yearly{args.suffix}.csv")

    # ---- 차트 1: 신규 레포 수 (라이선스 유/무) ----
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=150)
    style(ax)
    x = range(len(years))
    ax.bar(x, licensed / 1e6, color=SERIES[0], width=0.72, label="라이선스 있음",
           edgecolor="white", linewidth=1)
    ax.bar(x, (total - licensed) / 1e6, bottom=licensed / 1e6, color="#b6d5f8", width=0.72,
           label="라이선스 없음", edgecolor="white", linewidth=1)
    ax.set_xticks(list(x), xlabels, fontsize=9)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}M"))
    title(ax, "연도별 신규 공개 레포지토리 수", "생성 연도 기준, 백만 개")
    ax.legend(frameon=False, loc="upper left", fontsize=10, labelcolor=TEXT)
    i = len(years) - 1
    ax.annotate(f"{total.iloc[-1] / 1e6:,.1f}M", (i, total.iloc[-1] / 1e6), xytext=(0, 4),
                textcoords="offset points", ha="center", fontsize=9, color=TEXT)
    fig.text(0.01, 0.01, f"{src}  {note}", fontsize=8, color=TEXT2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(f"{args.outdir}/01_new_repos{args.suffix}.png")
    plt.close(fig)

    # ---- 차트 2: 라이선스 보유 비율 ----
    ratio = licensed / total
    fig, ax = plt.subplots(figsize=(10, 4.6), dpi=150)
    style(ax)
    ax.plot(years, ratio, color=SERIES[0], linewidth=2, marker="o", markersize=5)
    for y in [years[0], years[int(ratio.values.argmax())], years[-1]]:
        ax.annotate(f"{ratio[y]:.1%}", (y, ratio[y]), xytext=(0, 8), textcoords="offset points",
                    ha="center", fontsize=9, color=TEXT)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.set_ylim(0, max(ratio) * 1.25)
    ax.set_xticks(years, xlabels, fontsize=9)
    title(ax, "신규 레포 중 라이선스가 있는 비율", "생성 연도별, GitHub이 인식한 라이선스 파일 보유 기준")
    fig.text(0.01, 0.01, f"{src}  {note}", fontsize=8, color=TEXT2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(f"{args.outdir}/02_licensed_ratio{args.suffix}.png")
    plt.close(fig)

    # ---- 차트 3: 라이선스 점유율 추이 (라이선스 보유 레포 = 100%) ----
    fig, ax = plt.subplots(figsize=(10, 5.8), dpi=150)
    style(ax)
    cols = top + [REST]
    colors = {c: SERIES[k] for k, c in enumerate(top)}
    colors[REST] = GRAY
    for c in cols:
        ax.plot(years, grouped[c], color=colors[c], linewidth=2,
                linestyle="--" if c == REST else "-", label=LABEL.get(c, c))
    ymax = grouped.max().max() * 1.08
    ax.set_ylim(0, ymax)
    ends = spread([grouped[c].iloc[-1] for c in cols], ymax * 0.045)
    for c, yl in zip(cols, ends):
        ax.annotate(f"{LABEL.get(c, c)} {grouped[c].iloc[-1]:.0%}", (years[-1], grouped[c].iloc[-1]),
                    xytext=(years[-1] + 0.35, yl), textcoords="data", va="center", fontsize=9,
                    color=TEXT, arrowprops=dict(arrowstyle="-", color=GRID, lw=0.8))
    ax.set_xlim(years[0] - 0.3, years[-1] + 3.2)
    ax.spines["bottom"].set_bounds(years[0], years[-1])
    ax.set_xticks(years, xlabels, fontsize=9)
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    title(ax, "라이선스별 점유율 추이", "라이선스가 있는 신규 레포 = 100%, 생성 연도별")
    ax.legend(frameon=False, loc="upper center", ncol=len(cols), fontsize=9,
              bbox_to_anchor=(0.42, 1.0), labelcolor=TEXT, handlelength=1.6)
    fig.text(0.01, 0.01, f"{src}  {note}", fontsize=8, color=TEXT2)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(f"{args.outdir}/03_license_share{args.suffix}.png")
    plt.close(fig)

    pd.set_option("display.width", 200)
    print(summary[["total_repos", "licensed_repos", "licensed_ratio"]].to_string())
    print((grouped * 100).round(1).rename(columns=LABEL).to_string())


if __name__ == "__main__":
    main()
