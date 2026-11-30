"""Tests for shared column-name normalization."""

import polars as pl
import pytest
from polars.testing import assert_frame_equal

from etl.io.column_names import normalize_column_names


def test_normalizes_mixed_case_and_preserves_values():
    source = pl.DataFrame({
        "rid": [123, 567],
        "Foodate": ["20260131", None],
        "ASSETS": [10.5, None],
    })
    expected = pl.DataFrame({
        "RID": [123, 567],
        "FOODATE": ["20260131", None],
        "ASSETS": [10.5, None],
    })

    actual = normalize_column_names(source)

    assert_frame_equal(actual, expected)
    assert source.columns == ["rid", "Foodate", "ASSETS"]


def test_already_uppercase_is_unchanged():
    source = pl.DataFrame({"RID": [123], "ASSETS": [100]})
    assert_frame_equal(normalize_column_names(source), source)


def test_collision_raises():
    source = pl.DataFrame({"rid": [1], "RID": [2]})
    with pytest.raises(ValueError, match="collisions.*RID"):
        normalize_column_names(source)
