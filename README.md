# 遺伝子交換能力の進化に関わる環境条件のシミュレーションによる検討

**Investigating Environmental Conditions Influencing the Evolution of Gene-Exchange Ability Using Simulation**

水谷 太河（筑波大学大学院 情報理工学位プログラム）

本リポジトリは、修士論文で使用した個体ベース進化シミュレーションの実装、実験設定、集計結果および分析・図作成用スクリプトをまとめたものです。

## 研究概要

無性生殖を基盤とする集団において、どのような環境条件が遺伝子交換能力の進化に関係するのかを検討することを目的としています。個体の移動、摂食、繁殖および死亡を表現したモデルを構築し、餌資源の空間分布、時間変動、供給水準、パッチ構造および初期個体配置を変更した比較実験を行いました。遺伝子提供候補が存在する機会、実際の遺伝子交換、交換による遺伝的変化と、遺伝子交換能力そのものの進化を区別して分析しています。

本実験と追加検証を合わせて104条件、計1,040試行を実施しました。検討した条件の範囲では、遺伝子交換の実現機会が増加しても、遺伝子交換能力が一貫して上昇するわけではありませんでした。また、餌資源の季節変動に伴う行動形質の変化や、遺伝子交換能力の初期値による進化過程の違いについても分析しました。

本モデルが扱う遺伝子交換は、有性生殖そのものではなく、無性生殖を行う個体の繁殖時に生じる部分的な遺伝子交換です。

モデルの設定項目、詳細な処理規則、通常の実験実行・可視化方法およびログの読み方については、[モデルの詳細と操作方法](docs/model_and_usage.md)を参照してください。

## リポジトリ構成

| パス | 内容 |
| --- | --- |
| `src/` | シミュレーション本体、実験実行、ログ集計 |
| `docs/` | モデルの詳細・設定項目・操作方法に関する技術資料 |
| `configs/` | モデル・実験の設定ファイル（YAML） |
| `data/` | 餌資源の季節変動データ、予備実験の集計データなど |
| `data/thesis_inputs/` | 修論の図表を再作成するための入力データの配置先（Git管理外） |
| `scripts/analysis/` | 実験結果の抽出・追加分析 |
| `scripts/figures/` | 修論の図表作成 |
| `scripts/diagnostics/` | 動作確認・診断用スクリプト |
| `results/experiments/` | 実験結果の出力先 |
| `results/thesis_analysis/` | 修論の実験設定の記録・集計結果 |
| `results/thesis_figures/` | 図表の出力先 |
| `requirements.txt` | 通常の実行に必要な主要パッケージ |
| `requirements-thesis.txt` | 修論作成時の再現用パッケージのバージョン一覧 |

各コマンドは、特記しない限りリポジトリのルートディレクトリ（`daphnia_evolution_sim/`）で実行してください。

## 実行環境の準備

修論作成時に確認した環境は Windows、Python 3.14.3 です。分析・図表作成を含む環境のパッケージのバージョンは `requirements-thesis.txt` に記録しています。

### Windows（PowerShell）

```powershell
git clone https://github.com/mi2yumaru/daphnia_evolution_sim.git
cd daphnia_evolution_sim

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install -r requirements-thesis.txt
python -m pip check
python --version
```

通常のシミュレーション実行用には `python -m pip install -r requirements.txt` も利用できます。修論の結果を再検証する場合には、バージョンを固定した `requirements-thesis.txt` の利用を推奨します。他のOSやPythonのバージョンでは動作や出力が異なる可能性があります。

## モデルの概要

モデルの詳細な定義やパラメータの選定理由は修士論文第3章・第4章を参照してください。以下は本実験で採用した基準設定です。

| 項目 | 設定 |
| --- | --- |
| 空間 | 100 × 100 セル、周期境界 |
| 空間スケール | 1セルを0.5 mに対応させた50 m × 50 mの環境 |
| 初期個体数 | 100 |
| 初期餌資源数 | 500 |
| 実験期間 | 5年（18,250ステップ、1日10ステップ） |
| 餌資源の空間分布 | ランダム、4パッチ |
| 餌資源の時間変動 | 一定、季節変動 |
| 年間平均餌再生成率 | 0.02（供給水準の追加検証では0.01、0.03） |
| ゲノム | 6形質、各20遺伝子座の二値遺伝子列（計120遺伝子座） |
| 突然変異率 | 遺伝子座あたり0.002 |
| 遺伝子交換 | 繁殖時に親個体の周囲から遺伝子提供個体を選択し、子個体の選択された遺伝子座に遺伝情報をコピー |

