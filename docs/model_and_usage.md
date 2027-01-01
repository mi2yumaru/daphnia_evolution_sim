# モデルの詳細と操作方法

[README（研究概要と修論の再現手順）](../README.md)

本資料は、個体ベース進化シミュレーションを実行・変更する際に参照する技術資料です。修士論文の実験設定を再現する方法はREADME、モデルの定義と各設定の根拠は修士論文第3章・第4章を参照してください。ここでは実装上の設定項目、処理、ログの意味、操作方法を説明します。

本モデルはミジンコの生態や生息環境をモチーフとしていますが、特定種の生理や遊泳速度を厳密に再現したものではありません。遺伝子交換も有性生殖そのものではなく、無性生殖時に他個体の遺伝情報を子個体へ部分的にコピーする機構です。

## 1. シミュレーションの基本設定

設定は主に `configs/` 内のYAMLファイルで管理しています。

| 設定ファイル | 内容 |
| --- | --- |
| [configs/default.yaml](../configs/default.yaml) | 基準となる4パッチ環境 |
| [configs/random_periodic.yaml](../configs/random_periodic.yaml) | ランダム環境（周期境界） |
| [configs/patch16.yaml](../configs/patch16.yaml) | 16パッチ環境（周期境界） |

これらは個別の実行に使用できる設定であり、本実験のすべての比較条件を表すものではありません。本実験では実験実行スクリプトが環境条件や交換条件を変更します。再現時には保存済みの `config_used.yaml` または `results/thesis_analysis/` 以下の設定の記録も確認してください。

### 1.1 時間

```yaml
simulation:
  duration_mode: "years"
  duration_years: 5
  days_per_year: 365
  steps_per_day: 10
  random_seed: 42
```

`duration_mode: years` の場合、実行ステップ数は `duration_years × days_per_year × steps_per_day` です。基準設定では 5 × 365 × 10 = 18,250 ステップとなります。閏年は扱いません。ステップ数を直接指定したい場合は `duration_mode: steps` に変更し、`simulation.steps` を設定します。

ログには `step`、`simulation_year`、`day_of_year`、`month`、`day_of_month` を記録します。stepは0始まりであり、step 0は初期化直後ではなく最初の処理後の記録です。

### 1.2 空間

環境は100 × 100セルの二次元グリッドです。1セルを0.5 m × 0.5 mに対応させ、50 m × 50 m（2,500 m²）の局所環境を想定しています。

```yaml
environment:
  width: 100
  height: 100
  periodic_boundary: true
  initial_food_count: 500
  food_energy: 5
```

周期境界では反対側の端に折り返します。周期距離は移動候補、餌の探索、遺伝子提供候補の探索、出生位置、初期配置領域および記憶地点への接近判定に使用します。従来の非周期境界は `periodic_boundary: false` で指定できます。

### 1.3 餌資源の空間分布

`environment.mode` は `random` または `patch` を指定します。パッチ環境では `patch_layout`（`random`、`radial`、`spread`）、個数、半径、明示的な中心座標などを変更できます。中心座標 `patch_centers` が指定されている場合は、その座標を用います。

基準設定の4パッチ・追加検証の16パッチの領域は次のとおりです。

| 項目 | 4パッチ | 16パッチ |
| --- | ---: | ---: |
| パッチ数 | 4 | 16 |
| 半径（セル） | 7.0 | 3.2 |
| 中心座標（XとYの全組合せ） | 25, 75 | 12, 37, 62, 87 |
| 1パッチあたりのセル数 | 149 | 37 |
| 総パッチ領域（セル数） | 596 | 592 |

パッチは `patch_radius_mode: exact` の場合、パッチ中心からの二乗距離が半径の二乗以下のセルで構成されます。周期境界では境界をまたぐ領域も折り返します。標準のパッチ設定は `patch_density: 0.8`、`outside_respawn_fraction: 0.05` です。後者はパッチ外への餌再生成割合のパラメータです。

