"""All project constants in one place: dataset URLs, file naming, variable
metadata, and the default depth/time-averaging choices used for every map.

If DFO reorganizes the Open Government Portal records, this is the only
file that should need to change (see CLAUDE.md for the record IDs' history).
"""

# One Open Government Portal record per climate scenario. Each record's
# "attachments/" path serves the individual NetCDF files directly over HTTP
# with byte-range support (confirmed 2026-11-27 -- see CLAUDE.md), which is
# what lets remote_data.py stream slices instead of downloading whole files.
BASE_URLS = {
    "historical": "https://api-proxy.edh-cde.dfo-mpo.gc.ca/catalogue/records/5551969d-f94c-406b-b849-50b49d32290f/attachments/",
    "RCP45": "https://api-proxy.edh-cde.dfo-mpo.gc.ca/catalogue/records/33974622-3acf-4f22-86c1-09b92fa91b2d/attachments/",
    "RCP85": "https://api-proxy.edh-cde.dfo-mpo.gc.ca/catalogue/records/d35d85c1-ae76-4f83-96f4-1b6d1c7dee60/attachments/",
}

YEAR_RANGES = {
    "historical": "1986-2005",
    "RCP45": "2046-2065",
    "RCP85": "2046-2065",
}

SCENARIOS = ("historical", "RCP45", "RCP85")

# e.g. NEP36-CanOE_temp_historical_1986-2005_monthly.nc
FILENAME_TEMPLATE = "NEP36-CanOE_{file_tag}_{scenario}_{years}_monthly.nc"

# The cautionary mask is one file, identical across all three scenario
# records (same model domain/grid regardless of forcing period) -- always
# pulled from the historical record for a single canonical source.
MASK_FILENAME = "NEP36-CanOE-MASK.nc"
MASK_SCENARIO = "historical"

# variable key -> (NetCDF filename tag, NetCDF variable name, display name,
# units for the colorbar label, cmocean colormap for the absolute maps).
# The anomaly maps (RCP - historical) all use cmocean's diverging "balance"
# map, per the project request.
VARIABLES = {
    "temp": dict(
        file_tag="temp",
        nc_var="temp",
        display_name="Temperature",
        units="°C",
        cmap_absolute="thermal",   # requested explicitly
    ),
    "ph": dict(
        file_tag="PH",
        nc_var="PH",
        display_name="pH",
        units="",
        # No cmocean colormap is specific to pH. "matter" is a judgment
        # call (sequential, commonly used for ocean-acidification figures)
        # -- override here if the working group wants something else.
        cmap_absolute="matter",
    ),
    "o2": dict(
        file_tag="O2",
        nc_var="O2",
        display_name="Dissolved Oxygen",
        units="mmol m$^{-3}$",
        # cmocean's "oxy" colormap is purpose-built for dissolved oxygen.
        cmap_absolute="oxy",
    ),
}

CMAP_ANOMALY = "balance"

# NEP36-CanOE has 50 vertical levels (deptht index 0 is the shallowest,
# ~0.49 m). The project request didn't specify a depth or a month, so these
# two defaults are a judgment call, not something derived from the data:
#   - DEFAULT_DEPTH_INDEX = 0  -> "surface" map
#   - DEFAULT_MONTHS = all 12  -> annual-mean map (each file already holds
#     Jan-Dec *climatological* monthly means for its 20-year period, so
#     averaging across all 12 gives a period-mean surface map)
# Override via make_maps.py's --depth-index / --months flags.
DEFAULT_DEPTH_INDEX = 0
DEFAULT_MONTHS = list(range(12))

# Alpha (0-1) applied to the grey cautionary-mask overlay where mask == 1.
# mask_overlay.py scales this linearly by the mask's own value, so it will
# automatically produce lighter/darker grey if a future mask file carries
# graded values -- see that module's docstring for why today's real mask
# file is actually binary (0.0 / 1.0 only) rather than graded.
MASK_MAX_ALPHA = 0.75
MASK_GREY = 0.45

FIGURES_DIR = "figures"
FIGURE_DPI = 200
