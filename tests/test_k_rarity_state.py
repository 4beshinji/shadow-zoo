"""Independent scalar oracles for the Zoo-original rarity-state-v1 contract."""

from __future__ import annotations

import math
from dataclasses import FrozenInstanceError, replace

import numpy as np
import pandas as pd
import pytest

from shadow_zoo.methods.mia.rarity import RarityState, fit_rarity, transform_rarity

NUMERIC_CASES = [
    ([0, 0, 2, 4], [0, 1, 2, 6], 1, 4),
    ([0, 0, 2, 4], [0, 1, 2, 6], 2, 3),
    ([0, 0, 2, 4], [0, 1, 2, 6], 3, 8),
    ([5, 5, 5, 5], [5, 7], 1, 4),
    ([-3, -1, 1, 3], [-4, 0, 4], 1, 4),
    ([-3, -1, 1, 3], [-4, 0, 4], 3, 1),
]
CATEGORY_CASES = [
    ([['a'], ['a'], ['b'], ['c']], [['a'], ['b'], ['z']], 1.0, 4),
    ([['a'], ['a'], ['b'], ['c']], [['a'], ['b'], ['z']], 0.5, 3),
    ([['a'], ['a'], ['a']], [['a'], ['z']], 2.0, 8),
    ([['a', 'u'], ['a', 'u'], ['a', 'v'], ['b', 'u']],
     [['a', 'u'], ['a', 'z'], ['b', 'u']], 1.0, 4),
    ([[True], [1], ['1'], [False]], [[True], [1], ['1'], ['z']], 1.0, 4),
]
INVALID_CONFIGS = [
    {'k': 0}, {'k': -1}, {'k': 4}, {'k': 5}, {'k': True}, {'k': 1.0},
    {'bins': 0}, {'bins': True}, {'bins': 2.0},
    {'smoothing': 0}, {'smoothing': -1}, {'smoothing': True},
    {'numeric_columns': ['x']}, {'numeric_columns': ('x', 'x')},
    {'category_blocks': (('x',),)}, {'category_blocks': ((),)},
]


def _scalar_bins(values, requested):
    ordered = sorted(values)
    cuts = sorted({ordered[math.ceil(j * len(values) / requested) - 1]
                   for j in range(1, requested)} - {max(values)})
    def assign(value):
        return sum(value > cut for cut in cuts)
    support = [sum(assign(value) == index for value in values) for index in range(len(cuts)+1)]
    return cuts, support, assign


def _radius(background, query, k, positions=None):
    width = len(background[0])
    means = [sum(row[j] for row in background) / len(background) for j in range(width)]
    scales = [math.sqrt(sum((row[j]-means[j])**2 for row in background) / len(background))
              or 1.0 for j in range(width)]
    result = []
    for i, row in enumerate(query):
        distances = [math.sqrt(sum(
            ((row[j]-means[j])/scales[j] - (other[j]-means[j])/scales[j])**2
            for j in range(width)))
                     for index, other in enumerate(background)
                     if positions is None or index != positions[i]]
        result.append(sorted(distances)[k-1])
    return result


def _typed(row):
    return tuple((type(value).__name__, value) for value in row)


@pytest.mark.parametrize('background,query,k,bins', NUMERIC_CASES)
def test_numeric_scalar_radius_and_all_fixed_bins(background, query, k, bins):
    b = pd.DataFrame({'x': background})
    q = pd.DataFrame({'x': query})
    state = fit_rarity(b, numeric_columns=('x',), k=k, bins=bins)
    expected = _radius([[x] for x in background], [[x] for x in query], k)
    probes = _radius([[x] for x in background], [[x] for x in background], k,
                     list(range(len(background))))
    cuts, support, assign = _scalar_bins(probes, bins)
    result = transform_rarity(q, state)
    np.testing.assert_allclose(result.numeric_radius, expected, rtol=2e-14, atol=2e-14)
    np.testing.assert_allclose(state.bin_edges[0], cuts, rtol=2e-14, atol=2e-14)
    assert state.bin_support[0] == tuple(support)
    assert state.actual_bins == (len(cuts)+1,)
    assert result.numeric_radius_bin.tolist() == [assign(value) for value in expected]
    own = transform_rarity(b, state, background_positions=list(range(len(b))))
    np.testing.assert_allclose(own.numeric_radius, probes, rtol=2e-14, atol=2e-14)


