#!/usr/bin/env python3
"""Generate NEP36-CanOE report maps: historical / RCP4.5 / RCP8.5 absolute
maps plus RCP-minus-historical anomaly maps, for temperature, pH, and
dissolved oxygen, with the model's cautionary mask greyed on top.

Usage:
    python make_maps.py
    python make_maps.py --variables temp ph
    python make_maps.py --depth-index 5 --months 5 6 7
    python make_maps.py --depth-mode bottom     # seafloor conditions instead of surface
    python make_maps.py --out-dir figures

Nothing from the ~30 GB source dataset is ever written to disk -- every
NetCDF file is opened remotely over HTTP and only the slice each map needs
is pulled into memory. See README.md for what's actually being downloaded
and roughly how long/how much data to expect, and CLAUDE.md for how that
was measured.
"""
import argparse
import time

from nep36_visualizer import config, mask_overlay, plotting, processing, remote_data

SCENARIO_LABELS = {
    "historical": f"Historical ({config.YEAR_RANGES['historical']})",
    "RCP45": f"RCP 4.5 ({config.YEAR_RANGES['RCP45']})",
    "RCP85": f"RCP 8.5 ({config.YEAR_RANGES['RCP85']})",
}


def _depth_label(depth_mode: str, depth_index: int) -> str:
    if depth_mode == "bottom":
        return "seafloor"
    return "surface" if depth_index == 0 else f"deptht index {depth_index}"


def _months_label(months) -> str:
    if list(months) == config.DEFAULT_MONTHS:
        return "annual mean"
    names = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return "mean of " + ", ".join(names[m] for m in months)


def load_mask(log):
    t0 = time.time()
    ds = remote_data.open_mask()
    lat = ds["nav_lat"].values
    lon = ds["nav_lon"].values
    mask = ds["mask"].load().values
    log(f"  mask file loaded ({time.time() - t0:.1f}s)")
    return lon, lat, mask_overlay.mask_to_rgba(mask)


def run(variables, depth_mode, depth_index, months, out_dir, log=print):
    log("Loading cautionary mask (shared across every map)...")
    lon, lat, mask_rgba = load_mask(log)

    depth_label = _depth_label(depth_mode, depth_index)
    months_label = _months_label(months)
    if depth_mode == "bottom":
        log(
            "  depth-mode=bottom: each variable/scenario file needs its full "
            "depth column (not just one level), so this run transfers "
            "several times more data than the surface default -- see "
            "README.md / CLAUDE.md."
        )

    for var_key in variables:
        var = config.VARIABLES[var_key]
        log(f"\n=== {var['display_name']} ({var_key}) ===")

        fields = {}
        for scenario in config.SCENARIOS:
            log(f"  fetching {scenario}...")
            t0 = time.time()
            ds = remote_data.open_variable(scenario, var_key)
            if depth_mode == "bottom":
                field = processing.bottom_mean_field(ds, var["nc_var"], months=months)
            else:
                field = processing.surface_mean_field(
                    ds, var["nc_var"], depth_index=depth_index, months=months
                )
            ds.close()
            fields[scenario] = field
            log(f"    done ({time.time() - t0:.1f}s)")

        vmin, vmax = processing.shared_range(*fields.values())

        for scenario in config.SCENARIOS:
            title = (
                f"{var['display_name']} — {SCENARIO_LABELS[scenario]}\n"
                f"{depth_label}, {months_label}"
            )
            cbar_label = f"{var['display_name']} ({var['units']})" if var["units"] else var["display_name"]
            out_path = f"{out_dir}/{var_key}_{scenario}_{depth_label.replace(' ', '')}_{months_label.replace(' ', '')}.png"
            plotting.plot_map(
                lon, lat, fields[scenario], mask_rgba,
                cmap_name=var["cmap_absolute"],
                vmin=vmin, vmax=vmax,
                title=title, cbar_label=cbar_label,
                out_path=out_path,
            )
            log(f"  saved {out_path}")

        anomalies = {
            "RCP45": processing.anomaly(fields["RCP45"], fields["historical"]),
            "RCP85": processing.anomaly(fields["RCP85"], fields["historical"]),
        }
        avmin, avmax = processing.symmetric_range(*anomalies.values())

        for scenario, anom_field in anomalies.items():
            title = (
                f"{var['display_name']} anomaly — {SCENARIO_LABELS[scenario]} minus Historical\n"
                f"{depth_label}, {months_label}"
            )
            cbar_label = f"Δ {var['display_name']} ({var['units']})" if var["units"] else f"Δ {var['display_name']}"
            out_path = (
                f"{out_dir}/{var_key}_{scenario}-historical_anomaly_"
                f"{depth_label.replace(' ', '')}_{months_label.replace(' ', '')}.png"
            )
            plotting.plot_map(
                lon, lat, anom_field, mask_rgba,
                cmap_name=config.CMAP_ANOMALY,
                vmin=avmin, vmax=avmax,
                title=title, cbar_label=cbar_label,
                out_path=out_path,
            )
            log(f"  saved {out_path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--variables", nargs="+", choices=list(config.VARIABLES), default=list(config.VARIABLES),
        help="Which tracers to map (default: all of temp, ph, o2).",
    )
    parser.add_argument(
        "--depth-mode", choices=["level", "bottom"], default="level",
        help=(
            "'level' (default) maps a single fixed deptht index (see "
            "--depth-index) everywhere. 'bottom' maps each grid column's "
            "own deepest valid model level instead -- i.e. actual seafloor "
            "conditions, which follow NEP36-CanOE's varying bathymetry "
            "rather than one depth. --depth-index is ignored in this mode."
        ),
    )
    parser.add_argument(
        "--depth-index", type=int, default=config.DEFAULT_DEPTH_INDEX,
        help="NetCDF 'deptht' index to map when --depth-mode=level (default: 0, the shallowest level, ~0.49 m).",
    )
    parser.add_argument(
        "--months", type=int, nargs="+", default=config.DEFAULT_MONTHS,
        help="0-indexed months (0=Jan ... 11=Dec) to average over (default: all 12, i.e. annual mean).",
    )
    parser.add_argument(
        "--out-dir", default=config.FIGURES_DIR,
        help=f"Directory to write PNG maps into (default: {config.FIGURES_DIR}/).",
    )
    args = parser.parse_args()

    t0 = time.time()
    run(args.variables, args.depth_mode, args.depth_index, args.months, args.out_dir)
    print(f"\nDone in {time.time() - t0:.1f}s.")


if __name__ == "__main__":
    main()