遺伝的形質は、探索傾向（`exploration_tendency`）、場所忠実度（`site_fidelity`）、リスク許容度（`risk_tolerance`）、繁殖タイミング（`reproduction_timing`）、遺伝子交換確率、遺伝子交換割合の6種類です。

遺伝子交換条件は以下のように設定しています。遺伝子交換確率と割合は別々の遺伝的形質です。

| 実験上の名称 | コード上の条件名 | 交換確率・割合 |
| --- | --- | --- |
| 交換なし | `none` | 交換処理を無効化（本実験では形質の初期値をランダムに設定） |
| 固定（高） | `fixed_100_50` | 1.0、0.5 |
| 固定（中） | `fixed_50_25` | 0.5、0.25 |
| 進化可能（初期値0） | `evolvable_zero` | 初期値0、0 |
| 進化可能（ランダム初期値） | `evolvable_random` | 初期値ランダム |

交換なし条件でも突然変異は生じます。交換なし・初期値0の追加検証は本実験の交換なし条件とは区別しています。

## 結果の再現方法

再現したい範囲に応じて、次の方法を選択してください。

- **方法A：図表の再作成** — 実行済み実験の集計データを取得し、図作成用スクリプトを実行する方法です。研究結果の確認にはこちらを推奨します。
- **方法B：実験から再実行** — 同じ実験条件・乱数シードでシミュレーションを実行し、生ログから集計と分析を行う方法です。全試行の実行には長時間と大きな保存容量が必要です。

### 方法A：修論の図表を再作成する

#### 1. 入力データの準備