@pytest.mark.parametrize('background,query,alpha,bins', CATEGORY_CASES)
def test_typed_block_frequencies_unknown_bucket_and_fixed_vocabulary(
    background, query, alpha, bins
):
    columns = [f'c{j}' for j in range(len(background[0]))]
    b = pd.DataFrame(background, columns=columns, dtype=object)
    q = pd.DataFrame(query, columns=columns, dtype=object)
    state = fit_rarity(b, category_blocks=(tuple(columns),), smoothing=alpha, bins=bins)
    keys = [_typed(row) for row in background]
    counts = {key: keys.count(key) for key in keys}
    n, v = len(keys), len(counts)
    probabilities = [(counts.get(_typed(row), 0)+alpha)/(n+alpha*(v+1)) for row in query]
    probe = [-math.log((counts[key]-1+alpha)/(n-1+alpha*(v+1))) for key in keys]
    cuts, support, assign = _scalar_bins(probe, bins)
    output = transform_rarity(q, state)
    np.testing.assert_allclose(output.block_0_probability, probabilities, rtol=2e-14)
    np.testing.assert_allclose(output.block_0_surprisal, [-math.log(x) for x in probabilities])
    assert state.bin_support == (tuple(support),)
    np.testing.assert_allclose(state.bin_edges[0], cuts)
    assert output.block_0_surprisal_bin.tolist() == [assign(-math.log(x)) for x in probabilities]
    own = transform_rarity(b, state, background_positions=list(range(n)))
    np.testing.assert_allclose(own.block_0_surprisal, probe, rtol=2e-14)


def test_multidimensional_numeric_and_individual_joint_blocks_are_separate():
    b = pd.DataFrame({'x': [0, 0, 2, 4], 'y': [1, 1, 1, 1], 'a': ['u', 'u', 'v', 'v'],
                      'b': ['z', 'w', 'z', 'z']})
    state = fit_rarity(b, numeric_columns=('x', 'y'),
                       category_blocks=(('a',), ('a', 'b')), k=2, smoothing=0.5, bins=4)
    output = transform_rarity(b, state)
    expected = _radius([[0, 1], [0, 1], [2, 1], [4, 1]],
                       [[0, 1], [0, 1], [2, 1], [4, 1]], 2)
    np.testing.assert_allclose(output.numeric_radius, expected)
    np.testing.assert_allclose(output.block_0_probability, [2.5/5.5]*4)
    np.testing.assert_allclose(output.block_1_probability, [1.5/6, 1.5/6, 2.5/6, 2.5/6])
    assert state.scales[1] == 1
    assert state.score_names == ('numeric_radius', 'block_0_surprisal', 'block_1_surprisal')


def test_duplicate_value_is_not_identity_and_position_is_exactly_one_exclusion():
    b = pd.DataFrame({'x': [0, 0, 2, 4], 'c': ['a', 'a', 'b', 'c']}, index=[9, 9, 8, 7])
    state = fit_rarity(b, numeric_columns=('x',), category_blocks=(('c',),), bins=4)
    q = pd.DataFrame({'x': [0, 2], 'c': ['a', 'b']}, index=[100, 100])
    ordinary = transform_rarity(q, state)
    own = transform_rarity(q, state, background_positions=[0, 2])
    assert ordinary.numeric_radius.tolist() == [0, 0]
    np.testing.assert_allclose(own.numeric_radius, [0, 2/math.sqrt(2.75)])
    np.testing.assert_allclose(ordinary.block_0_probability, [3/8, 2/8])
    np.testing.assert_allclose(own.block_0_probability, [2/7, 1/7])
    assert own.index.tolist() == [100, 100]


