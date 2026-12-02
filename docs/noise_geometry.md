# 最近傍境界と左右極限の独立fixture（N03-W01）

これは Zoo 独自の既存 distance/KDE/LRA と point AIA の有限数値契約である。原典は `themes/N.json` の N03-W01 と、その指定を実装した現在の `tabular.py`、`preprocessing.py`、`methods/aia/tabular/point.py`。論文再現、研究性能、医療的意味、実人口への一般化を主張しない。計算本体・公開API・引数・結果・default・guard は変更しない。

B固定のencoded座標でquery q、donor r_j(t)=a_j+t v_j の二乗距離 D_j を用いると、D_j−D_l=A t²+B t+C で、A=||v_j||²−||v_l||²、B=2[(a_j−q)·v_j−(a_l−q)·v_l]、C=||a_j−q||²−||a_l−q||²。raw座標で展開する場合はnumericのSD逆二乗重みを内積に含める。単根でも第三行がより近ければ最近傍の境界ではない。重根は通常順位を交換せず、ちょうど根だけの tie 応答は左右極限と別である。A=B=C=0 の恒等tie、A=0 の一次式も二次式の解法へ無条件代入しない。

主fixtureは q=0、B.x=[4,4]、r1.x=1+t,y1=0、r2.x=3−t,y2=10。Bだけからfitし平均4、ddof0のSD0をscale1とする。MIAはxだけのschema、AIAは既知xと隠れtarget yのschemaを別に使い、queryにyを渡さない。t=1±epsilon と1、epsilon={1e−4,1e−6,1e−8}、float64、式比較の絶対許容差1e−12を固定する。

|量|左側|境界|右側|
|---|---:|---:|---:|
|release k1 numeric AIA|0|0|10|
|release k2 mean|5|5|5|
|MIA background距離−release距離|3−t|2|1+t|

距離は二乗値でなく Euclidean。donor入力行を逆順にしても、encoded donor→target type/repr の正準tie規則により結果は同じ。targetを双方7に替える対照では応答の跳びはない。

固定 h=.75 の KDE は f_h(q;R)=sum(exp(−||q−r||²/(2h²)))/(n(h sqrt(2pi))^D)。log density ratio は連続、主fixtureの境界値は6/h²。距離の左右偏差はepsilon、対称な密度の偏差は二次で縮む。epsilonを順に縮めて比較し、最終偏差と独立log-sum-exp式を別々に確認する。

LRA k1 は選ばれた donor j に対し log((n_B+K_h(r_j−q)/f_B(r_j))/(n_B+1))。主fixtureでは境界でdonor自体が同座標2になり、非対称Bでもbaseが同じであるため跳びを主張しない。別対照 r1=−1−t,r2=3−t,q=0,B=[4,4],h=.75 はt1にdonor−2/+2。base_- とbase_+ のlog差は−16/h²で同値ではない。左極限はlog((2+exp(16/h²))/3)、右極限0、正準tieは負donorの左値。左右の有限epsilon値も各自の選択donorから独立に式を評価する。LRAの跳びだけで不具合とせず、KDE連続性と区別する。

追加の解析対照は D_j−D_l=t² の重根、および主fixtureへ固定donor .25 を足した隠れたpairwise root。これらは境界式の意味を確認し、性能改善をassertしない。実装のtieに新しい近似許容幅を加えない。

依存版、source、各fixtureの実値と設定は実行前の票別source-bound reviewに固定し、変化時は再照合してから実行する。既存frozen run/receipt/source/lockにfixture結果を流し込まず、新しい出力rootを使う。今回の文書・fixtureは方式接続承認ではなく、元監査の再認証もしない。背景標準化を別の式に置換しない。旧artifact不足情報を創作しない。
