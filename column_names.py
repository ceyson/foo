"""Normalize column names at ETL data boundaries."""

from collections import Counter

import polars as pl


def normalize_column_names(df: pl.DataFrame) -> pl.DataFrame:
    """Return a DataFrame with uppercase columns; reject naming collisions."""
    normalized = [name.upper() for name in df.columns]
    collisions = sorted(
        name for name, count in Counter(normalized).items() if count > 1
    )
    if collisions:
        raise ValueError(f"Column-name collisions after uppercasing: {collisions}")

    renames = {
        original: uppercase
        for original, uppercase in zip(df.columns, normalized)
        if original != uppercase
    }
    return df.rename(renames) if renames else df
