# 本実験20条件・200試行の比較分析

この分析は、保存済みのCSVだけを使用する読み取り専用の処理です。シミュレーションの再実行や生ログ・設定の書き換えはしません。
対象は空間2条件（random/patch4）×季節2条件（constant/seasonal）×遺伝子交換5条件、各seed 0〜9の20条件・200試行です。資源供給は0.02、期間は5年（18,250step）です。

## 実行コマンド（リポジトリのルートから）

最初に200試行を検証します。

```powershell
python -m pytest tests/test_analyze_main_experiment.py -q
python src/analyze_main_experiment.py --validate-only
```

完全性を確認したら、CSV集計とグラフを生成します。

```powershell
python src/analyze_main_experiment.py
```

CSVだけ欲しい場合は `--skip-plots` を指定します。無効・欠損の試行があると既定ではエラーになりますが、理由は `validation.csv` に保存されます。探索目的で部分データを分析する場合だけ `--allow-incomplete` を指定してください。

## 入出力

入力フォルダ：`results/experiments/main_experiment_20/{spatial}/{constant|seasonal}/{exchange}/seed_{N}/`

各試行の `config_used.yaml`, `summary.csv`, `aggregate.csv` と、下層 `seed_{N}/log.csv`, `lineage.csv` の存在を確認します。設定ファイルが対象条件・No.10・seed・5年間に合致すること、aggregateが全18,250stepを持つこと、最終年が完全であることを検証します。

分析結果は `results/analysis/main_experiment_20/` に出力します。元の試行フォルダとは別で、`.gitignore` によりGitで追跡されません。

| 出力 | 内容 |
| --- | --- |
| `validation.csv` | 200試行の検証結果、欠損や不一致の理由 |
| `last_year_by_seed.csv` | seedごとの最終年指標 |
| `last_year_by_condition.csv` | 条件ごとの最終年平均、標本標準偏差、有効seed数 |
| `daily_by_condition.csv` | 日単位での推移（平均・標準偏差・有効seed数） |
| `paired_environment_contrasts.csv` | 同じseedで4パッチ−ランダム／季節あり−なしの差 |
| `figures/timeline_*.png` | 4環境パネルの5年間時系列グラフ8種類 |
| `figures/final_year_*.png` | 最終年の20条件比較ヒートマップ8種類 |

## 指標の注意点

- 遭遇機会：`gene_exchange_eligible_count / birth_count`。交換イベント：`gene_exchange_event_count / birth_count`。実効交換：`gene_exchange_effective_count / birth_count`（実際に1bit以上変化した出生）。
- 日次の比率は各seedの10step分の件数を合計してから計算します。分母が0の場合は未定義（NaN）とし、0%とはみなしません。
- 最終年は既存の `summary.csv` の `*_last_year` 列を使用し、seedを反復単位として平均・標本標準偏差を計算します。
- 固定交換・交換なしの条件では、ゲノム由来交換形質の平均は実際の固定確率・交換割合ではないため、交換形質比較から除外します。交換形質グラフは進化可能2条件のみです。
- 全滅後の形質・遺伝的多様性は0ではなく未定義として扱います。最終時点で絶滅したseedは集団依存指標から除外するので、生存seedだけに偏る可能性があります。有効seed数と個体数も併記してください。
- 対応seedの差は記述統計です。自動的な有意性・因果性の主張はしません。

GitHubには200試行の生ログがないため、ローカル実データでの検証はこのPRに含まれません。実行後、まず `validation.csv` のinvalidが0であることを確認してください。
