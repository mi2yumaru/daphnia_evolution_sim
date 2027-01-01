from pathlib import Path

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt


# ============================================================
# 1. ファイルパスの設定
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = ROOT / "data" / "grid_summary.csv"
if not INPUT_FILE.is_file():
    INPUT_FILE = ROOT / "data" / "grid_summary256.csv"

OUTPUT_DIR = ROOT / "results" / "thesis_figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# 2. CSVファイルの読み込み
# ============================================================

df = pd.read_csv(INPUT_FILE)

parameters = [
    "living_cost",
    "move_cost",
    "reproduction_threshold",
    "reproduction_cost",
]

# 実験条件の確認
assert len(df) == 256, "Expected 256 conditions"
assert df["status"].eq("complete").all()
assert df["seed"].eq(0).all()
assert df["steps_logged"].eq(3650).all()
assert not df.duplicated(parameters).any()
assert df["mean_population"].notna().all()

print("Total conditions:", len(df))


# ============================================================
# 3. 描画するパラメータの設定
# ============================================================

parameter_settings = [
    {
        "column": "living_cost",
        "title": "(a) Living cost",
        "xlabel": "Living cost",
        "format": ".2f",
    },
    {
        "column": "move_cost",
        "title": "(b) Movement cost",
        "xlabel": "Movement cost",
        "format": ".2f",
    },
    {
        "column": "reproduction_threshold",
        "title": "(c) Base reproduction threshold",
        "xlabel": "Base reproduction threshold",
        "format": ".0f",
    },
    {
        "column": "reproduction_cost",
        "title": "(d) Reproduction cost",
        "xlabel": "Reproduction cost",
        "format": ".0f",
    },
]


# ============================================================
# 4. グラフの基本設定
# ============================================================

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 12,
    "axes.labelsize": 13,
    "axes.titlesize": 13,
    "xtick.labelsize": 11,
    "ytick.labelsize": 11,
    "legend.fontsize": 11,
})

fig, axes = plt.subplots(
    2,
    2,
    figsize=(10, 8),
    sharey=True,
)


# ============================================================
# 5. 各パラメータの集計と描画
# ============================================================

for ax, setting in zip(
    axes.flat,
    parameter_settings,
):

    column = setting["column"]

    # 残り3パラメータの組合せについて集計
    summary = (
        df.groupby(column)["mean_population"]
        .agg(["mean", "std", "count"])
        .reset_index()
        .sort_values(column)
    )

    # 各水準が64条件であることを確認
    assert len(summary) == 4
    assert summary["count"].eq(64).all()

    print(f"\n{column}")
    print(summary.to_string(index=False))

    x = summary[column].to_numpy()
    y = summary["mean"].to_numpy()
    yerr = summary["std"].to_numpy()

    # 平均値と標準偏差の描画
    ax.errorbar(
        x,
        y,
        yerr=yerr,
        color="#397DB8",
        marker="o",
        linestyle="-",
        linewidth=1.8,
        markersize=6,
        capsize=4,
        elinewidth=1.2,
        capthick=1.2,
    )

    # タイトル・軸ラベル
    ax.set_title(setting["title"], pad=10)

    ax.set_xlabel(setting["xlabel"])
    ax.set_ylabel("Mean population size")

    # 横軸
    ax.set_xticks(x)

    ax.set_xticklabels([
        format(v, setting["format"])
        for v in x
    ])

    padding = (x[-1] - x[0]) * 0.08

    ax.set_xlim(
        x[0] - padding,
        x[-1] + padding,
    )

    # 縦軸の範囲を統一
    ax.set_ylim(0, 2500)

    ax.set_yticks(
        np.arange(0, 2501, 500)
    )

    ax.tick_params(labelleft=True)

    # 補助線
    ax.grid(
        axis="y",
        linestyle="--",
        alpha=0.3,
    )

    ax.set_axisbelow(True)

    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


# ============================================================
# 6. レイアウト調整
# ============================================================

fig.tight_layout(
    h_pad=2.5,
    w_pad=2.0,
)


# ============================================================
# 7. 画像の保存
# ============================================================

png_path = (
    OUTPUT_DIR
    / "grid_search_main_effects.png"
)

pdf_path = (
    OUTPUT_DIR
    / "grid_search_main_effects.pdf"
)

fig.savefig(
    png_path,
    dpi=300,
    bbox_inches="tight",
    facecolor="white",
)

fig.savefig(
    pdf_path,
    bbox_inches="tight",
    facecolor="white",
)

print(f"\nSaved: {png_path}")
print(f"Saved: {pdf_path}")

plt.show()