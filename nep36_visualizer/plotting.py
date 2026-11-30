"""Map rendering: one curvilinear pcolormesh of the tracer field, a
cautionary-mask overlay, coastlines, and a colorbar -- saved to a PNG."""
import os

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import cmocean
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from . import config


def _cmap(name: str):
    return getattr(cmocean.cm, name)


def plot_map(
    lon: np.ndarray,
    lat: np.ndarray,
    data: np.ndarray,
    mask_rgba: np.ndarray,
    cmap_name: str,
    vmin: float,
    vmax: float,
    title: str,
    cbar_label: str,
    out_path: str,
) -> None:
    """lon/lat: 2D curvilinear grid coordinates (NEP36-CanOE's native nav_lon
    /nav_lat). data: 2D field, same shape, NaN over land. mask_rgba: 2D RGBA
    array from mask_overlay.mask_to_rgba(), same shape."""
    fig, ax = plt.subplots(
        figsize=(8, 7.5), subplot_kw={"projection": ccrs.PlateCarree()}
    )

    fig.subplots_adjust(left=0.11, right=0.86, top=0.88, bottom=0.07)
    ax.set_extent(
        [float(lon.min()), float(lon.max()), float(lat.min()), float(lat.max())],
        crs=ccrs.PlateCarree(),
    )

    mesh = ax.pcolormesh(
        lon, lat, data,
        transform=ccrs.PlateCarree(),
        cmap=_cmap(cmap_name),
        vmin=vmin, vmax=vmax,
        shading="auto",
    )

    # Cautionary-mask overlay on top of the data, below the coastline.
    ax.pcolormesh(
        lon, lat, mask_rgba,
        transform=ccrs.PlateCarree(),
        shading="auto",
        zorder=2,
    )

    ax.add_feature(cfeature.LAND, facecolor="lightgrey", zorder=3)
    ax.add_feature(cfeature.COASTLINE, linewidth=0.5, zorder=4)
    gl = ax.gridlines(draw_labels=True, linewidth=0.3, color="grey", alpha=0.5)
    gl.top_labels = False
    gl.right_labels = False

    cbar = fig.colorbar(mesh, ax=ax, shrink=0.75, pad=0.05)
    cbar.set_label(cbar_label)

    fig.suptitle(title, fontsize=11, y=0.975)

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    fig.savefig(out_path, dpi=config.FIGURE_DPI)
    plt.close(fig)
