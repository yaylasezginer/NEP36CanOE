# NEP36CanOE_visualizer

Generates report-ready maps (temperature, pH, dissolved oxygen) from the
NEP36-CanOE regional ocean model's climate-projection output: historical
and two future-emissions scenarios, plus the change between them, with the
model's own cautionary data-quality mask overlaid.

## What this produces

For each of **temperature**, **pH**, and **dissolved oxygen**, five maps:

1. Historical (1986–2005)
2. RCP 4.5, moderate emissions (2046–2065)
3. RCP 8.5, high emissions (2046–2065)
4. RCP 4.5 − Historical (anomaly)
5. RCP 8.5 − Historical (anomaly)

— 15 PNGs total, written to `figures/`. Absolute maps use `cmocean`
colormaps. Anomaly maps use `cmocean`'s diverging `balance` colormap, centered on
zero. Every map greys out the portions of the domain the model's own
mask flags as not fully trustworthy (see "The cautionary mask" below).

By default, each map is a **surface, annual-mean** field (the shallowest
model level, averaged over all 12 climatological months in the source
file). Override with `make_maps.py --depth-index` / `--months` — see
Usage below.

**A second, seafloor-conditions batch** is also included: the same 15
maps (temperature/pH/dissolved oxygen × historical/RCP4.5/RCP8.5/2
anomalies), but at each grid column's own deepest valid model level
instead of the surface — generated with `make_maps.py --depth-mode
bottom`. NEP36-CanOE's bathymetry varies a lot across the domain (shallow
shelf near the coast, >400 m at the shelf break), so "seafloor" isn't a
single fixed depth level the way "surface" is — see "Usage" below for
this mode's (significantly higher) cost.

## The model

**NEP36-CanOE**: the Northeastern Pacific Canadian Ocean Ecosystem Model, a
1/36° (~1.5–2.25 km) resolution configuration of NEMO v3.6, downscaled from
CanESM2/CanRCM4, covering the BC coast and adjacent NE Pacific shelf.
Published by Fisheries and Oceans Canada (DFO).

**Citation:**

> Holdsworth, A.M., L. Zhai, Y. Lu, and J.R. Christian, 2021. Future
> changes in oceanography and biogeochemistry along the Canadian Pacific
> continental margin. *Frontiers in Marine Science*.
> https://doi.org/10.3389/fmars.2021.602991

**Data source** (Open Government Licence – Canada):
https://open.canada.ca/data/en/dataset/a203a06d-9c1f-4bb1-a908-fc52912ff658

**Contact for questions about the model/data itself** (not this code):
Amber M. Holdsworth, DFO — amber.holdsworth@dfo-mpo.gc.ca

Model output is split across three separate Open Government Portal
records, one per scenario (historical / RCP 4.5 / RCP 8.5) — see
`nep36_visualizer/config.py` for each record's exact URL.

## Model output file hierarchy

The full model output is ~30 GB, split into one ~0.3–2 GB NetCDF file per
**(time period/climate scenario) × (tracer)**, each holding all 12
calendar-month climatological means and all 50 depth levels for that
scenario's full simulation window:

```mermaid
flowchart TD
    A["NEP36-CanOE model output (~30 GB total)"]
    A --> H["Historical\n1986-2005"]
    A --> R4["RCP 4.5\n2046-2065"]
    A --> R8["RCP 8.5\n2046-2065"]

    H --> HT["temp, salt, sigma,\nPH, O2, Alkalini, DIC,\nNO3, TCHL, omega_a,\nCflx, TPP, max/min*\n(one .nc file per tracer)"]
    R4 --> RT4["same tracer set\n(one .nc file per tracer)"]
    R8 --> RT8["same tracer set\n(one .nc file per tracer)"]

    HT --> M["each file:\nt = 12 (Jan..Dec climatology)\ndeptht = 50 levels\ny,x = 1021 x 715 curvilinear grid"]

    A -.shared across all 3 scenarios.-> MASK["NEP36-CanOE-MASK.nc\ncautionary data-quality mask\nsame 1021 x 715 grid"]

    style MASK fill:#999,stroke:#333,color:#fff
```