旧設定では `patch_radius_mode: legacy`（同キー省略時を含む）による半径判定や非周期境界が使われています。過去の9パッチ・25パッチ等の予備実験を再現する場合、現在の基準設定とは区別し、記録された設定と当時のコードを使用してください。

### 1.4 初期個体配置

```yaml
organism:
  initial_population: 100
  initial_placement_mode: "uniform"
  paired_initialization: true
  initial_placement_distance_mode: "relative"
  initial_placement_near_fraction: 0.2
  initial_placement_far_fraction: 0.4
```

`initial_placement_mode` は以下の4種類です。

| モード | 配置領域 |
| --- | --- |
| `uniform` | 環境全体から一様に選択 |
| `inside` | パッチ領域内 |
| `near` | パッチ領域外で最寄りパッチ領域からの距離が所定値以下 |
| `far` | パッチ領域外で最寄りパッチ領域からの距離が所定値以上 |

相対距離設定では、パッチ中心間の最短周期ユークリッド距離をLとして、nearの上限を0.2L、farの下限を0.4Lとします。実際の配置判定はパッチの中心ではなく、最寄りパッチ領域のセルから測った周期ユークリッド距離を使用します。

| 環境 | L（セル） | near上限 | far下限 | near候補セル数 | far候補セル数 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 4パッチ | 50 | 10 | 20 | 2,928 | 1,428 |
| 16パッチ | 25 | 5 | 10 | 2,816 | 1,600 |

修論の初期個体配置の追加検証は4パッチ環境を対象としています。16パッチ欄は同じ相対距離設定による領域の定義例であり、16パッチ環境でも初期配置の追加検証を実施したという意味ではありません。

固定距離で指定する場合は `initial_placement_distance_mode: fixed` と、`initial_placement_near_max_distance`、`initial_placement_far_min_distance` を使用します。ランダム環境ではパッチ領域に基づく配置を使用しません。

`paired_initialization` は初期化用の乱数系列を分離するための設定です。異なる環境条件で初期個体のゲノム等を対応させることを目的とし、配置領域を変えた場合まで位置が一致するという意味ではありません。

### 1.5 餌の時間変動

```yaml
seasonal_food:
  enabled: true
  csv_path: "data/kasumigaura_sta9_food_respawn_365_mean002.csv"
```

季節変動条件では、CSVの `day_of_year` と `food_respawn_rate` 列から1〜365日分の餌再生成率を取得します。同一日の10ステップには同じ値を使い、同一の年周期を繰り返します。

一定供給条件は `seasonal_food.enabled: false` とし、`environment.food_respawn_rate` を使用します。修論では年平均0.01、0.02、0.03の供給水準を比較しました。季節曲線の出典はREADMEを参照してください。

餌再生成率はモデルの入力であり、実際の再生成数や残存餌数とは区別します。餌再生成は第2ステップ（step 1）以降の行動前に実行します。

## 2. 個体の行動と進化

### 2.1 ステップ内の処理

主要な処理は [src/simulation.py](../src/simulation.py) の `Simulation.step()` で制御します。

1. 餌を再生成する（第2ステップ以降）。
2. 各個体の年齢を増加させる。
3. 各個体の移動方向を選択し、移動させる。
4. 餌があるセルの個体に摂食によるエネルギーを与える。
5. 生活維持・移動のエネルギーコストを消費する。
6. 繁殖条件を満たした個体が子個体を生成する。遺伝子交換の判定と突然変異はこの段階で行う。
7. 死亡個体を除去する。
8. 新生個体を個体群に加える。
9. 個体群や餌資源等の統計を記録する。

### 2.2 移動・摂食

`organism.move_type` は `moore`（8近傍）または `von_neumann`（4近傍）を指定できます。現在位置に留まる選択肢もあります。標準の行動設定は次のとおりです。

