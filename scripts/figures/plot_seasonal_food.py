from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]

# CSVファイルの読み込み
csv_path = (
    ROOT / "data"
    / "kasumigaura_sta9_food_respawn_365_mean002.csv"
)

df = pd.read_csv(csv_path)
df = df.sort_values("day_of_year")

days = df["day_of_year"]
rates = df["food_respawn_rate"]

# 一定供給条件の餌再生成率
constant_rate = 0.02

# グラフの作成
fig, ax = plt.subplots(figsize=(9, 4.5))

# 季節変動条件
ax.plot(
    days,
    rates,
    linewidth=2,
    label="Seasonal supply"
)

# 一定供給条件
ax.axhline(
    y=constant_rate,
    color="black",
    linestyle="--",
    linewidth=1.5,
    label="Constant supply"
)

# 横軸を月単位で表示
month_starts = [
    1, 32, 60, 91, 121, 152,
    182, 213, 244, 274, 305, 335
]

month_labels = [
    "Jan", "Feb", "Mar", "Apr",
    "May", "Jun", "Jul", "Aug",
    "Sep", "Oct", "Nov", "Dec"
]

ax.set_xticks(month_starts)
ax.set_xticklabels(month_labels)
ax.set_xlim(1, 365)
ax.set_ylim(bottom=0)

# 軸ラベル
ax.set_xlabel("Month", fontsize=12)
ax.set_ylabel("Food respawn rate", fontsize=12)

# 凡例・目盛り・グリッド
ax.legend(fontsize=11)
ax.tick_params(axis="both", labelsize=11)
ax.grid(True, linestyle=":", alpha=0.4)

fig.tight_layout()

# 保存先
output_dir = ROOT / "results" / "thesis_figures"
output_dir.mkdir(parents=True, exist_ok=True)

# PNGとPDFの両方を保存
fig.savefig(
    output_dir / "seasonal_food_respawn.png",
    dpi=300,
    bbox_inches="tight"
)

fig.savefig(
    output_dir / "seasonal_food_respawn.pdf",
    bbox_inches="tight"
)

plt.close(fig)

# データの確認
print(f"Number of days: {len(df)}")
print(f"Mean rate: {rates.mean():.8f}")
print(f"Minimum rate: {rates.min():.8f}")
print(f"Maximum rate: {rates.max():.8f}")
print(f"Saved to: {output_dir}")