Gitリポジトリには実験設定や主要な集計結果を収録しています。容量の大きい図表再作成用のデータについては [GitHub Releases](https://github.com/mi2yumaru/daphnia_evolution_sim/releases) で別途配布する予定です。修論対応のRelease（予定タグ：`thesis-v1.0`）の公開後、対応するコードと以下のファイルを取得してください。

```text
data/thesis_inputs/
├── section6_1_daily_by_seed.csv.gz
├── section6_2_daily_by_seed.csv.gz
├── section6_3_daily_by_seed.csv.gz
├── section6_4_daily_by_seed.csv.gz
├── section6_5_daily_by_seed.csv.gz
├── section6_5_offspring_by_seed.csv.gz
├── section6_5_offspring_trait_bins.csv.gz
├── section6_5_supply_days.csv.gz
├── section6_6_data.zip
├── section6_7_daily_data.zip
├── section6_7_offspring_data.zip
├── section6_8_data.zip
├── section6_9_data_with_offspring.zip
└── seasonal_traits_analysis.zip
```

フォルダが存在しない場合は `New-Item -ItemType Directory -Force data/thesis_inputs` で作成できます。ZIP・GZIPファイルは展開せず、上記の名称のまま配置してください。古い `section6_9_data.zip` ではなく、出生後の成績を含む `section6_9_data_with_offspring.zip` を使用します。

なお、付録Bの分析には、リポジトリに収録されている `results/thesis_analysis/main_experiment_20/last_year_by_seed.csv` も使用します。

#### 2. 第6章の図表の作成

```powershell
python scripts/figures/plot_section6_1_population.py
python scripts/figures/plot_section6_2_encounter.py
python scripts/figures/plot_section6_3_exchange.py
python scripts/figures/plot_section6_4_traits_v2.py
python scripts/figures/plot_section6_5_behavior_offspring.py
python scripts/figures/plot_section6_6_diversity_lineage_v2.py
python scripts/figures/plot_section6_7_resource_supply.py
python scripts/figures/plot_section6_8_patch_structure_v2.py
python scripts/figures/plot_section6_9_initial_placement_v2.py
```

| 対応する節 | 主な分析内容 |
| --- | --- |
| 6.1 | 個体群動態・餌資源の動態 |
| 6.2 | 遭遇機会・遺伝子交換の実現機会 |
| 6.3 | 遺伝子交換の実現と遺伝的変化 |
| 6.4 | 遺伝子交換形質の変化 |
| 6.5 | 行動形質・出生後の生存と繁殖 |
| 6.6 | 遺伝的多様性・系譜構造・遺伝子の移動 |
| 6.7 | 餌資源の供給水準 |
| 6.8 | パッチ構造 |
| 6.9 | 初期個体配置 |

#### 3. 付録Bおよび季節変動に関する追加分析の図表

```powershell
python scripts/figures/plot_appendix_b.py
python scripts/figures/plot_seasonal_thesis_figures.py
```

`plot_appendix_b.py` は系譜内・系譜間の形質分散および出生時の形質と生存・繁殖成績に関する分析を行います。`plot_seasonal_thesis_figures.py` は季節別の行動形質、遺伝的多様性および出生後の成績に関する図表を作成します。

図表は主に `results/thesis_figures/` 以下に出力されます。各スクリプトによって出力先やファイル形式、オプションは異なります。一部のスクリプトは既存の出力がある場合に停止するため、再作成には別の作業用フォルダやクローンの使用を推奨します。

#### 4. モデル・予備実験に関する図

モデルの説明図や予備実験の図作成用スクリプトも `scripts/figures/` に収録しています。

| 内容 | スクリプト（`scripts/figures/` 以下） |
| --- | --- |
| 初期個体配置領域 | `plot_initial_placement_regions.py` |
| 餌資源の季節変動 | `plot_seasonal_food.py` |
| 月別一次生産量 | `plot_monthly_primary_production.py` |
| 寿命分布 | `plot_lifespan_distribution.py` |
| 個体群動態の基準設定 | `plot_baseline_population_dynamics.py` |
| 記憶重みの感度分析 | `plot_memory_weight_sensitivity.py` |
| 繁殖年齢の比較 | `plot_parameter_candidate_reproduction_age.py` |
| グリッドサーチ | `plot_grid_search_main_effects.py`、`plot_appendix_grid_search.py` |

図作成用スクリプトが生成する補助図や集計表のすべてが修論に掲載されているわけではありません。また、論文の説明用に別途作成した図や、LaTeXによるレイアウト調整はこの再作成手順の対象外です。

### 方法B：シミュレーションから再実行する

#### 1. 実験条件の確認

本実験・追加検証の各条件について、乱数シード0〜9の10試行ずつ、5年間のシミュレーションを実行しました。

| 実験 | 新規条件数 | 試行数 | 実行ファイル（`src/` 以下） |
| --- | ---: | ---: | --- |
| 本実験 | 20 | 200 | `run_main_experiment.py` |
| 交換なし・初期値0の対照実験 | 4 | 40 | `run_zero_exchange_control.py` |
| 餌資源の供給水準 | 40 | 400 | `run_food_richness_400.py` |
| 16パッチ環境 | 10 | 100 | `run_patch16_experiment.py` |
| 初期個体配置 | 30 | 300 | `run_initial_placement_300.py` |
| **合計** | **104** | **1,040** | |

供給水準の比較では年間平均餌再生成率0.02の本実験200試行を、パッチ構造の比較では4パッチ環境の本実験100試行を、初期個体配置の比較では一様配置の本実験100試行をそれぞれ再利用しています。表の試行数は重複を除いた実際の新規試行数であり、予備実験は含みません。

次のコマンドで、本実験の実行対象を確認できます。

```powershell
python src/run_main_experiment.py --list
```

他の実験実行ファイルでも `--list` を使用できます。

#### 2. 一部の条件で実行を確認する

```powershell
python src/run_main_experiment.py --seeds 0 --limit 1
```

先頭の実験条件についてシード0の1試行を実行します。実験期間を短縮する指定ではないため、この1試行も5年間のシミュレーションです。

#### 3. 全実験を実行する

```powershell
python src/run_main_experiment.py
python src/run_zero_exchange_control.py
python src/run_food_richness_400.py
python src/run_patch16_experiment.py
python src/run_initial_placement_300.py
```

結果は `results/experiments/` 下の各実験フォルダに保存されます。各実験は試行の完了状況を確認しながら実行する構成になっています。実行には長時間を要するため、各条件のログおよび保存先の空き容量を確認してください。

#### 4. 個別の試行を再現する

修論の分析時に使用した設定の記録は `results/thesis_analysis/` 内の各実験フォルダに収録しています。たとえば本実験のランダム環境・一定供給・交換なしのシード0は、次のように実行できます。

```powershell
python src/run_experiments.py --config results/thesis_analysis/main_experiment_20/configs/random/constant/none/seed_0.yaml --seeds 0 --experiment-name reproduction_example --no-plots
```

再実行時には、設定ファイルとシードをそろえて比較してください。異なるプラットフォームや依存パッケージの環境での完全な数値一致を保証するものではありません。

#### 5. 実験ログの集計

各実験群の先頭条件・seed 0の生ログと設定を確認するには、次のように実行します。この確認は全試行の検証ではありません。

```powershell
python src/export_thesis_analysis.py --groups main_experiment_20 control_zero_no_exchange_40 food_richness_400 patch16_experiment_100 initial_placement_300 --check-first
```

ログの準備ができたら、既存の集計結果を保持したまま別のフォルダに出力できます。

```powershell
python src/export_thesis_analysis.py --groups main_experiment_20 control_zero_no_exchange_40 food_richness_400 patch16_experiment_100 initial_placement_300 --output-root results/thesis_analysis_rebuilt
```

これにより、試行別・年別・最終年の集計や追加分析用のデータを出力します。

#### 6. 節ごとの入力データの抽出・追加分析

各節の抽出スクリプトは通常 `results/thesis_analysis/` にある集計結果や `results/experiments/` にある生ログを参照します。前項で別フォルダに出力した集計結果を使用する場合、作業用クローンで集計結果を既定のパスに配置するか、対応しているスクリプトの `--analysis-root` 等のオプションを指定してください。公開済みの集計結果や入力データは上書きせずに確認することを推奨します。

必要なデータが既定のパスにそろった状態で、以下のコマンドを実行します。

```powershell
New-Item -ItemType Directory -Force data/thesis_inputs
python scripts/analysis/export_section6_1_data.py
python scripts/analysis/export_section6_2_data.py
python scripts/analysis/export_section6_3_data.py
python scripts/analysis/export_section6_4_data.py
python scripts/analysis/export_section6_5_data_v2.py
python scripts/analysis/export_section6_5_offspring.py
python scripts/analysis/export_section6_6_data.py
python scripts/analysis/export_section6_7_data.py
python scripts/analysis/export_section6_7_data.py --offspring
python scripts/analysis/export_section6_8_data.py
python scripts/analysis/export_section6_9_data.py --with-offspring --output data/thesis_inputs/section6_9_data_with_offspring.zip
python scripts/analysis/analyze_seasonal_traits.py
```

分析用の入力データは主に `data/thesis_inputs/` に出力されます。季節変動の追加分析結果は既定で `results/seasonal_traits_analysis/` に出力されるため、生成した `seasonal_traits_analysis.zip` を `data/thesis_inputs/` にコピーして方法Aの図作成を実行してください。

出生後の成績や系譜等の分析には、年別・最終年の集計だけでなく、生ログが必要な場合があります。集計済みデータのみを用いて図表を再作成する場合は、方法Aを利用してください。

## 使用データ

餌資源の季節変動曲線には、国立環境研究所の霞ヶ浦長期環境モニタリングによる一次生産量データ（v20250819、Sta. 9、P_ZD）を使用しています。観測値の時間変動を参照してモデル内の餌再生成率を設定しており、実際の一次生産量を餌資源の個数へ直接換算したものではありません。作成した年周期の変動曲線は毎年繰り返して使用します。

モデルで使用した餌再生成率のCSVは以下のとおりです。

- `data/kasumigaura_sta9_food_respawn_365_mean001.csv`（年平均0.01）
- `data/kasumigaura_sta9_food_respawn_365_mean002.csv`（年平均0.02）
- `data/kasumigaura_sta9_food_respawn_365_mean003.csv`（年平均0.03）

原データの出典：

- 国立環境研究所：[霞ヶ浦データベース](https://db.cger.nies.go.jp/gem/inter/GEMS/database/kasumi/index.html)
- Takamura, N., & Nakagawa, M. (2016). Photosynthesis and primary production in Lake Kasumigaura (Japan) monitored monthly since 1981. *Ecological Research*, 31, 287. [DOI: 10.1007/s11284-016-1347-x](https://doi.org/10.1007/s11284-016-1347-x)

原データの利用条件・引用方法はデータ提供元の案内に従ってください。

## 引用・再現性について

本研究のコードや実験結果を参照する場合は、上記の修士論文の著者名・論文題目と、使用したリポジトリのコミットIDまたはReleaseのタグを記録してください。モデルの詳細な処理規則、評価指標の定義、図表に対応する集計方法および研究結果の解釈は修士論文を参照してください。