```yaml
behavior:
  low_energy_threshold_ratio: 0.5
  food_detection_range: 1
  site_memory_steps: 20
  current_cell_food_weight: 1.0
  nearby_food_weight: 0.5
  site_memory_mode: euclidean_inverse_total
  site_memory_weight: 0.2
```

餌の有無や記憶地点等に応じて移動候補の重みを加算し、最終的に正規化した確率に従って方向を選択します。

- `current_cell_food_weight`：現在セルに餌がある場合の停止候補への追加重み。
- `nearby_food_weight`：近傍に餌を検知した方向への追加重み。
- `site_memory_weight`：場所忠実度に応じ、記憶地点に近づく方向に配分する重み。
- `site_memory_steps`：最後に餌を取得した地点の記憶を使用する期間。

`euclidean_inverse_total` では、記憶地点までの現在の周期ユークリッド距離を d_before、候補方向への移動後の距離を d_i とします。d_i < d_before の方向を対象に、q_i = 1 / (d_i + 1) の比率で、`site_memory_weight × site_fidelity` を分配します。記憶が無効・期限切れの場合、場所忠実度が0の場合、近づける方向がない場合は記憶に由来する重みを付けません。これは空間的な距離の評価であり、Moore近傍での最短必要ステップ数ではありません。

旧方式 `legacy_manhattan` はマンハッタン距離を使用します。省略時には旧方式が選択されるため、基準設定では方式と重みを明示しています。

同じ餌セルに複数個体がいる場合は、1個の餌から得るエネルギーを等分して共有します。`eat_count` は摂食個体数、`food_consumed_count` は消費した餌セル数なので、共有がある場合には一致しません。

### 2.3 エネルギー・繁殖・寿命

予備実験の12設定 × 2環境 × 10seedの長期校正から採用した基本エネルギー設定（No.10）は以下のとおりです。

| 設定項目 | 基準値 |
| --- | ---: |
| `organism.initial_energy` | 10 |
| `organism.living_cost` | 0.15 |
| `organism.move_cost` | 1.0 |
| `organism.reproduction_threshold` | 15 |
| `organism.reproduction_cost` | 10 |
| `organism.offspring_energy` | 5 |
| `environment.food_energy` | 5 |

生活維持コストは毎ステップ、移動コストは実際に移動した場合にのみ消費します。子個体を生成するための閾値は、基本繁殖閾値 × (1 + `reproduction_timing`) です。条件を満たすと親個体のエネルギーから繁殖コストが差し引かれ、子個体の初期エネルギーが設定されます。出生位置は親個体の位置から各軸±2セルの範囲で選ばれます。

初期個体の年齢は0とし、寿命上限は以下のように設定します。

```yaml
organism:
  randomize_initial_age: false
  randomize_lifespan: true
  lifespan_distribution: "truncated_normal"
  lifespan_mean: 300
  lifespan_std: 50
  lifespan_min: 200
  lifespan_max: 400
  max_age: 200
```

寿命上限は200〜400ステップ（20〜40日）の範囲に収まる切断正規分布から抽選されます。平均300と標準偏差50は切断前の分布の設定値です。範囲外の正規乱数は棄却して再抽選し、最近接整数に丸めます。初期個体と出生個体に適用されます。寿命上限到達前でも、エネルギー枯渇によって死亡することがあります。

固定寿命にする場合は `randomize_lifespan: false` として `max_age` を指定します。旧設定で用いられる `lifespan_distribution: uniform` では `lifespan_min` と `lifespan_max` の間の離散一様分布を用います。

### 2.4 ゲノムと表現型

```yaml
genetics:
  genome_length: 120
  mutation_rate: 0.002
```

ゲノムは6形質 × 20遺伝子座の二値列から構成されます。各形質値は対応する20遺伝子座における1の割合を基礎として計算します。遺伝子交換割合にはさらに0.5倍のスケーリングを適用します。

