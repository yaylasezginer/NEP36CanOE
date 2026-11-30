"""Build the grey cautionary-mask overlay drawn on top of every map.

**mask == 1 is the TRUSTWORTHY region, mask == 0 is flagged
for caution/exclusion.** Evidence: every land cell is 0 (never 1); the
literal domain-edge cells (the open-boundary strip the data dictionary
calls out by name) are 0; a point inside the convoluted Salish Sea channel
network (also called out by name) is 0; a point in the open continental-
shelf interior, away from the coast, is 1. 
mask_to_rgba's parameter is named `trust_mask`.
"""
import numpy as np

from . import config


def mask_to_rgba(
    trust_mask: np.ndarray,
    max_alpha: float = config.MASK_MAX_ALPHA,
    grey: float = config.MASK_GREY,
) -> np.ndarray:
    """trust_mask: 2D array, nominally in [0, 1], straight from the model's
    own 'mask' variable (1 = trustworthy, 0 = use cautiously / not at all --
    see this module's docstring for how that direction was confirmed).
    Returns an (ny, nx, 4) RGBA array suitable for passing straight to
    pcolormesh as its color array."""
    alpha = np.clip(1.0 - trust_mask, 0.0, 1.0) * max_alpha
    rgba = np.zeros(trust_mask.shape + (4,), dtype=np.float32)
    rgba[..., 0] = grey
    rgba[..., 1] = grey
    rgba[..., 2] = grey
    rgba[..., 3] = alpha
    return rgba