This project only touches `temp`, `PH`, and `O2` (and the shared mask) —
everything else in that tracer list exists in the real dataset but is out
of scope here.

## File organization

```
NEP36CanOE/
├── README.md              <- you are here
├── requirements.txt
├── make_maps.py             <- entry point; run this
├── nep36_visualizer/
│   ├── config.py            <- dataset URLs, file naming, variable/colormap metadata
│   ├── remote_data.py        <- opens NetCDF files over HTTP, nothing written to disk
│   ├── processing.py          <- depth/month selection, annual mean, anomaly, color ranges
│   ├── mask_overlay.py         <- cautionary-mask -> grey RGBA overlay
│   └── plotting.py             <- the actual map rendering
└── figures/                  <- output PNGs land here (gitignored; regenerate, don't commit)
```

## Setup

```bash
pip install -r requirements.txt
```

`cartopy` can be finicky to install via pip on some platforms (it needs
GEOS/PROJ). If `pip install cartopy` fails, install it via conda instead:
`conda install -c conda-forge cartopy`, then `pip install` the rest of
`requirements.txt`.

## Usage

```bash
python make_maps.py                        # all 3 variables, all 15 maps (surface)
python make_maps.py --variables temp ph     # just a subset
python make_maps.py --depth-index 10        # a different fixed model level
python make_maps.py --months 5 6 7          # Jun-Aug mean instead of annual (0-indexed, 0=Jan)
python make_maps.py --depth-mode bottom     # seafloor conditions -- see below
python make_maps.py --out-dir my_figures
```

**What to expect when you run it**: no NetCDF file is ever downloaded in
full or saved to disk — each variable/scenario file is opened remotely and
only the depth level(s)/month(s) actually needed are pulled over the
network. For the default surface/annual-mean maps this is still a real
transfer: roughly **400 MB per variable per scenario** (~3.6 GB and 4-5
minutes for the full default run of all 3 variables). A stable internet
connection is required for the whole run; nothing is resumable mid-file —
if it's interrupted partway through a variable, that variable's fetches
restart from scratch on the next run (no partial caching).

**`--depth-mode bottom` (seafloor conditions) costs several times more
than the surface default** — NEP36-CanOE's bathymetry varies across the
domain, so there's no single fixed depth level that means "seafloor"
everywhere; each grid column's own deepest valid model level has to be
found instead, which means pulling (most of) the full depth column rather
than one shallow slice. Measured: **~470 MB and ~160s per variable per
scenario**, so roughly **25 minutes and ~4.2 GB** for the full 3-variable
seafloor batch, on top of (not instead of) the surface batch's cost above.
A transient server error partway through loses whatever that run had
fetched so far for the variable in progress (nothing is written to disk
until all 3 scenarios for a variable are in) — the code retries individual
failed requests a few times automatically, but a long-enough outage would
still need a rerun from the start of that variable.

On the very first run, `cartopy` will also download a small Natural Earth
coastline/land shapefile (a few MB, unrelated to the model data, cached by
cartopy itself afterward) to draw coastlines.

## The cautionary mask

NEP36-CanOE ships a mask flagging two kinds of regions where the model
output "should be used cautiously or not at all": the open-boundary fringe
of the domain, and the narrow, convoluted channels/inlets along the real BC
coastline (which the model's 1/36° grid doesn't fully resolve). 

- `mask == 1` → trustworthy
- `mask == 0` → use with caution or not at all (also true of every land
  cell, incidentally)

Every map greys out the `mask == 0` area, with alpha scaling by
`(1 - mask)` (see `nep36_visualizer/mask_overlay.py`). **Note**: the real
mask file is binary (only ever 0.0 or 1.0 — no in-between values), so in
practice this renders as a single flat grey tone over the flagged region,
not a graded light/dark distinction, even though the overlay code is
written generically enough to render graded shades if a future version of
the mask ever provides them.