| 形質名（コード） | 日本語名 | 範囲 |
| --- | --- | --- |
| `exploration_tendency` | 探索傾向 | 0〜1 |
| `site_fidelity` | 場所忠実度 | 0〜1 |
| `risk_tolerance` | リスク許容度 | 0〜1 |
| `reproduction_timing` | 繁殖タイミング | 0〜1 |
| `gene_exchange_probability` | 遺伝子交換確率 | 0〜1 |
| `gene_exchange_fraction` | 遺伝子交換割合 | 0〜0.5 |

個体の形質値は原則0.05刻み（交換割合は0.025刻み）です。突然変異は遺伝子座ごとに独立な確率で0と1を反転させる処理です。

### 2.5 遺伝子交換

親個体の同一セルと周囲8セル（Moore近傍）に存在する自身以外の個体を提供候補とします。提供候補が存在する場合に交換確率に基づいて交換イベントを判定し、成立した場合は提供個体1体をランダムに選びます。

交換対象の遺伝子座数は `int(genome_length * fraction + 0.5)` で決定します。対象遺伝子座はゲノム全体から重複なく選び、親個体から継承した子ゲノムの対応位置を提供個体の値で置換します。その後、突然変異を適用します。交換に伴う直接的な追加エネルギーコストは設定していません。

遺伝子交換によって1遺伝子座以上の値が実際に変化した出生を実効交換出生とします。提供個体からコピーした遺伝子座の値が親個体と同じ場合や、選択された遺伝子座が0の場合には、交換イベントが発生しても実効交換にはなりません。値が変化した遺伝子座数は突然変異前の比較に基づきます。

設定例：

```yaml
# 遺伝子交換なし
gene_exchange:
  enabled: false
```

```yaml
# 固定（高）条件の交換処理
gene_exchange:
  enabled: true
  mode: "fixed"
  probability: 1.0
  fraction: 0.5
```

```yaml
# 進化可能条件の交換処理
gene_exchange:
  enabled: true
  mode: "evolvable"
```

固定条件では全個体に共通の指定値、進化可能条件では個体の遺伝的形質値を交換処理に使用します。固定・交換なし条件でもゲノム上の交換形質は保持され、突然変異も生じます。初期交換形質は `gene_exchange.initial_trait_mode` で指定します（`random` または `zero`、省略時は `random`）。`zero` の場合、初期個体の遺伝子交換に対応する40遺伝子座を0に設定し、4行動形質に対応する遺伝子座はランダム初期化します。交換なし・初期値0の対照条件も実行できます。修論の各条件を再現する場合は実験実行スクリプトと保存済み設定を使用してください。

## 3. 実行環境と操作方法

環境構築の基本手順は[README](../README.md)を参照してください。Windows PowerShell以外では、仮想環境の有効化方法が異なります。

```bat
.venv\Scripts\activate.bat
```

```bash
source .venv/bin/activate
```

上はそれぞれWindowsコマンドプロンプト、macOS/Linuxの例です。修論作成時の再現用依存パッケージは `requirements-thesis.txt` に記録しています。その他のOSでの動作や数値結果の完全一致は保証しません。

### 3.1 単一seed

```powershell
python src/main.py --seed 42
```

`src/main.py` は `configs/default.yaml` を使用します。任意の設定ファイルを指定する場合は次項の `run_experiments.py` を使用してください。

| オプション | 説明 |
| --- | --- |
| `--seed` | 乱数seedの指定（省略時は設定ファイルの値） |
| `--live` | ライブ可視化を有効にする |
| `--no-csv` | 詳細ログCSVを保存しない |
| `--no-plots` | 静的グラフを保存しない |

結果は `results/single_runs/seed_42/` のようなseed別ディレクトリに保存されます。同じseedで再実行すると既存ファイルを置き換える可能性があるため、必要な結果は事前に保管してください。

### 3.2 複数seed・独自の設定

