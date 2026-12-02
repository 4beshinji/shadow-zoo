# AA08-W01 canonical implementation revision 1.0.1

この修正の正本は `methods/generators/empirical/lifecycle.py` であり、`IMPLEMENTATION_REVISION="1.0.1"` と変更後の source hash を結ぶ。現在の所有権指示に従い `learning.py` の互換 facade と Z03 追記は全 bytes を保持する。従って `default_learning_registry()` の既存 adapter version は `1` のままである。以前の非公開候補が adapter version を `1.0.1` とした事実と、今回の implementation revision は区別する。旧候補の adapter 変更へ与えた監査を今回の変更へ流用しない。

開始 source には共通 mechanism/rounding validator と RNG 前の未知 mechanism 拒否が既に存在する。今回の残差は欠落 schema/params/covariance、誤構造、未定義又は非文字列 mechanism、無効 rounding、非数値/shape/非有限/非対称/非 PSD covariance を `InputContractError`（`ValueError` 互換）で sampling 前に拒否すること。native metadata の型を conversion hooks より前に検査する。未知入力を bootstrap へ変換しない。

有効な native v1 state の四機構、先行 row 抽出、marginals の列順抽出、copula の rank/(n+1)、normal 変換、covariance+jitter と inverted_cdf quantile、rounded_bootstrap の丸め、最後の table validate は保存する。pandas fit の object 列に残る exact np.str_ は既存出力互換のため許す。任意の str subclass、配列 covariance、numeric string を有効な native state として追加承認しない。

model.seed は sample 計算で使わない既存 field の存在だけを確認する。sample 引数 seed は従来どおり NumPy へ渡す。署名・issuer・乱数の秘密性・独立性や完全な provenance state を認証する処理ではない。AA08-W02 の trained head、O10-W02 の fit minimum/count-before-seal、AA10 の所有権拡張をこの単位へ追加しない。

旧 run/checkpoint/receipt/anchor は元 source と lock で再開する。registry version が同じでも変更 source bytes は新しい run root・anchor・source-bound review を要求する。旧 hash guard を緩めず、旧票・旧 run を書き換えない。有限の人工 fixture の値/順序/RNG trace 回帰と、全入力/backend の再現性や privacy 性能は区別する。

配布packageは現在0.1.0の未release作業treeであり、この票のimplementation revision 1.0.1と区別する。
