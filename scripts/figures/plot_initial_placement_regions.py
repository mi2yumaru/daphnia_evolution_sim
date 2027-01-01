from pathlib import Path
import sys

_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Patch

import numpy as np
import yaml

from src.environment import Environment
from src.initial_placement import (
    initial_placement_candidates,
    resolve_initial_placement_distances,
)


# ============================================================
# 1. ファイルパスの設定
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

CONFIG_FILE = ROOT / "configs" / "default.yaml"

OUTPUT_DIR = ROOT / "results" / "thesis_figures"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ============================================================
# 2. 設定ファイルの読み込み
# ============================================================

with CONFIG_FILE.open(encoding="utf-8") as f:
    config = yaml.safe_load(f)

env_config = config["environment"]
org_config = config["organism"]

width = env_config["width"]
height = env_config["height"]
periodic = env_config["periodic_boundary"]


# ============================================================
# 3. パッチ領域の生成
# ============================================================

env = Environment(
    width=width,
    height=height,
    respawn_mode="patch",
    patch_count=env_config["patch_count"],
    patch_radius=env_config["patch_radius"],
    patch_radius_mode=env_config["patch_radius_mode"],
    patch_centers_config=env_config["patch_centers"],
    periodic_boundary=periodic,
)

env._init_patch_regions()

patch_cells = set(env._get_patch_cells())

centers = env.patch_centers


# ============================================================
# 4. 近傍・遠方の距離基準の取得
# ============================================================

near_distance, far_distance = (
    resolve_initial_placement_distances(
        organism_config=org_config,
        centers=centers,
        width=width,
        height=height,
        periodic_boundary=periodic,
    )
)

print("Patch count:", len(centers))
print("Patch cells:", len(patch_cells))
print("Near maximum distance:", near_distance)
print("Far minimum distance:", far_distance)


# ============================================================
# 5. 各条件の配置可能領域を取得
# ============================================================

placement_modes = [
    "uniform",
    "inside",
    "near",
    "far",
]

placement_titles = [
    "(a) Uniform",
    "(b) Inside patch",
    "(c) Near patch",
    "(d) Far from patch",
]

candidate_sets = {}

for mode in placement_modes:

    if mode == "uniform":

        candidates = [
            (x, y)
            for x in range(width)
            for y in range(height)
        ]

    else:

        candidates = initial_placement_candidates(
            width=width,
            height=height,
            patch_cells=patch_cells,
            mode=mode,
            near_max_distance=near_distance,
            far_min_distance=far_distance,
            periodic_boundary=periodic,
        )

    candidate_sets[mode] = set(candidates)

    print(
        f"{mode:8s}: "
        f"{len(candidates):5d} eligible cells"
    )


# ============================================================
# 6. 描画用グリッドの作成
# ============================================================
#
# 0: 配置対象外（パッチ外）
# 1: 配置可能（パッチ外）
# 2: 配置対象外（パッチ内）
# 3: 配置可能（パッチ内）
#
# ============================================================

def create_placement_grid(candidates):

    grid = np.zeros(
        (height, width),
        dtype=int,
    )

    for x, y in candidates:
        grid[y, x] = 1

    for x, y in patch_cells:

        if (x, y) in candidates:
            grid[y, x] = 3

        else:
            grid[y, x] = 2

    return grid


# ============================================================
# 7. 色の設定
# ============================================================

colors = [
    "#F4F4F4",  # 配置対象外・パッチ外
    "#9ABFDF",  # 配置可能・パッチ外
    "#81AD83",  # 配置対象外・パッチ内
    "#358783",  # 配置可能・パッチ内
]

cmap = ListedColormap(colors)

norm = BoundaryNorm(
    [-0.5, 0.5, 1.5, 2.5, 3.5],
    cmap.N,
)


# ============================================================
# 8. グラフの基本設定
# ============================================================

plt.rcParams.update({
    "font.family": "serif",
    "font.size": 12,
    "axes.labelsize": 12,
    "axes.titlesize": 13,
    "xtick.labelsize": 11,
    "ytick.labelsize": 11,
    "legend.fontsize": 11,
})

fig, axes = plt.subplots(
    2,
    2,
    figsize=(9, 10),
)


# ============================================================
# 9. 各配置条件の描画
# ============================================================

for ax, mode, title in zip(
    axes.flat,
    placement_modes,
    placement_titles,
):

    candidates = candidate_sets[mode]

    grid = create_placement_grid(candidates)

    ax.imshow(
        grid,
        cmap=cmap,
        norm=norm,
        origin="upper",
        interpolation="nearest",
    )

    ax.set_title(
        f"{title}\n"
        f"Eligible cells: {len(candidates):,}",
        pad=10,
    )

    ax.set_xlabel("X")
    ax.set_ylabel("Y")

    ax.set_xticks(
        np.arange(0, width, 20)
    )

    ax.set_yticks(
        np.arange(0, height, 20)
    )

    ax.set_xlim(-0.5, width - 0.5)
    ax.set_ylim(height - 0.5, -0.5)

    ax.set_aspect("equal")

    ax.grid(False)


# ============================================================
# 10. 共通の凡例
# ============================================================

legend_elements = [

    Patch(
        facecolor=colors[1],
        edgecolor="gray",
        label="Eligible non-patch cells",
    ),

    Patch(
        facecolor=colors[3],
        edgecolor="gray",
        label="Eligible patch cells",
    ),

    Patch(
        facecolor=colors[2],
        edgecolor="gray",
        label="Ineligible patch cells",
    ),

    Patch(
        facecolor=colors[0],
        edgecolor="gray",
        label="Other ineligible cells",
    ),

]

fig.legend(
    handles=legend_elements,
    loc="lower center",
    ncol=2,
    frameon=False,
    bbox_to_anchor=(0.5, 0.02),
)

fig.tight_layout(
    rect=(0, 0.09, 1, 1),
    h_pad=2.5
)


# ============================================================
# 11. 画像の保存
# ============================================================

png_path = (
    OUTPUT_DIR
    / "initial_placement_regions.png"
)

pdf_path = (
    OUTPUT_DIR
    / "initial_placement_regions.pdf"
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

plt.close(fig)

print(f"\nSaved: {png_path}")
print(f"Saved: {pdf_path}")