```powershell
python src/run_experiments.py --config configs/default.yaml --seeds 0 1 2 --experiment-name example_patch4 --no-plots
```

| オプション | 説明 |
| --- | --- |
| `--config` | 使用するYAMLファイル（省略時はdefault.yaml） |
| `--seeds` | 反復実験に使用するseedの一覧（省略時は0〜9） |
| `--experiment-name` | 結果の保存先の名称 |
| `--initial-placement` | uniform / inside / near / far を指定して設定を上書き |
| `--no-plots` | 実験とCSV集計のみを行う |
| `--save-run-plots` | 集約グラフのほかに各seedの個別グラフも保存する |

`--no-plots` と `--save-run-plots` は同時に指定できません。結果は `results/experiments/<experiment_name>/` に保存されます。独自の実験を追加する場合は新しい実験名を使用してください。

`--no-plots` はグラフ作成を省略する指定であり、シミュレーションの期間を短縮する指定ではありません。設定ファイルを変更して試したい場合は、元の設定を直接書き換えるのではなく、コピーを作成して利用することを推奨します。たとえば、動作確認用の1,000ステップの設定を生成するには次のように実行できます。

```powershell
python -c "from pathlib import Path; import yaml; p=Path('results/example_1000.yaml'); p.parent.mkdir(parents=True,exist_ok=True); c=yaml.safe_load(Path('configs/default.yaml').read_text(encoding='utf-8')); c['simulation']['duration_mode']='steps'; c['simulation']['steps']=1000; p.write_text(yaml.safe_dump(c,allow_unicode=True,sort_keys=False),encoding='utf-8')"
python src/run_experiments.py --config results/example_1000.yaml --seeds 0 --experiment-name example_1000_seed0 --no-plots
```

修論の全条件を自動実行する場合は、READMEに記載した専用の実験実行スクリプトを使用します。

### 3.3 ライブ可視化

```powershell
python src/main.py --seed 0 --live
```

表示・保存に関する設定は `configs/default.yaml` の `visualization` から変更できます。

| キー | 説明 |
| --- | --- |
| `enabled` | 可視化の有効化設定 |
| `interval_ms` | 描画更新の間隔 |
| `show_food` | 餌の表示 |
| `show_organisms` | 個体の表示 |
| `save_animation` | GIFの保存 |
| `animation_path` | GIFの保存先 |
| `save_video` | 動画の保存 |
| `video_path` | 動画の保存先 |

ライブ可視化にはGUIを使用できる実行環境が必要です。長時間の反復実験ではライブ描画を行わず、実行後に必要な結果を可視化する方法を推奨します。

### 3.4 保存済みのCSVからグラフを再作成する

```powershell
python src/plot_from_logs.py --single-run-dir results/single_runs/seed_42
python src/plot_from_logs.py --experiment-dir results/experiments/example_patch4
```

この機能は既存ログを使用して通常のシミュレーション出力のグラフを再作成するものであり、修論の図表を作成する `scripts/figures/` のスクリプトとは目的が異なります。シミュレーションは再実行しません。既存のPNGは上書きされる可能性があります。

複数seedの再描画には `aggregate.csv` と少なくとも1つの `seed_*/log.csv` が必要です。個別グラフも作成する場合は `--save-run-plots`、代表seedの餌再生成率を指定する場合は `--reference-seed 0` を追加できます。

```powershell
python src/main.py --help
python src/run_experiments.py --help
python src/plot_from_logs.py --help
```

## 4. 出力ファイルとログの読み方

通常の実験実行では次のような出力を使用します。実験条件や分析の有効化状態に応じて出力内容は異なります。

| ファイル名 | 内容 |
| --- | --- |
| `log.csv` | 各ステップの個体群・行動・餌資源・遺伝的形質等 |
| `lineage.csv` | 個体ごとの出生・死亡・親子関係・遺伝子提供情報等 |
| `lineage_strategy_summary.csv` | 系譜ごとの集計 |
| `offspring_outcomes_by_group.csv` | 出生後の生存・繁殖成績の出生区分別集計 |
| `aggregate.csv` | 複数seedのステップ単位の集計 |
| `summary.csv` | 複数seedの試行別の集計 |
| `config_used.yaml` | 実行条件の記録（複数seed実験） |

