# Dense one-hot距離とKDEの回帰契約（I09-W01）

原典は `themes/I.json` I09-W01 と WP-score_semantics-04 track G、実装対象は現在の `preprocessing.py` と `tabular.py`。既存dense API/値/default/guardは保持し、sparse表現や重み付きmetricへ暗黙移行しない。AC04/AC10/J10の実装をこの独立trackの着手条件にせず、logistic・group・k-localityの異なる契約を統合しない。今回のfixtureは方式接続承認や旧監査の再認証ではない。

Bだけでnumeric meanとddof0 SDをfitし、SD0はscale1。categoricalはBで観測したsorted levelと一つのunknown binへ写す。二行の二乗距離は sum_numeric((x−y)/SD)^2 +2×encoded categorical mismatch列数。二つの未観測値U,Vは同じunknown binなので寄与0、known–unknownは2であり、元の文字列相違の個数とは区別する。

有限fixtureのBはx=[0,2], c=[A,B], d=[X,Y]、queryはx=[0,2,3,4],c=[A,B,U,V],d=[X,Y,U,V]。numeric mean1/SD1、D7で、全16組を独立の期待encoded行と照合する。別対照の10 categorical mismatchは20、一numericの100 SD差は10000。同じデータを見てカテゴリ寄与が常に優勢とは結論しない。B.x=[5,5]はquery5/105を0/100へ写すscale1の対照。

次は学習済み辞書に架空のB未観測levelを挿入する試験ではなく、明示的な数学的array fixtureである。B=[[0],[2]],S=[[.5],[1.5]],Q=[[0],[1],[3]] にのみ5本の零列を追加してD1→6とする。nと全pairwise距離を保持し、固定h=.75なら

log f_h(q;R)=log(sum exp(−d²/(2h²)))−log n−D log(h sqrt(2pi))。

同じD,hのlog density ratioではnormalizerが取消される。local influenceの各項 log((n_B+K_h(r_j−q)/f_B(r_j))/(n_B+1)) でも同じnormalizerが取消されるので、k1/k2双方で零列追加前後の期待値は不変。query1の距離tieはlexicographic donorの正準順を保持する。独立exp/log式と既存計算出力の比較はrtol=atol=1e−12。

一方 normal-reference h=(n_B(D+2)/4)^(−1/(D+4)) はD1で1.5^(−.2)、D6で4^(−.1)。この再計算を固定h試験と分け、h変更後のlocal influenceをそのhの独立式と照合する。距離が変化していなくても帯域由来のscore差はあり得る。normalizer単独の効果、mismatch列数、numeric差、D、帯域は別の原因として報告する。

Dense float64配列のpayloadは8nD bytesで、n7,D11なら616 bytes。これはpeak RSSではない。Gaussian helperのquery blockは128×D、referenceはn_R×D、pairwise一時配列は最大128×n_R（各float64）で、同時に入力/encoded複数表・logsumexp・並べ替え・累積配列等が存在する。local influenceはqueryblock×n_S距離、選択queryblock×k、base n_Sを持つ。全processのRSSを8nDだけから推定しない。

将来のn,D series測定は新しい固定runで、入力生成・dtype・n_B/n_S/n_Q/D・128block・k・h・依存版・source・実worker数・warmup/測定区間・peak RSS取得法を先に登録する。CPUは独立task数と測定メモリで調整し30以下、BLAS/OpenMPはworker当たり1、available memoryを8GiB以上残す。GPUを使う別測定は実device/小tensor実行を確認して通常1process。今回このRSS series/GPU/速度比較は実行していない。

資源不足はblock/batch/concurrencyの調整理由であり、方式の研究価値の否定ではない。方法catalogに数値的保持上限を置かず、新機構は既存方式の失敗を着手条件にしない。sparse化や重み変更は別の明示方式/versionとしてsource監査と同値性・数値・資源の必要検査後に扱う。旧frozen run/receipt/source/lockへ新しい設定や結果を挿入せず、不足するraw値・支持・独立性を推測しない。
