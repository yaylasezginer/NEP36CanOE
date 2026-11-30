"""Read-only, streaming access to NEP36-CanOE NetCDF files over HTTP.

Each per-variable, per-scenario file is 0.3-2 GB (the full model, across
every tracer and scenario, is ~30 GB) -- per this project's requirement,
none of that is ever written to local disk. Instead these files are opened
as remote, byte-range-addressable HDF5 objects via fsspec; xarray/h5netcdf
then only pull the specific HDF5 chunks a given slice actually touches.

Note: DFO's file host supports HTTP Range requests even though it 404s on a plain HEAD request,
and reading one variable's full-surface, all-12-months slice (what every
map in this project needs) transfers ~400 MB and takes ~20-30s, not the
full 1.5-2 GB file -- the model's internal depth-chunking (10 levels per
HDF5 chunk) is the limiting factor, not anything in this code.
"""
import fsspec
import xarray as xr

from . import config

# Identifies this tool to DFO's server in request logs; update the URL if
# this project moves to a different repository.
_HEADERS = {"User-Agent": "NEP36CanOE_visualizer (https://github.com/<org>/NEP36CanOE_visualizer)"}


def _url_for(scenario: str, file_tag: str) -> str:
    filename = config.FILENAME_TEMPLATE.format(
        file_tag=file_tag,
        scenario=scenario,
        years=config.YEAR_RANGES[scenario],
    )
    return config.BASE_URLS[scenario] + filename


def _open_remote(url: str) -> xr.Dataset:
    fs = fsspec.filesystem("http", headers=_HEADERS)
    # cache_type="bytes" keeps fetched blocks in memory only -- fsspec's
    # "simplecache"/"filecache" modes would spill to local disk, which is
    # exactly what this project must not do.
    f = fs.open(url, cache_type="bytes")
    return xr.open_dataset(f, engine="h5netcdf")


def open_variable(scenario: str, variable_key: str) -> xr.Dataset:
    """Lazily open one tracer's file for one scenario. No bytes are
    transferred until the caller actually reads values (e.g. .load())."""
    var = config.VARIABLES[variable_key]
    url = _url_for(scenario, var["file_tag"])
    return _open_remote(url)


def open_mask() -> xr.Dataset:
    """Lazily open the cautionary mask file (same grid for every scenario)."""
    url = config.BASE_URLS[config.MASK_SCENARIO] + config.MASK_FILENAME
    return _open_remote(url)
