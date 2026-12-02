# 単独 wheel 実験の実行確認 — 2026-10-20

公開前の確認として、切り出したプロジェクトから wheel を作成し、新しい Python 3.11.11
環境へ uv で固定依存とともにインストールしました。実行 cwd はプロジェクトの外です。
`PYTHONPATH` は空にし、`shadow_zoo.__file__` が新環境の site-packages 内にあること、
`pwscup` が import できず、親ワークスペースが `sys.path` にないことを確認しました。
wheel SHA256 は `8073664c39acdff0b6680b015365bfaac989f71fcebc0f9e996ad61deb48658c` です。

単一 worker、BLAS/OpenMP 各 1 thread で、収録済みの固定 seed 合成設定を実行しました。
`--until predict` で予測を保存し、同じ command で採点まで進め、その後 plan anchor を
指定して再開しました。予測・採点・seal を含む保存済み JSON は再開前後で byte 一致しました。
再開時に追加される `invocations/` の実行履歴は、この不変比較から区別しています。

| 設定 | 保存された予測 artifact | 採点 report | 結果 |
|---|---:|---:|---|
| `synthetic_mia` | 42 | 1 | 完了・再開一致 |
| `synthetic_aia_numeric` | 42 | 1 | 完了・再開一致 |
| `synthetic_aia_categorical` | 42 | 1 | 完了・再開一致 |

各設定は train 256 行・test 128 行の独立合成 fixture で、member 16 行、background 32 行、
fit/calibration/evaluation 各 2 episode、7 加工・生成 family を使います。
MIA は 7 攻撃、数値・カテゴリ AIA はそれぞれ 3 予測方式です。
この確認は単独配布での入力生成・予測・採点・再開の動作確認です。
実データ上の攻撃性能、公式大会 score、プライバシー保証を示しません。

## 設定と report の同一性

- `synthetic_mia`: config `2e58a64a742a25dfee96da53159179108194a4a743bd33883ebf4d1780cabcaf`、report `3619cefed7395b8a8e444befe0c3888c4f714558011699a55abc7beaba13c073`
- `synthetic_aia_numeric`: config `aee17512e247a4ebbd758b304ce6dc51c03ce7a2f799a632a56bf4b5586c2b9d`、report `7041bd0b2ab5ec76b629ae2ce82fa80080cfbfd8ef5e876aaf050c841dcba76d`
- `synthetic_aia_categorical`: config `1affced909caa0c8afeb6cc19ec34789920741f4f13f892a972b78201e0ab1da`、report `e96da9cfdb53fdeac346bd1c120047cba7c79b21f3ad4aba14a541f67a459a89`

raw の予測・truth・run output はリポジトリへ収録していません。

## 再実行

source checkout では `export UV_PYTHON_PREFERENCE=managed` を設定し、
`uv sync --locked --group dev` 後に、例えば次を実行できます。

```sh
export UV_PYTHON_PREFERENCE=managed
uv run shadow-zoo run --config examples/synthetic_mia.json --output /tmp/zoo-mia --until predict
uv run shadow-zoo run --config examples/synthetic_mia.json --output /tmp/zoo-mia
```

数値・カテゴリ AIA は config を `examples/synthetic_aia_numeric.json` と
`examples/synthetic_aia_categorical.json` に置き換え、それぞれ新しい output を指定します。
wheel 単独環境では checkout の外で `python -m shadow_zoo run` を使い、config は外部 path
で渡しました。依存整合検査 `uv pip check` も成功しています。

今回の実行対象は `5ec033a` の実装です。接続票・文書メタデータの整理は
[現行 fixture の再監査](fixture_review_20261020.md)に記録しています。

## 全体テストの最終結果

ソース版・installed wheel 版ともに、全 8,059 件について 8,056 成功・3 skip・0 失敗です。
skip はこの実行環境で bubblewrap の network/PID namespace が利用できない隔離関連ケースです。
これは通常実行の成功と区別し、隔離動作の成功とは報告しません。

各版を 7 バッチに分けて実行しました。途中で旧 catalog hash とテスト用環境変数の
固定に関する 2 ケースを修正し、そのケースから未実行の suffix（104 件・127 件）を再実行しました。
収集した全 unique node の最終結果を照合し、抜け・重複のない全件カバーを確認しました。
runtime/seed の関連 133 件も独立して成功しています。

公開 wheel と全体テスト対象 wheel の全 Python module bytes は、ソース版と一致します。
差分は README の実行環境設定を含む distribution metadata で、公開 wheel 自体でも
上記 3 実験を別の新環境で完了しました。source closure SHA256 は
`de658cb38b221f828e91712c7bfd788936e110e71f0b6e01c6c4ab446dec6e2b` です。
