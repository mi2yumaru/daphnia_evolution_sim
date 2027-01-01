from pathlib import Path
import sys

_project_root = Path(__file__).resolve().parents[2]
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

import matplotlib
matplotlib.use("Agg")

import yaml

from src.simulation import Simulation
from src.live_visualizer import LiveVisualizer

ROOT = Path(__file__).resolve().parents[2]

# 保存先
output_dir = ROOT / "results" / "thesis_figures"
output_dir.mkdir(parents=True, exist_ok=True)


def save_food_distribution(
    env_mode,
    output_name,
    config_name="default.yaml",
):

    # 設定ファイルの読み込み
    with (ROOT / "configs" / config_name).open(
        encoding="utf-8"
    ) as f:
        config = yaml.safe_load(f)

    # 環境設定
    config["environment"]["mode"] = env_mode
    config["environment"]["initial_food_count"] = 500

    # 時間変動なし
    config["seasonal_food"]["enabled"] = False

    # 乱数シードの固定
    config["simulation"]["random_seed"] = 0

    # 初期個体数を0に設定
    config["organism"]["initial_population"] = 0

    # シミュレーションの初期化
    sim = Simulation(config)

    # 可視化の初期化
    vis = LiveVisualizer(
        width=config["environment"]["width"],
        height=config["environment"]["height"],
    )

    try:
        # Step 0の状態を描画
        state = sim.get_state()
        vis.update(state)
        # 修論用に不要な情報を非表示
        vis.fig.suptitle("")
        vis.status_text.set_visible(False)

        # 上部の余白を削減
        vis.fig.subplots_adjust(top=0.95)

        # 画像を保存
        output_path = output_dir / output_name

        vis.fig.savefig(
            output_path,
            dpi=300,
            bbox_inches="tight",
        )

        print(f"Saved: {output_path}")
        print(f"Step: {state['step']}")
        print(f"Population: {state['population_size']}")
        print(f"Food: {state['food_count']}")

    finally:
        vis.close()


if __name__ == "__main__":

    # ランダム環境
    save_food_distribution(
        "random",
        "step0_random_food_only.png",
    )

    # 4パッチ環境
    save_food_distribution(
        "patch",
        "step0_patch4_food_only.png",
    )

        # 16パッチ環境
    save_food_distribution(
        "patch",
        "step0_patch16_food_only.png",
        config_name="patch16.yaml",
    )