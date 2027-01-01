
from pathlib import Path
import sys

_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import matplotlib
matplotlib.use("Agg")  # ウィンドウを開かず画像を保存

import yaml

from src.simulation import Simulation
from src.live_visualizer import LiveVisualizer

ROOT = Path(__file__).resolve().parents[2]

# 設定ファイルを読み込む
with (ROOT / "configs/default.yaml").open(encoding="utf-8") as f:
    config = yaml.safe_load(f)

config["environment"]["mode"] = "random"
config["seasonal_food"]["enabled"] = False

# 撮影に使用するseed
config["simulation"]["random_seed"] = 0

# シミュレーションと可視化を初期化
sim = Simulation(config)
vis = LiveVisualizer(
    width=config["environment"]["width"],
    height=config["environment"]["height"],
)

# 保存先
output_dir = ROOT / "results" / "thesis_figures"
output_dir.mkdir(parents=True, exist_ok=True)

try:
    # Step 0：個体が行動する前の初期状態
    vis.update(sim.get_state())
    vis.fig.savefig(
        output_dir / "random_step0_initial.png",
        dpi=300,
    )

    # Step 1：最初の1stepを実行した直後
    sim.step()
    vis.update(sim.get_state())
    vis.fig.savefig(
        output_dir / "random_step1.png",
        dpi=300,
    )

finally:
    vis.close()

print(f"画像を保存しました: {output_dir}")