単一seedでは結果フォルダの直下にログを出力し、複数seedでは `results/experiments/<experiment_name>/seed_<seed>/` 内に各seedのログを出力します。修論の専用実験実行スクリプトは、条件・seed別のフォルダを作成した上で内部的に複数seed実行機能を利用するため、さらに1階層深い `<条件>/seed_<seed>/seed_<seed>/log.csv` 等の構成になります。

### 4.1 ステップログの主要な項目

| 指標群 | 主なCSV列名 |
| --- | --- |
| 個体群 | `population_size`、`average_energy`、`std_energy`、`average_age`、`std_age` |
| 出生・死亡 | `birth_count`、`death_count`、`age_death_count`、`energy_death_count`、`birth_rate`、`death_rate` |
| 移動・摂食 | `move_count`、`move_rate`、`eat_count`、`total_eat_rate`、`eat_after_move_rate`、`eat_without_move_rate` |
| 餌の共有 | `shared_food_cell_count`、`shared_food_consumer_count`、`mean_consumers_per_shared_food`、`std_consumers_per_shared_food` |
| 餌資源 | `food_respawn_rate`、`food_respawn_count`、`food_consumed_count`、`food_count` |
| パッチ内外の餌資源 | `patch_area`、`outside_area`、`food_in`、`food_out`、`food_respawn_in`、`food_respawn_out`、`density_in`、`density_out` |
| 遺伝的多様性 | `genetic_diversity_all`、`genetic_diversity_behavior`、`genetic_diversity_exchange`、`genotype_diversity`、`unique_genotype_ratio` |
| 系譜 | `active_lineage_count`、`largest_lineage_share`、`average_generation`、`std_generation`、`max_generation` |

各形質について `average_`、`std_`、`min_`、`max_` を接頭辞とする列が記録されます（例：`average_gene_exchange_probability`）。固定・交換なし条件でも、これらはゲノムから計算した形質値であって実際の交換処理に使用した確率とは限りません。

出生率・死亡率の分母はそのステップの開始時の個体数です。`eat_per_move` は互換性のため残された列であり、現在は `eat_after_move_rate` と同じ値です。`density_in`、`density_out` は餌の空間密度であり個体密度ではありません。

餌資源数の収支は、餌の追加・除去が再生成と摂食のみである条件では、前ステップの餌数 + 再生成数 − 消費数 = 現ステップの餌数となります。

### 4.2 遺伝子交換の記録

| CSV列名 | 定義 |
| --- | --- |
| `gene_exchange_eligible_count` | 提供候補が1個体以上存在した繁殖数 |
| `gene_exchange_event_count` | 交換イベントが発生した繁殖数 |
| `gene_exchange_effective_count` | 交換により値が1遺伝子座以上変化した繁殖数 |
| `gene_exchange_selected_loci_count` | 交換対象として選択された遺伝子座数の合計 |
| `gene_exchange_changed_bit_count` | 選択されたうち親と提供個体で値が異なっていた遺伝子座数の合計 |
| `gene_exchange_eligible_rate` | 候補あり繁殖数 / 全出生数 |
| `gene_exchange_event_rate` | 交換イベント数 / 候補あり繁殖数 |
| `gene_exchange_birth_rate` | 交換イベント数 / 全出生数 |
| `gene_exchange_effective_rate` | 実効交換数 / 交換イベント数 |
| `gene_exchange_effective_birth_rate` | 実効交換数 / 全出生数 |

提供候補の有無は交換処理を無効にした条件でも記録します。ステップログの率は分母0の場合に0を記録する実装ですが、修論用の集計では分子・分母のカウントから割合を再計算し、分母0を欠損として扱う指標があります。

