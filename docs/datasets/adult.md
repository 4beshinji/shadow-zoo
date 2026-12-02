# Adult: 公式配布とZoo unique-record表

`adult` version `1` と `adult_projection` version `1` のデータカードである。
既存ZIP・過去runの記録・手作りfixture・現sourceの静的照合を区別する。
この文書はloader、分割、重み、method、凍結runを変更せず、実データを再downloadしない。
Adult専用読込は汎用 `csv` / `csv_v2` と別の枝であり、csv_v2の意味sidecarやstrict
header/lexeme検査がAdultへ自動適用されたとは扱わない。

## 出典・版・権利

Barry Becker and Ronny Kohavi (1996), **Adult**, UCI Machine Learning Repository,
DOI [10.24432/C5XW20](https://doi.org/10.24432/C5XW20)。
[UCI配布ページ](https://archive.ics.uci.edu/dataset/2/adult)は1996-04-30の寄贈、
1994 Census由来、14特徴とincome標的を説明し、CC BY 4.0を表示する。
利用時は[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)に従う帰属と変更表示を保持する。
これは全ての元収集行の同意・真正性・人物独立性の認証ではない。

このカードが同定する実データ版は、既存の
PR-A05取得台帳（親ワークスペース資料、未同梱: `../../../../manifests/pwscup2026/paper_external_adult_asset_20261007.json`）
にある2026-10-07資産である。配布URLは
`https://archive.ics.uci.edu/static/public/2/adult.zip`。
元ZIPは620,237 bytes、SHA-256
`7537312dd56c2b98035880805ce99e68183a30ee468aa5329d6df0fbb3cc21bb`。
元取得の正確なUTC時刻・出版社のrelease tag・署名はunknownであり、日付やDOIを
ファイルの不変版保証にしない。hashはローカルbytesの同定値で、出版社署名ではない。

既存ZIPを今回再hashし、次のmember bytesを確認した。個票は公開しない。

| ZIP member | bytes | SHA-256 |
| --- | ---: | --- |
| adult.data | 3,974,305 | `5b00264637dbfec36bdeaab5676b0b309ff9eb788d63554ca0a249491c86603d` |
| adult.test | 2,003,153 | `a2a9044bc167a35b2361efbabec64e89d69ce82d9790d2980119aac5fd7e9c05` |
| adult.names | 5,229 | `c248284c0b5de30c9e1958d6cdd168a34a654758b620e68f46aefa83fc0a576a` |

[原adult.names](https://archive.ics.uci.edu/ml/machine-learning-databases/adult/adult.names)
の取得済みbytesはZIP内adult.namesと同一である。現在の配布ZIPが常にこのhashを持つとは
主張しない。ZIP内のIndexとold.adult.namesは使用memberではなく、取得票で別hashを保持する。
UCI landing pageの確認と、元データ版の同定は別の証拠である。
今回のlanding pageは2026-10-19T07:58:33Zに取得した318,418 bytes、SHA-256
`f533802b06c1cdbd15bc379b75c41bcfd87a4c062706ccd0a8b9c23c31c1e05a`で固定した。
このHTML取得時刻は2026-10-07の元ZIP取得時刻ではない。

## 件数は段階と証拠範囲を付ける

原adult.namesはMLC++ GenCVFilesによる2/3・1/3の元分割と次の件数を説明する。
unknown除去はそこで報告された分類benchmarkの条件であり、Zooの処理ではない。

| 段階・根拠 | train | test | 合計 | このカードでの扱い |
| --- | ---: | ---: | ---: | --- |
| 元配布の説明（adult.names） | 32,561 | 16,281 | 48,842 | 配布元の記載 |
| unknownを除去した条件（adult.names） | 30,162 | 15,060 | 45,222 | 配布元の別前処理条件。Zooは採用しない |
| 既存Zoo runのparser後frame | 32,561 | 16,281 | 48,842 | 2026-10-12のplan記録。物理行数ではない |
| 同runの全15列dedup除去 | 24 | 28 | 52 | trainを先に保持したnormalized recordの除去数 |
| 同runのdedup後 | 32,537 | 16,253 | 48,790 | 過去runの観測値。現151による再実行値ではない |
| 任意projection後の実データ件数 | unknown | unknown | unknown | この単位では実データprojectionを実行していない |
| 現151での実データ全段階件数 | 未再計算 | 未再計算 | 未再計算 | source静的照合とtoy検証を実データ実行に置き換えない |

過去runは `shadow-zoo-adult-20261012-r1` の凍結planを参照し、
互換性記録（親ワークスペース資料、未同梱: `../../../../manifests/pwscup2026/shadow_zoo_adult_compatibility_20261012.json`）
と元PR-A05受入（親ワークスペース資料、未同梱: `../../../../manifests/pwscup2026/paper_processing_adult_acceptance_20261007.json`）
の件数とも対応する。旧sourceのdeduplicateはtrain/test固定順、現sourceは入力partition順であり、
現load_adultはtrain→testの順で作る。同じ意味の保持順だが全module bytesが同一とはしない。
現load_adultとrecord_hashesの計算ASTは過去snapshotと一致し、projectionはその旧snapshotにはない。
照合した現151のdatasets.py全体はSHA-256
`e18724e75a680f4fb291ad7eaa6ff886bd96f530f8b94e63659dae5d74dd03f5`である。

取得台帳の内訳はtrain内24、test内5、trainに既出のtest値23で、当該資産でtest除去28となる。
原adult.namesのduplicate/conflicting件数6は別の記述であり、Zooの52件と同じ規則・対象とは
確認できない。48,842から6を引いてZoo件数を推定しない。
将来別ZIPを使う場合の実件数欄は、そのbytesと新runで計算するまでunknownにする。

## 現loaderの15列と変換

列順は `age, workclass, fnlwgt, education, education_num, marital_status,
occupation, relationship, race, sex, capital_gain, capital_loss, hours_per_week,
native_country, income`。配布辞書のハイフン名はこの固定schemaのunderscore名へ対応する。
numericは `age, fnlwgt, education_num, capital_gain, capital_loss, hours_per_week`、
残り9列はcategoricalである。この分類はZooの計算契約で、測定尺度・取得時刻の証明ではない。

`load_adult` は指定ZIPの原bytesを一度読み、`adult.data` / `adult.test` を
`pandas.read_csv(names=ADULT_COLUMNS, skipinitialspace=True, comment="|")` で読む。
test先頭commentや空行はparserの規則に従う。`income.str.removesuffix(".")` は
income末尾のperiodを一つだけ除去する。他列のperiodや一般の空白を一括清掃せず、
double periodなら一つ残る。literal `?` はcategoryとして保持し、unknown行の除去・補完をしない。
これは任意のNA tokenを許可する意味ではない。pandas既定NA処理後の欠損は既存validateで拒否する。

全列を検証後、schema順の全15値から行JSONのUTF-8 bytes
（`ensure_ascii=False, separators=(",", ":")`）のSHA-256を求める。
このIDはparser後の正規化値に依存し、原CSV lexemeをlosslessに保存したIDではない。
incomeとfnlwgtもIDに含む。先頭の同値recordをtrain→test・各元frame順に保持する。
testは重複除去により変わるため、元の分類benchmark splitを全件保存した表とは呼ばない。
`profiles.raw_rows/retained_rows/removed_exact_records/original_source_positions` は
段階別件数とparser後・正規化frame内の0始まり保持位置で、CSV物理行番号ではない。
削除行の対応や頻度の復元には元bytesと再計算又は別の完全な私有row mapが必要である。

`fnlwgt` の原辞書上の意味はfinal weightである。現Zooでは通常の可視numeric特徴かつ
完全record IDの一部であり、sample weightやscore weightへ自動採用しない。
重みを用いる別の研究では母集団・正規化・利用箇所を別契約として宣言する。

## projection同値とfull-source ID

Q02-W01の**手作り**fixtureはtrain4行/test4行からtrain3行/test2行を保持する。
trainの位置 `[0,1,3]` とtestの位置 `[1,2]` は人工例で、UCI実データの位置ではない。
人工train第0・第1行はfnlwgtだけが101/999999で異なり、age=31、income=`<=50K` は同じである。
`columns=["age","income"]` へのprojection値は両方 `(31,"<=50K")` でも、全15列のsource IDは
異なるまま二行を保持する。incomeだけ違う人工test行も別source IDとして残る。

人工train元位置0（fnlwgt=101）のprojection前full-source IDは
`8823a2674f60319881254f47f8e068f1cfde1cc9ab996437ece781d50d6c28b7`、
元位置1（fnlwgt=999999）は
`71ad8789b7c94dfe734de6f34b40433b164a45e826e03ead975796211ac557fc`である。
両IDは手作り全15列の正規化値JSONから得た値で、UCI実人物のIDではない。

`load_adult_projection` は完全表をload/dedupしてから列を選び、再dedupしない。
full-source ID・保持順・profiles・ZIPのloaded_source_hashesを引き継ぎ、
`identity_scope=complete_normalized_source_record_not_projected_values_or_person` を記録する。
同じ可視値になったことは同じ人物・同じ完全recordを意味しない。
再loadでの一致とZIP commentだけを変えた際のarchive hash変化も人工fixtureの既存回帰で確認済みである。

## Q08来歴・A09推定対象への対応

このカードはPR-A05取得台帳と実archive/member hashをQ08へ渡せる取得版として対応づける。
legacy Adult loaderが `dataset-provenance-v1` graphを発行した、又は今回manifestをvalidateしたとは
扱わない。Q08の既存manifest ID・transform IDはunknown（未登録）であり、架空nodeを作らない。

| 既存根拠 | Q08登録時の対応 | 現在の境界 |
| --- | --- | --- |
| UCI URL/DOIとPR-A05取得票 | distributionのdistributor/doi/urlとevidence refs | 正確な元取得UTC・release_idはunknown |
| 上記ZIP/member bytes | kind=archive/memberのartifactとroot-relative reference | memberはauthorized root内へ実materializeしてbytes照合する。ZIP fragment文字列で代用しない |
| adult.names/権利記録 | schema_dictionary/license artifactとsource refs | 既存CC BY4の出典を保持し、hashだけで権利を認証しない |
| 読取/period正規化/dedup/projection | ordered transformations、actual code/helper revision refs | 宣言graphと実変換実行の証拠は別 |
| profilesと元bytes | 私有row_map/identity_map、A09のstage/count/position参照 | 既存profilesにremoved-to-retained完全mapがあるとはしない |
| loaded_source_hashes | 実読込原ZIPのSHA対応 | AdultのZIP receiptをCSV-role検証済みと読み替えない |

Q08登録時には実artifactのauthorized roots、出典/権利資料、同じgraph node、実transformの
source/helper/lockを別途明示する。現Q08 validatorの `loaded_csv` はcallerが読んだCSV bytesであり、
ZIP直接入力の検証APIではない。必要な形式接続を別に実装・検証するまで、現Adult adapterへ
Q08-W02を接続したという記録は作らない。A09 lineage契約（親ワークスペース資料、未同梱: `../../../../docs/pwscup2026/protocols/zoo_dataset_estimand_lineage.md`）
ではraw頻度rowとunique完全recordを別のestimandとして記述し、元multiplicityの喪失を明示する。
Q01v2の意味sidecarはこのAdult枝ではnot_applicableで、未取得のperson/visit/観測時刻はunknownのままである。

## 利用scopeと再計算に必要なもの

この表のsplit/source IDは同じ一つのcorpus内の正規化recordの区別である。
人物・世帯IDはなく、人物非交差、独立な母集団draw、survey代表性、既存分類accuracyとの
同条件比較、臨床的意味、形式的privacy保証を示さない。incomeも含む15列recordのgameと
14特徴からincomeを当てる分類benchmarkは情報予算が異なる。

再計算時は、ZIP全体/memberのhashとbytes、names/権利取得票、実source/helper/pandas lock、
schema/列順、全stage件数、parser位置、私有row対応、projection列を新runへ固定する。
元bytesからtrain/testの各parser frame→period正規化→train優先dedup→projectionを再構成し、
件数差の理由と原parser位置へ辿れるようにする。過去plan/source/sealは書き換えない。
この文書作業の検証は原辞書・既存profiles・人工期待表・現151 sourceの静的照合であり、
新たな実コーパス解析、method接続承認、モデルfit又はbenchmark性能評価ではない。
