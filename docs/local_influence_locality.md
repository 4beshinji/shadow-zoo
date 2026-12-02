# Local-influence row count and distance ties

This document records the existing Zoo fixed-bandwidth local-influence contract.
The independent finite fixtures are in `tests/test_local_influence_locality.py`.
Their scalar Gaussian-mixture expectations come from the retained J10-W01 oracle
in `tests/oracles/density_scalar.py`, using standard scalar arithmetic rather than
production KDE, distance, cumulative-sum, or ranking helpers. This is an estimator
adaptation contract; these fixtures do not certify reproduction of an original
research pipeline or establish membership-inference performance.

Let the background reference be the multiset R with n rows, the release be the
multiset S with m rows, and the query be x. Preprocessing and positive bandwidth h
are fixed while comparing R with R plus one additional row x. For each release
row s, the contribution is

```
log(f_(R+[x])(s)) - log(f_R(s)).
```

Both densities are the literal normalized Gaussian mixtures, with n+1 and n
rows respectively. The score I_k(x) sums these contributions over k selected
release rows. k changes the number of terms from S; it does not change n, add x
multiple times, count distinct individuals, or estimate an effective population
sample size. Duplicate release rows remain separate terms. Their identical
contributions are added repeatedly. Duplicate reference rows also remain rows,
and their n affects the add-one normalization.

Selection uses squared Euclidean distance in the encoded feature coordinates.
Before stable distance sorting, release rows are sorted lexicographically by those
coordinates. Original release row order therefore does not resolve a distance
tie. Identical encoded rows can exchange order without changing the score.
Lexicographic order is a coordinate convention, so a reflection can change which
row is selected at a tied cutoff. This convention is retained for the existing
mechanism; fractional treatment of boundary ties is separate J07-W02 work.

For R={0}, x=1, h=1 and S={0.6,-0.6}, the two contributions have kernel-to-base
ratios exp(0.1) and exp(-1.1). Thus

```
I_1 = log((1+exp(0.1))/2) > 0
I_2 = log((1+exp(0.1))*(1+exp(-1.1))/4) < 0.
```

A larger k can reverse the score sign. A monotonic increase in score, attack
accuracy, or research value is not an acceptance condition.

For x=0, R={-1}, S={-1,1}, h=1, k=1, the lexicographically first tied row is -1:

```
I_1 = log((1+exp(-0.5))/2).
```

After reflecting R, S and x, the selected encoded row is again -1, which now has
a different background density:

```
I_1(reflected) = log((1+exp(1.5))/2).
```

These values differ. In the separate fixture without tied distances, common
translation and reflection preserve the independently computed scores. That
conditional property does not assert invariance at a lexicographic cutoff tie.

The canonical array helper
`methods.mia.local_influence.kde.local_influence` rejects k=0 and k>m with
`ValueError("Invalid locality")`. The older `tabular.local_influence` raw helper
has no equivalent locality guard; its normal supported inputs are compared to
the same independent equations, without assigning it a new invalid-input API.
The configured bank statically requires positive integer k and checks k against
release rows during preparation. Its existing audit and input checks are retained;
this validation does not create a production connection approval or weaken them.

The clinical legacy `density_attacks` profile evaluates k1 and k10 on the same
ordered query array in one local-influence call for each requested encoding.
Both outputs retain duplicate query rows and the same row correspondence. The
profile then computes separate midranks divided by N_query+1 for each k; these
query-relative values are distinct from the raw cumulative log scores. Pairing
here describes shared inputs, not statistical independence or a probability
calibration claim.

The paired finite controls explicitly use the 13-column clinical-survival role
profile with only age varying. Background ages are (-1,1), with mean zero and
population standard deviation one. The ordinal encoding has 13 dimensions;
one-hot encoding has 18, including five known-category and unknown-bin pairs.
Their normal-reference bandwidths are respectively
`(2*(13+2)/4)**(-1/(13+4))` and `(2*(18+2)/4)**(-1/(18+4))`.
Ten release ages and four query ages are declared directly in the test. Expected
encoded coordinates, scalar fixed-h mixtures and explicit scalar midranks are
separate from the production encoder and ranking calls. This clinical profile
is not presented as a schema-general preprocessing rule.

The tests and documentation preserve method IDs, defaults, normal scores,
implementation source and frozen artifacts. They exercise finite ordinary
inputs at absolute tolerance 1e-12 and relative tolerance 1e-10. Numerical extremes,
other tie mechanisms, research-performance evaluation and new method connections
require their own source-bound settings and validation; their catalog entries
remain governed by their actual requirements and execution conditions.
