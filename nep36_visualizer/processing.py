"""Reduce a remote-opened (t, deptht, y, x) tracer field down to the single
2D field each map needs, pulling only that slice over the network.

Every function here returns a plain numpy ndarray (not an xarray DataArray)
so surface_mean_field and bottom_mean_field are interchangeable from the
caller's point of view.
"""
import time
from typing import Callable, Sequence, TypeVar

import numpy as np
import xarray as xr

from . import config

T = TypeVar("T")

RETRY_ATTEMPTS = 4
RETRY_BASE_DELAY_S = 3.0


def _retry(load_fn: Callable[[], T]) -> T:
    """Retry a network-triggering load a few times with linear backoff.

    DFO's file host occasionally returns a transient HTTP 400 on a byte-range
    request -- confirmed 2026-11-30 (see CLAUDE.md): a request that failed
    this way succeeded immediately on retry seconds later with no code
    change, so this isn't a bad request, it's a flaky server. depth-mode
    "bottom" issues many more range requests per file than the surface
    default (one per month instead of one for the whole average), which is
    what surfaced this -- worth keeping here for the surface path too, since
    it's the same remote-access pattern and just hadn't hit it yet.
    """
    last_exc = None
    for attempt in range(RETRY_ATTEMPTS):
        try:
            return load_fn()
        except Exception as exc:  # noqa: BLE001 -- deliberately broad, see docstring
            last_exc = exc
            if attempt < RETRY_ATTEMPTS - 1:
                time.sleep(RETRY_BASE_DELAY_S * (attempt + 1))
    raise last_exc


def surface_mean_field(
    ds: xr.Dataset,
    nc_var: str,
    depth_index: int = config.DEFAULT_DEPTH_INDEX,
    months: Sequence[int] = config.DEFAULT_MONTHS,
) -> np.ndarray:
    """Select one depth level and average over the given months (0-indexed
    into the file's 12-element time axis), triggering the network read.

    Land / missing cells are already NaN on open (xarray decodes the file's
    own _FillValue via standard CF conventions), so no extra masking is
    needed here.
    """
    da = ds[nc_var].isel(deptht=depth_index, t=list(months))
    return _retry(lambda: da.mean(dim="t").load().values)


def bottom_mean_field(
    ds: xr.Dataset,
    nc_var: str,
    months: Sequence[int] = config.DEFAULT_MONTHS,
) -> np.ndarray:
    """"Seafloor" field: for each grid column, the model's own deepest
    valid level (bathymetry-following -- NOT a fixed deptht index, since
    NEP36-CanOE's bottom depth varies from ~50 m on the shelf to >400 m at
    the shelf break), averaged over the given months.

    Months are loaded one at a time and immediately discarded rather than
    loading the full (month, deptht, y, x) array at once -- that full array
    is ~1.75 GB for 12 months, which OOM-kills this container (confirmed
    2026-11-30, see CLAUDE.md); looping keeps each month's footprint to
    ~150 MB. The per-column bottom-level index is derived from whichever
    month loads first and reused for the rest -- confirmed live that it's
    identical across months (bathymetry is time-invariant; NaN land/depth
    masking doesn't vary seasonally in this model output), so there's no
    need to recompute or OR it across every month.
    """
    months = list(months)
    bottom_idx = None
    safe_idx = None
    sum_arr = None
    count_arr = None

    for m in months:
        month_slice = ds[nc_var].isel(t=m)
        month_arr = _retry(lambda: month_slice.load().values)  # (deptht, y, x)

        if bottom_idx is None:
            n_depth = month_arr.shape[0]
            depth_positions = np.arange(n_depth)[:, None, None]
            valid = np.isfinite(month_arr)
            # -1 (never matched by any depth position) marks land/no-data columns.
            bottom_idx = np.where(valid, depth_positions, -1).max(axis=0)
            safe_idx = np.clip(bottom_idx, 0, n_depth - 1)
            sum_arr = np.zeros(bottom_idx.shape, dtype=np.float64)
            count_arr = np.zeros(bottom_idx.shape, dtype=np.int32)

        bottom_vals = np.take_along_axis(month_arr, safe_idx[None, :, :], axis=0)[0]
        finite = np.isfinite(bottom_vals)
        sum_arr[finite] += bottom_vals[finite]
        count_arr[finite] += 1
        del month_arr, bottom_vals, finite

    result = np.where(count_arr > 0, sum_arr / np.maximum(count_arr, 1), np.nan)
    return np.where(bottom_idx >= 0, result, np.nan)


def anomaly(scenario_field: np.ndarray, historical_field: np.ndarray) -> np.ndarray:
    """scenario - historical, cell by cell. NaN (land / masked-out) in
    either input propagates to NaN in the result."""
    return scenario_field - historical_field


def shared_range(*fields: np.ndarray) -> tuple[float, float]:
    """Min/max across several fields' finite values, for a colorbar shared
    across scenarios so absolute maps are visually comparable."""
    stacked = np.concatenate([np.asarray(f).ravel() for f in fields])
    finite = stacked[np.isfinite(stacked)]
    return float(finite.min()), float(finite.max())


def symmetric_range(*fields: np.ndarray) -> tuple[float, float]:
    """Symmetric (-m, +m) range for diverging anomaly colormaps, m being the
    largest finite absolute anomaly across the given fields."""
    stacked = np.concatenate([np.asarray(f).ravel() for f in fields])
    finite = stacked[np.isfinite(stacked)]
    m = float(np.abs(finite).max())
    return -m, m