def test_state_owns_B_and_detached_description_and_ignores_C_and_truth():
    b = pd.DataFrame({'x': [0, 0, 2, 4], 'c': ['a', 'a', 'b', 'c']})
    state = fit_rarity(b, numeric_columns=('x',), category_blocks=(('c',),), bins=4)
    before = state.to_dict()
    digest = state.digest
    q = pd.DataFrame({'x': [0, 2], 'c': ['a', 'z']})
    expected = transform_rarity(q, state)
    transform_rarity(pd.DataFrame({'x': [99, 100], 'c': ['changed', 'z']}), state)
    for forbidden in ('release', 'confirmation_labels'):
        with pytest.raises(TypeError):
            fit_rarity(b, numeric_columns=('x',), category_blocks=(('c',),),
                       **{forbidden: [True, False]})
    pd.testing.assert_frame_equal(transform_rarity(q, state), expected)
    b.loc[:, 'x'] = 999
    b.loc[:, 'c'] = 'changed'
    detached = state.to_dict()
    detached['bin_edges'].append([999])
    assert state.to_dict() == before and state.digest == digest
    pd.testing.assert_frame_equal(transform_rarity(q, state), expected)
    with pytest.raises(FrozenInstanceError):
        state.k = 2


@pytest.mark.parametrize('override', INVALID_CONFIGS)
def test_invalid_config_is_typed_failure(override):
    config = {'numeric_columns': ('x',), 'k': 1, 'bins': 4, 'smoothing': 1.0}
    config.update(override)
    with pytest.raises(ValueError):
        fit_rarity(pd.DataFrame({'x': [0, 0, 2, 4]}), **config)


@pytest.mark.parametrize('positions', [[-1], [4], [True], [1.0], [0, 1], [2]])
def test_invalid_or_mismatched_position_rejected(positions):
    state = fit_rarity(pd.DataFrame({'x': [0, 0, 2, 4]}), numeric_columns=('x',))
    with pytest.raises(ValueError):
        transform_rarity(pd.DataFrame({'x': [0]}), state, background_positions=positions)


@pytest.mark.parametrize('frame', [[], [float('nan')], [float('inf')]])
def test_empty_nonfinite_numeric_B_rejected(frame):
    with pytest.raises(ValueError):
        fit_rarity(pd.DataFrame({'x': frame}), numeric_columns=('x',))


def test_boundaries_ties_empty_candidate_bins_and_typed_schema_hash():
    b = pd.DataFrame({'x': [0, 0, 2, 4]})
    state = fit_rarity(b, numeric_columns=('x',), bins=20)
    boundary = state.bin_edges[0][0]
    assert boundary == 0 and state.actual_bins == (2,) and state.bin_support == ((2, 2),)
    output = transform_rarity(pd.DataFrame({'x': [0, 1, 2]}), state)
    assert output.numeric_radius_bin.tolist() == [0, 1, 0]
    reordered = fit_rarity(b.iloc[::-1], numeric_columns=('x',), bins=20)
    assert reordered.background_hash != state.background_hash and reordered.digest != state.digest
    changed = fit_rarity(b, numeric_columns=('x',), bins=2)
    assert changed.background_hash == state.background_hash and changed.digest != state.digest
    with pytest.raises(ValueError, match='allowlist'):
        transform_rarity(pd.DataFrame({'x': [0], 'confirmation_truth': [True]}), state)
    with pytest.raises(ValueError, match='allowlist'):
        fit_rarity(pd.DataFrame({'x': [0, 1], 'confirmation_truth': [True, False]}),
                   numeric_columns=('x',))