### 4.3 系譜と出生後の成績

系譜ログでは `organism_id`、`parent_id`、`founder_id`、`generation`、`birth_step`、`death_step`、`death_cause` 等を記録します。遺伝子交換時には遺伝子提供個体のID・初期系譜、選択・変更された遺伝子座数等も記録します。親子関係による系譜構造と遺伝情報の提供関係は別の情報です。

通常の自動分析は次の設定から制御できます。

```yaml
analysis:
  offspring_outcomes:
    enabled: true
    horizon_steps: 200
    save_individual: false
  gene_flow:
    enabled: true
    window_steps: 100
```

`offspring_outcomes.horizon_steps` は出生からの観察期間です。修論の追加分析には200ステップだけでなく400ステップ等の観察期間を使用した分析もあります。`gene_flow.window_steps` は遺伝子提供関係を集計する時間窓の長さです。修論掲載値はREADMEの分析・図作成用スクリプトから確認してください。

## 5. 修論用の集計データ

[src/export_thesis_analysis.py](../src/export_thesis_analysis.py) は保存済みの生ログから修論用集計を作成します。シミュレーションは再実行せず、元の生ログは書き換えません。

入力は既定で `results/experiments/本実験/<実験群>/` または `results/experiments/<実験群>/` です。同じ実験群が両方に存在すると停止します。配置を変更した場合は `--input-root`、`--fallback-root` を指定してください。

`--check-first` は各実験群の先頭条件・seed 0だけを読み取り検証するオプションであり、全試行を検証するものではありません。`--list` も実験群の入力ディレクトリが必要です。全104条件を集計するコマンドはREADMEを参照してください（実験群未指定時の既定の対象には資源供給水準400試行が含まれないため、全実験群を明示します）。

既定の出力先 `results/thesis_analysis/` には次のファイル等を保存します。

| ファイル・フォルダ | 内容 |
| --- | --- |
| `validation.csv`、`configs/` | 設定・seed・完了状態・絶滅の確認および設定の記録 |
| `step/` | ステップ単位の10試行間の集計 |
| `daily_by_seed/` | 試行別の日単位の集計 |
| `daily_by_condition/` | 条件別の日単位の集計 |
| `metric_index.csv` | 日単位CSVの指標とファイル名の対応 |
| `yearly_by_seed.csv`、`yearly_by_condition.csv` | 年別の集計 |
| `last_year_by_seed.csv`、`last_year_by_condition.csv` | 最終年の集計 |
| `auxiliary/` | 遺伝子提供関係・出生後の成績・系譜等の追加集計 |
| `combined/`（出力ルート以下） | 完了した実験群の統合結果、対応差分等 |
| `output_sizes.csv`、`output_sizes_by_type.csv` | 容量の記録（バイト） |

既存の実験群の出力はスキップされます。再集計する場合は `--output-root` で新しい出力先を用意してください。同一出力先に対して複数の集計を同時実行しないでください。

### 集計・分析上の注意

- 反復単位は乱数seedです。状態量は試行内の期間平均、フローカウントは期間内の総数を基本とし、複数seedの集計では各seedを等しく扱います。
- 遺伝子交換に関する割合は期間内の分子・分母の合計から計算し、分母が0の場合は欠損とします。共有餌関連割合は時間平均を使用する場合があり、共有餌1個あたりの平均摂食個体数は共有の有無を区別します。
- `std_*` はステップログにおける集団内の標準偏差です。一方、試行間集計の `*_std` は標本標準偏差（ddof=1）、`*_n` は有効seed数です。
- 絶滅を含む試行では、個体に依存する指標の欠損と、個体数0・生存系譜数0等の実際の値を区別します。年間集計では期間の全ステップで個体群が生存していない場合に個体依存の状態量を欠損とします。
- 年別集計は `period` が0始まりで、最終年は `period=4` です。`start_step` と `end_step` は両端を含みます。
- 同一seedを対応させた比較では同じseed IDの結果を使用します。既存の基本集計自体は統計的仮説検定や信頼区間の推定を行うものではありません。
- 100ステップ窓の遺伝子提供関係の集計は年境界をまたぐ場合があります。厳密な年単位での交換回数等が必要な場合は、生ログに基づく専用分析を使用してください。

