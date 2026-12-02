# Gaussianノイズの主張と仮定（N09-W01）

原典は `themes/N.json` N09-W01、`docs/pwscup2026/reviews/zoo_independent_20261018/N.md` のN09と WP-manuscript_claims-01 の明示された数学的仕様である。これは独立に導出する理論・有限fixtureで、既存方式の再実装や学習・selector・Monte Carlo・公式スコアの実行を含まない。各主張を次のように区別する。

|claim|対象と仮定|証拠の種類|
|---|---|---|
|固定window attackはノイズで非単調になり得る|固定されたr,a,b、正規加法ノイズ|CDF解析式と独立数値積分|
|位置識別のAUCは下がる|二つの固定平均、共通分散、最適方向|解析式と有限式確認|
|最適ROC包絡線は改善しない|joint独立性、truth共通kernel、randomized attackを許す|シミュレーション可能性の証明|
|相関例は上記条件を満たさない|TのみとZは独立、RはZに依存|実数法則の記号式と別の有限dtype対照|

固定windowのscoreは1{|x+sigma Z|<r}、Z~N(0,1)。sigma>0 では −r<x+sigma Z<r を (−r−x)/sigma<Z<(r−x)/sigma へ変形するので p_x(sigma)=Phi((r−x)/sigma)−Phi((−r−x)/sigma)。T1を位置a、T0を位置bとし、binary scoreのtieを半分数えると AUC=p_a(1−p_b)+[p_a p_b+(1−p_a)(1−p_b)]/2=.5+(p_a−p_b)/2。φを標準正規密度とすると ∂p_x/∂x=[φ((r+x)/sigma)−φ((r−x)/sigma)]/sigma<0（x,r>0）。従って0<r<a<bなら有限sigmaで p_a>p_b、sigma↓0とsigma↑∞の双方で差は0。従ってある固定attackの曲線は単調ではないが、山の一意性は証明しない。a=bなら全sigmaでadvantage0。

r<aは小ノイズの両確率0の条件である。0<a<r<b（a1,r2,b3）はsigma↓0で差1となる条件外対照。x=rではstrictwindowのsigma0答は0だが、sigma↓0の確率極限は1/2。この区別を消さず、sigma0を分母へ代入しない。位置識別では独立なclass drawの差がN(Delta,2sigma²)なので、その差が正となる確率から式を得る。独立のlocation scoreは Delta>0 に対し AUC=Phi(Delta/(sqrt(2)sigma))、sigma>0で減少し、sigma↓0で1、sigma↑∞で1/2。Delta0のAUCは全域1/2。

W_sigma=(V,R+sigma Z)、Zがjoint(T,R,V)と独立な標準正規とする。0<=sigma1<=sigma2なら、W_sigma1を入力としてVを保持し、独立な E~N(0,sigma2²−sigma1²) を第二成分へ足すtruth共通Markov kernelが W_sigma2 の条件付き周辺分布を再現する。このkernelの後に任意の高ノイズattackを置けば低ノイズ観測から同じROC点を得る。randomized attackを許すため最適ROC包絡線は高ノイズで改善しない。これは同一Zを使う実際のtrajectoryがMarkov連鎖になるという主張ではない。必要十分条件一般や、経験的higher-quantile校正のTPR/FPR保証も導いていない。

条件外例はT~Bernoulli(1/2)、Z~N(0,1)かつT独立Z、R=(2T−1)Z、補助可視情報Vは定数とする。sigma0ではRの二条件付き法則は同じ標準正規なので識別不能。sigma1ではT0が0、T1が2Zであり、実数法則ではZ=0は確率0、exactzeroで完全識別できる。Zはjoint(T,R)から独立でないため定理への反証ではない。実数の零確率事象をfloat実装の成功率へ置換しない。

有限dtype fixtureは別の反例範囲を持つ。実数2^−150は非零だが、入力Zを先にbinary32のround-to-nearest ties-to-evenへ丸めると0になる。testではstructでこの入力丸めを行い、binary64へ戻してから2倍するため結果0であり、全演算binary32の検証ではない。一方、真の2Z=2^−149を最後に一度だけbinary32へ丸めれば非零となる。処理順を混同しない。tolerance .1 はZ=.01のT1観測 .02を零扱いする。これは有限表現・別classifierの性質であり、上の実数法則の完全識別を検証したことにはしない。

実行前にr=.5,a=1,b=2,sigma={.5,1,2}、CDF、Gaussian PDFの区間[−r,r]独立composite Simpson積分4096分割、許容差1e−10を固定する。追加設定は極限近似sigma1e−5/1e5、location Delta2とsigma1e8、r>a対照、分散加法恒等式である。これらの有限確認と解析証明を同一の実験性能値として扱わない。丸め・積分誤差とMonte Carlo変動を定理反証にしない。

既存API/値/default、frozen run/source/lock/checkpoint/receipt/sealを保持する。新fixtureは新rootへ出し、旧artifact不足情報の推測補完や再署名・再採点を行わない。source/依存/全設定のhashは実行前に束縛し、変更時は再照合する。今回の文書完成は方式接続承認ではない。仮定の異なる主張にはclaim種別、分布、独立性、解析値か測定値かを必ず併記する。
