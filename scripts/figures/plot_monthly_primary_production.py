from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


# ============================================================
# 1. ファイルパスの設定
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    ROOT
    / "data"
    / "kasumigaura_food_respawn_curve_candidate.xlsx"
)

OUTPUT_DIR = ROOT / "results" / "thesis_figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# 2. 観測データの読み込み
# ============================================================

df = pd.read_excel(
    INPUT_FILE,
    sheet_name="Source_Sta9_2010_2023",
)

df["date"] = pd.to_datetime(df["date"])

df = df[
    (df["date"].dt.year >= 2010)
    & (df["date"].dt.year <= 2023)
    & (df["Sta"] == 9)
].copy()

df["month"] = df["date"].dt.month


# ============================================================
# 3. 月ごとのデータの整理
# ============================================================

months = np.arange(1, 13)

monthly_data = [
    df.loc[df["month"] == m, "PZD"]
    .dropna()
    .to_numpy()
    for m in months
]

monthly_medians = [
    np.median(values)
    for values in monthly_data
]

print("Total observations:", len(df))

for m, values in zip(months, monthly_data):
    print(
        f"Month {m:2d}: "
        f"n={len(values):2d}, "
        f"median={np.median(values):.4f}"
    )


# ============================================================
# 4. グラフの基本設定
# ============================================================

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 12,
    "axes.labelsize": 13,
    "xtick.labelsize": 11,
    "ytick.labelsize": 11,
    "legend.fontsize": 10,
})

fig, ax = plt.subplots(figsize=(10, 5.5))


# ============================================================
# 5. 箱ひげ図
# ============================================================

ax.boxplot(
    monthly_data,
    positions=months,
    widths=0.5,
    patch_artist=True,
    showfliers=False,
    whis=1.5,
    boxprops={
        "facecolor": "#DCE8F3",
        "edgecolor": "#52789E",
        "linewidth": 1.2,
    },
    medianprops={
        "color": "#345678",
        "linewidth": 1.7,
    },
    whiskerprops={
        "color": "#52789E",
        "linewidth": 1.1,
    },
    capprops={
        "color": "#52789E",
        "linewidth": 1.1,
    },
)


# ============================================================
# 6. 実際の観測値を散布点として表示
# ============================================================

rng = np.random.default_rng(42)

for month, values in zip(months, monthly_data):

    # 点の重なりを軽減するため、横方向に少しずらす
    jitter = rng.uniform(
        -0.14,
        0.14,
        size=len(values),
    )

    ax.scatter(
        month + jitter,
        values,
        s=20,
        color="#555555",
        alpha=0.6,
        zorder=3,
        label=(
            "Observed values"
            if month == 1
            else None
        ),
    )


# ============================================================
# 7. 月別中央値の折れ線
# ============================================================

ax.plot(
    months,
    monthly_medians,
    color="#C45A32",
    marker="o",
    markersize=5,
    linewidth=2.0,
    label="Monthly median",
    zorder=4,
)


# ============================================================
# 8. 軸・凡例の設定
# ============================================================

ax.set_xlabel("Month")

ax.set_ylabel(
    r"Primary production (gC m$^{-2}$ day$^{-1}$)"
)

ax.set_xticks(months)

ax.set_xticklabels([
    "Jan", "Feb", "Mar", "Apr",
    "May", "Jun", "Jul", "Aug",
    "Sep", "Oct", "Nov", "Dec",
])

ax.set_xlim(0.5, 12.5)
ax.set_ylim(bottom=0)

ax.grid(
    axis="y",
    linestyle="--",
    alpha=0.3,
)

ax.set_axisbelow(True)

ax.legend(
    loc="upper left",
    frameon=False,
)

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

fig.tight_layout()


# ============================================================
# 9. 画像の保存
# ============================================================

png_path = (
    OUTPUT_DIR
    / "monthly_primary_production.png"
)

pdf_path = (
    OUTPUT_DIR
    / "monthly_primary_production.pdf"
)

fig.savefig(
    png_path,
    dpi=300,
    bbox_inches="tight",
)

fig.savefig(
    pdf_path,
    bbox_inches="tight",
)

print(f"\nSaved: {png_path}")
print(f"Saved: {pdf_path}")

plt.show()