これらは基本集計の仕様です。個別の節・付録における分析対象、分母、観察期間や指標の定義については、対応するスクリプトと修士論文を参照してください。

## 6. モジュール構成

| モジュール | 役割 |
| --- | --- |
| [src/main.py](../src/main.py) | 単一seedの実行 |
| [src/runner.py](../src/runner.py) | シミュレーションの実行と結果保存 |
| [src/run_experiments.py](../src/run_experiments.py) | 複数seed実験と集計 |
| [src/simulation.py](../src/simulation.py) | 全体の処理順序、個体の相互作用と統計記録 |
| [src/environment.py](../src/environment.py) | 二次元環境、餌資源の配置と再生成 |
| [src/organism.py](../src/organism.py) | 個体・行動・ゲノム・繁殖処理 |
| [src/food.py](../src/food.py) | 餌オブジェクト |
| [src/spatial.py](../src/spatial.py) | 空間座標・距離等の処理 |
| [src/initial_placement.py](../src/initial_placement.py) | 初期配置領域の計算 |
| [src/genetic_diversity.py](../src/genetic_diversity.py) | 遺伝的多様性の計算 |
| [src/logger.py](../src/logger.py) | ステップの統計情報の記録 |
| [src/visualizer.py](../src/visualizer.py) | 静的グラフの生成 |
| [src/live_visualizer.py](../src/live_visualizer.py) | リアルタイム可視化 |
| [src/plot_from_logs.py](../src/plot_from_logs.py) | 保存済みログの再描画 |
| [src/last_year_summary.py](../src/last_year_summary.py) | 最終年の集計 |
| [src/analyze_gene_flow.py](../src/analyze_gene_flow.py) | 遺伝子提供関係の分析 |
| [src/analyze_offspring_outcomes.py](../src/analyze_offspring_outcomes.py) | 出生後の成績の分析 |
| [src/export_thesis_analysis.py](../src/export_thesis_analysis.py) | 修論用分析データの抽出 |
| [scripts/analysis/](../scripts/analysis/) | 節・追加分析ごとの入力データの作成 |
| [scripts/figures/](../scripts/figures/) | 修論用図表の作成 |
| [scripts/diagnostics/](../scripts/diagnostics/) | 診断・動作確認 |
| [tests/](../tests/) | 実装の回帰テスト・再現性の検証 |

## 7. 動作確認・過去の設定との互換性

モデルの実装を変更するときは回帰テストを使用して確認してください。修論作成時の環境にはpytestが含まれています。

```powershell
python -m pytest tests -q
```

主な個別のテストの例：

```powershell
python -m pytest tests/test_food_respawn_optimization.py -q
python -m pytest tests/test_move_optimization.py -q
python -m pytest tests/test_euclidean_memory_weights.py -q
python -m pytest tests/test_export_thesis_analysis.py -q
```

餌再生成や移動処理には、処理時間を短縮するための最適化が行われています。旧実装との照合用テストも保存されています。処理時間はハードウェア、実行環境、個体数等に依存するため、過去の測定時間を現在の環境で保証するものではありません。

場所記憶の距離評価や行動重みの調整（現在セル1.0、近傍0.5、記憶0.2）などは、単なる高速化ではなくモデルの挙動を変更する設定です。旧設定での結果が現行設定と一致することを前提としないでください。

旧実験用の設定や評価結果は現在の修論の本実験と区別し、再現には当時のコミット・設定の記録・seedを使用してください。実装の変更経緯はGitの履歴から参照できます。
