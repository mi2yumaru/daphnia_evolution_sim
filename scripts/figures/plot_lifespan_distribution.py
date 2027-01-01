from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]

# 設定ファイルの読み込み
with (ROOT / "configs/default.yaml").open(
    encoding="utf-8"
) as f:
    config = yaml.safe_load(f)

org_config = config["organism"]

# 寿命上限の分布に関する設定
mu = org_config["lifespan_mean"]
sigma = org_config["lifespan_std"]
lower = org_config["lifespan_min"]
upper = org_config["lifespan_max"]

# 横軸の範囲
x = np.linspace(
    mu - 4 * sigma,
    mu + 4 * sigma,
    2001
)

# 切断前の正規分布の確率密度
pdf = (
    1 / (sigma * np.sqrt(2 * np.pi))
    * np.exp(-0.5 * ((x - mu) / sigma) ** 2)
)

# 採用範囲と棄却範囲
accepted = (x >= lower) & (x <= upper)
rejected = ~accepted

# グラフの作成
fig, ax = plt.subplots(figsize=(8, 4.5))

# 採用する範囲
ax.fill_between(
    x, pdf,
    where=accepted,
    interpolate=True,
    color="steelblue",
    alpha=0.35,
    label="Accepted range"
)

# 棄却する範囲
ax.fill_between(
    x, pdf,
    where=rejected,
    interpolate=True,
    color="gray",
    alpha=0.2,
    hatch="//",
    label="Rejected range"
)

# 切断前の正規分布
ax.plot(
    x, pdf,
    color="steelblue",
    linewidth=2,
    label="Normal distribution"
)

# 寿命上限の下限・上限
ax.axvline(
    lower,
    color="darkorange",
    linestyle="--",
    linewidth=1.5
)

ax.axvline(
    upper,
    color="darkorange",
    linestyle="--",
    linewidth=1.5
)

# 平均値
ax.axvline(
    mu,
    color="gray",
    linestyle=":",
    linewidth=1.2
)

# 平均・標準偏差の表示
ax.text(
    0.03, 0.95,
    rf"$\mu = {mu},\ \sigma = {sigma}$",
    transform=ax.transAxes,
    fontsize=12,
    verticalalignment="top"
)

# 軸ラベル
ax.set_xlabel("Lifespan limit (steps)", fontsize=12)
ax.set_ylabel("Probability density", fontsize=12)

# 軸の表示範囲
ax.set_xlim(mu - 4 * sigma, mu + 4 * sigma)
ax.set_ylim(bottom=0)

ax.set_xticks(np.arange(
    mu - 4 * sigma,
    mu + 4 * sigma + 1,
    sigma
))

# 凡例・目盛り・グリッド
ax.legend(fontsize=10, loc="upper right")
ax.tick_params(axis="both", labelsize=11)
ax.grid(True, linestyle=":", alpha=0.3)

fig.tight_layout()

# 保存先
output_dir = ROOT / "results" / "thesis_figures"
output_dir.mkdir(parents=True, exist_ok=True)

# PNG形式
fig.savefig(
    output_dir / "lifespan_distribution.png",
    dpi=300,
    bbox_inches="tight"
)

# PDF形式
fig.savefig(
    output_dir / "lifespan_distribution.pdf",
    bbox_inches="tight"
)

plt.close(fig)

# 設定値の確認
print(f"Mean: {mu}")
print(f"Standard deviation: {sigma}")
print(f"Accepted range: {lower} - {upper}")
print(f"Saved to: {output_dir}")