@pytest.mark.parametrize('alpha', [1e308, 5e-324])
def test_unrepresentable_unknown_probability_is_typed_failure(alpha):
    b = pd.DataFrame({'c': ['a', 'a', 'b', 'c']})
    if alpha == 1e308:
        with pytest.raises(ValueError, match='probability'):
            fit_rarity(b, category_blocks=(('c',),), smoothing=alpha)
    else:
        state = fit_rarity(pd.DataFrame({'c': ['a', 'a', 'a', 'a']}),
                           category_blocks=(('c',),), smoothing=alpha)
        with pytest.raises(ValueError, match='probability'):
            transform_rarity(pd.DataFrame({'c': ['unknown']}), state)


@pytest.mark.parametrize('bad', [float('inf'), float('nan')])
def test_nonfinite_smoothing_is_typed_failure(bad):
    with pytest.raises(ValueError, match='smoothing'):
        fit_rarity(pd.DataFrame({'x': [0, 0, 2, 4]}), numeric_columns=('x',), smoothing=bad)


def test_numeric_overflow_does_not_become_zero_radius():
    with pytest.raises(ValueError, match='preprocessing'):
        fit_rarity(pd.DataFrame({'x': [1e308, -1e308]}), numeric_columns=('x',))
    state = fit_rarity(pd.DataFrame({'x': [0, 0, 2, 4]}), numeric_columns=('x',))
    with pytest.raises(ValueError, match='radius'):
        transform_rarity(pd.DataFrame({'x': [1e308]}), state)



def test_opaque_state_rejects_reconfiguration_and_modified_payload_before_calculation(monkeypatch):
    from shadow_zoo.methods.mia.rarity import adaptive

    state = fit_rarity(pd.DataFrame({'x': [0, 0, 2, 4]}), numeric_columns=('x',))
    with pytest.raises(ValueError, match='created only'):
        RarityState()
    with pytest.raises(ValueError, match='created only'):
        replace(state, metric='other')
    def forbidden(*args, **kwargs):
        raise AssertionError('Numerical body reached for malformed state')
    monkeypatch.setattr(adaptive, '_components', forbidden)
    object.__setattr__(state, 'smoothing', -1.0)
    with pytest.raises(ValueError, match='modified'):
        transform_rarity(pd.DataFrame({'x': [0]}), state)
    uninitialized = object.__new__(RarityState)
    with pytest.raises(ValueError, match='Malformed'):
        transform_rarity(pd.DataFrame({'x': [0]}), uninitialized)


def test_singleton_LOO_underflow_is_a_typed_fit_failure():
    with pytest.raises(ValueError, match='probability'):
        fit_rarity(pd.DataFrame({'c': ['a', 'a', 'b', 'c']}),
                   category_blocks=(('c',),), smoothing=5e-324)


def test_numeric_bool_and_numeric_string_coercion_is_explicit():
    for values in [[False, False, True, True], ['0', '0', '2', '4']]:
        b = pd.DataFrame({'x': values})
        state = fit_rarity(b, numeric_columns=('x',))
        expected = _radius([[float(x)] for x in values], [[float(x)] for x in values], 1)
        np.testing.assert_allclose(transform_rarity(b, state).numeric_radius, expected)



def test_nonconstant_SD_underflow_is_not_constant_scale_fallback():
    with pytest.raises(ValueError, match='numeric SD'):
        fit_rarity(pd.DataFrame({'x': [0, 1e-200, 2e-200]}), numeric_columns=('x',))


def test_distance_underflow_does_not_become_true_zero_radius():
    state = fit_rarity(pd.DataFrame({'x': [-1, 0, 1]}), numeric_columns=('x',))
    with pytest.raises(ValueError, match='underflow'):
        transform_rarity(pd.DataFrame({'x': [1e-200]}), state)


def test_unrepresentable_integer_smoothing_is_typed_input_failure():
    with pytest.raises(ValueError, match='smoothing'):
        fit_rarity(pd.DataFrame({'x': [0, 0, 2, 4]}), numeric_columns=('x',),
                   smoothing=10**1000)
