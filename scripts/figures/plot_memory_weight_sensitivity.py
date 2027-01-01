from pathlib import Path

import pandas as pd
import matplotlib.pyplot as plt


# ============================================================
# 1. ファイルパスの設定
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    ROOT
    / "data"
    / "step2_sensitivity_summary.csv"
)

OUTPUT_DIR = ROOT / "results" / "thesis_figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# 2. 実験結果の読み込み
# ============================================================

df = pd.read_csv(INPUT_FILE)

df = df.sort_values(
    ["environment", "memory_weight"]
)

print("Loaded data:")
print(
    df[
        [
            "environment",
            "memory_weight",
            "n_seeds",
        ]
    ].to_string(index=False)
)


# ============================================================
# 3. グラフの基本設定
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
    1,
    3,
    figsize=(15, 4.8),
    sharey=False,
)


# ============================================================
# 4. 環境ごとの描画設定
# ============================================================

environment_settings = {
    "patch4": {
        "label": "4-patch",
        "color": "#40834E",
        "marker": "o",
        "linestyle": "-",
    },
    "random": {
        "label": "Random",
        "color": "#397DB8",
        "marker": "s",
        "linestyle": "--",
    },
}


# ============================================================
# 5. 評価指標の設定
# ============================================================

metrics = [
    {
        "title": "(a) Feeding rate",
        "ylabel": "Mean feeding rate",
        "mean": "mean_total_eat_rate_last_year_mean",
        "std": "mean_total_eat_rate_last_year_std",
    },
    {
        "title": "(b) Movement rate",
        "ylabel": "Mean movement rate",
        "mean": "mean_move_rate_last_year_mean",
        "std": "mean_move_rate_last_year_std",
    },
    {
        "title": "(c) Feeding after movement",
        "ylabel": "Mean feeding-after-move rate",
        "mean": "mean_eat_after_move_rate_last_year_mean",
        "std": "mean_eat_after_move_rate_last_year_std",
    },
]


# ============================================================
# 6. 各グラフの描画
# ============================================================

for ax, metric in zip(axes, metrics):

    for env, style in environment_settings.items():

        subset = df[
            df["environment"] == env
        ].sort_values("memory_weight")

        ax.errorbar(
            subset["memory_weight"],
            subset[metric["mean"]],
            yerr=subset[metric["std"]],
            label=style["label"],
            color=style["color"],
            marker=style["marker"],
            linestyle=style["linestyle"],
            linewidth=1.8,
            markersize=6,
            capsize=4,
            elinewidth=1.2,
            capthick=1.2,
        )

    # 軸・タイトル
    ax.set_title(metric["title"], pad=10)

    ax.set_xlabel("Memory weight")
    ax.set_ylabel(metric["ylabel"])

    ax.set_xticks([0.0, 0.2, 0.3, 0.5])

    ax.set_xlim(-0.03, 0.53)
    if metric["title"].startswith("(c)"):
        ax.set_ylim(0, 1.0)
        ax.set_yticks([
            0.0, 0.2, 0.4, 0.6, 0.8, 1.0
        ])
    else:
        ax.set_ylim(0, 0.65)
        ax.set_yticks([
            0.0, 0.1, 0.2, 0.3,
            0.4, 0.5, 0.6
        ])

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
# 7. 共通の凡例
# ============================================================

handles, labels = (
    axes[0].get_legend_handles_labels()
)

fig.legend(
    handles,
    labels,
    loc="lower center",
    ncol=2,
    frameon=False,
    bbox_to_anchor=(0.5, 0.01),
)

fig.tight_layout(
    rect=(0, 0.09, 1, 1)
)


# ============================================================
# 8. 画像の保存
# ============================================================

png_path = (
    OUTPUT_DIR
    / "memory_weight_sensitivity.png"
)

pdf_path = (
    OUTPUT_DIR
    / "memory_weight_sensitivity.pdf"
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