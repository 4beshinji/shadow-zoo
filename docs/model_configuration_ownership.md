# AA10-W01 configuration ownership

`methods/generators/copula/lifecycle.py::fit_generator` は、schema/config/recipe の設定 snapshot を所有する。caller が後で元の辞書、入れ子の配列・辞書を変更しても、保存設定、fit audit metadata、同一 sample seed の意味を変えない。設定変更には新しい fit を使う。この条件は fit_generator の公開 docstring にも記す。返却 fitted object は引き続き caller-owned であり、fitted 側の直接変更を禁止する read-only 契約ではない。

従来成功する設定を維持する。有限 NumPy real scalar は値と dtype を保ち、有限 real 数値 ndarray は dtype/shape を保つ所有 copy とする。tuple の設定要素も再帰 copy し、tuple を維持する。MappingProxyType は新しい backing dict 上の proxy、通常の Mapping/list subclass はその通常 interface から materialize した所有 dict/list とする。recipe の公開 top-level Mapping は従来どおり dict として一度 materialize する。UserDict の Mapping 内容は所有 dict に保存する。未知 Mapping の挙動や sandbox 安全性を認定するものではなく、items 等の通常 interface は実行され得る。

型判定は type identity と MRO identity を使い、caller-defined metaclass equality/hash による native 型の偽装を認めない。任意 object、object/complex array、非有限値、循環参照、exact str/np.str_ 以外の key を、generic deepcopy や文字列・数値変換で設定として通さない。JSON roundtrip、dtype の正規化、v2 codec の緩和、来歴情報の推定は行わない。trained model/head は同じ実体を保持し、状態隔離・read-only 能力は AA10-W02 の契約に従う。

empirical 正本は既に検証済み params と rounding を deepcopy する。今回その全 bytes を保持し、元 params/rounding/member 変更後の model params/digest、同 seed 出力を新たに確認する。records の表値は既存 table の許可値検査に従う。任意 object の deepcopy が成功することを安全性の根拠としない。learning.py の互換 facade と Z03 の追記も保持する。

r1 の非公開候補は、既存の NumPy/tuple/proxy 設定を拒否する差と、metaclass equality による型偽装を独立 review で指摘された。r1 を公開・統合せず、当時の source/hash/検証結果を履歴として保存する。r2 では型の互換性を回復したが、exact np.str_ の range key の既存成功経路をなお拒否したため、r3 でこの key を型変換せず保持する。r3 は全 concrete control と source 差に review を結び直す。r1/r2 の合格 fixture を r3 の全面承認として流用しない。

native fit/sample 数式、乱数順序、empirical 全実装、返却 field/署名、source/hash guard を保持する。sample は保存設定/audit に履歴を書き込まない。有限人工 fixture の exact state/frame/RNG 回帰であり、全 backend、privacy/DP、大会性能を認定するものではない。新 fit に所有 copy を適用し、旧 state/receipt/checkpoint/run root/anchor は自動書換しない。旧 run は元 source/lock、新 source は新 root/anchor と source-bound review を使う。
