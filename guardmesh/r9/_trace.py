"""Bidirectional ridge tracing. Only compute features used by the deployed R9 vote."""

import numpy as np
from scipy.ndimage import (
    binary_dilation, distance_transform_edt, gaussian_filter, gaussian_filter1d,
    map_coordinates,
)

_RADIUS = 17
_OFF = np.arange(-_RADIUS, _RADIUS + 1, dtype=np.float32)


def quads(a):
    return np.stack([a[:-1, :-1], a[:-1, 1:], a[1:, 1:], a[1:, :-1]], 2)


def _unit(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1.e-6)


def _rays(old, parts, pivot):
    """Trace to the nearest edge of each cell's own branch, then to the cell."""
    uv = np.argwhere(parts > 0)
    seam = uv.copy()
    attached = np.zeros(len(uv), bool)
    labels = parts[tuple(uv.T)]
    for j in range(1, int(parts.max()) + 1):
        rim = old & binary_dilation(parts == j)
        if rim.any():
            idx = labels == j
            nearest = distance_transform_edt(~rim, return_distances=False, return_indices=True)
            seam[idx] = nearest[:, uv[idx, 0], uv[idx, 1]].T
            attached[idx] = True
    path = seam[:, None] + (pivot - seam)[:, None] * np.linspace(1, 0, 22)[None, :, None]
    tip = seam[:, None] + (uv - seam)[:, None] * np.linspace(.2, 1., 5)[None, :, None]
    return np.linalg.norm(seam - pivot, axis=1), attached, np.concatenate([path, tip], 1)


def _profiles(x, valid, path):
    q = quads(x)
    a, b, c, d = np.moveaxis(q, 2, 0)
    field = _unit(np.cross(c - a, d - b))
    # A seed may be on the outermost vertex. Clamp the half-cell pivot to
    # the grid for support lookup, consistent with nearest-edge sampling.
    pos = np.clip(np.rint(path).astype(int), 0, np.array(valid.shape) - 1)
    support = valid[tuple(pos.transpose(2, 0, 1))]
    near = distance_transform_edt(~valid, return_distances=False, return_indices=True)
    coords = path.transpose(2, 0, 1)

    def sample(values):
        return np.stack([map_coordinates(v[tuple(near)], coords, order=1, mode='nearest')
                         for v in np.moveaxis(values, -1, 0)], 2)

    return sample(q.mean(2)), _unit(sample(field)), support


def _lattice(gray, layer):
    """Estimate the motion of brightness contours between stations."""
    tissue = gaussian_filter1d(gray, 1., axis=2, mode='nearest')
    surface = gaussian_filter1d(layer, .88, axis=2, mode='nearest')
    dx = np.gradient(tissue, axis=2)
    dn = (dx[:, 1:] + dx[:, :-1]) * .5

    def avg(v):
        return gaussian_filter1d(v, 2, axis=2, mode='nearest')

    velocity = np.clip(-avg(dn * np.diff(tissue, axis=1)) / (avg(dn ** 2) + 12.), -2., 2.)
    contrast = tissue - avg(avg(tissue))
    weight = (.65 * surface + .25 * np.clip(contrast / 22, -1, 1)
              + .1 * np.clip((tissue - 60) / 70, 0, 1))
    return weight, velocity


def _propagate(weight, velocity):
    n, t, w = weight.shape
    score = weight[:, 0].copy()
    steps = np.arange(-3, 4)
    dest = np.arange(w)
    prev = dest[:, None] - steps[None, :]
    mask = (prev < 0) | (prev >= w)
    prev = np.clip(prev, 0, w - 1)
    back = np.empty((t - 1, n, w), np.int16)
    for j in range(1, t):
        motion = velocity[:, j - 1]
        cost = (score[:, prev] - .12 * (steps.astype('f') - motion[:, prev]) ** 2
                - .035 * np.abs(steps).astype('f'))
        cost[:, mask] = -1.e5
        winner = cost.argmax(2)
        back[j - 1] = prev[dest, winner]
        score = cost.max(2) + weight[:, j]
    return score, back


def _tracks(layer, gray):
    weight, v = _lattice(gray, layer)
    anchored = weight.copy()
    anchored[:, 0] -= .65 * _OFF ** 2
    forward, ptr = _propagate(anchored, v)
    inward, rev = _propagate(weight[:, ::-1], -v[:, ::-1])

    def path(pointers, end):
        rows = np.arange(len(end))
        seq = [end]
        for b in pointers[::-1]:
            seq.append(b[rows, seq[-1]])
        return np.stack(seq[::-1], 1) - _RADIUS

    f = path(ptr, forward.argmax(1))
    reverse = path(rev, inward.argmax(1))[:, ::-1]
    _, free = _propagate(weight, v)
    competitors = []
    for side in (-1, 1):
        outer = _OFF * side >= 6
        end = np.where(outer, weight[:, -4:].mean(1) - .012 * np.abs(_OFF), -1.e5).argmax(1)
        competitors.append(path(free, end))
    back = path(free, (weight[:, -1] - .55 * _OFF ** 2).argmax(1))
    return f, back, reverse, competitors


def _features(center, normals, valid, depth, ct, m7):
    points = center[:, :, None, :] + normals[:, :, None, :] * _OFF[None, None, :, None]
    indices = points[..., ::-1].transpose(3, 0, 1, 2)

    def sample(volume):
        return map_coordinates(volume, indices, output=np.float32, order=1, mode='nearest')

    layer = sample(m7) / 255.
    f, b, reverse, rivals = _tracks(layer, sample(ct))

    def close(track):
        strength = np.take_along_axis(layer, (track + _RADIUS)[..., None], axis=2)[..., 0]
        return (abs(track - f) >= 5) & (abs(track - f) < 12) & (strength > .45)

    # R9 stored these values in float32 and used quantized M7 for the vote.
    direction = (normals * normals[:, :1]).sum(-1)[:, 22:].mean(1)
    loose = abs(reverse[:, 11:22]).mean(1).astype('f') >= 5
    nearby = (close(rivals[0]) | close(rivals[1]))[:, 22:].mean(1).astype('f') > .5
    signal = (layer * 255).astype('u1') / 255.
    missing = (signal[:, :, abs(_OFF) <= 2].max(2) < .45).mean(1)
    near = signal[:, :, (abs(_OFF) >= 6) & (abs(_OFF) < 12)].max(2) > .45
    rise = near[:, 18:].mean(1) - near[:, :14].mean(1)
    disagreement = (abs(f - b) > 4).mean(1)
    opening = (abs(rivals[0] - rivals[1]) >= 18).mean(1)
    return np.stack([depth.astype('f'), direction.astype('f'), valid.mean(1).astype('f'),
                     rise, loose, disagreement, opening, nearby, missing], 1)


def _smooth(parts, values):
    """Only average within a single edge-connected branch."""
    out = np.zeros_like(values, dtype=float)
    labels = parts[parts > 0]
    for j in np.unique(labels):
        mask = parts == j
        field = np.zeros((*parts.shape, values.shape[1]))
        field[mask] = values[labels == j]
        mass = gaussian_filter(mask.astype(float), 2.)[mask, None]
        out[labels == j] = gaussian_filter(field, (2., 2., 0))[mask] / mass
    return out


def votes(x, old, parts, pivot, ct, m7):
    depth, attached, path = _rays(old, parts, pivot)
    centers, normals, valid = _profiles(x, old | (parts > 0), path)
    # Bound dynamic programming scratch space without changing front-wide averages.
    rows = []
    for i in range(0, len(depth), 512):
        s = slice(i, i + 512)
        rows.append(_features(centers[s], normals[s], valid[s], depth[s], ct, m7))
    a = np.concatenate(rows)
    if not np.isfinite(a).all():
        raise ValueError('Invalid R9 trajectories')
    depth, direction, support, rise, loose, disagree, opening, close, missing = _smooth(parts, a).T
    good = attached & (support > .91) & (direction > .88) & (depth >= 9)
    short = np.median(a[:, 0]) < 18
    arrival = (a[:, 3] > .6).mean() > .5
    static = good & (missing < .3) & ~((rise > .42) & arrival)
    ambiguity = a[:, 4].mean()
    divergent = (a[:, 5] > .15).mean()
    if ambiguity <= .20 and divergent <= .10:
        return good & (missing < .4) & (disagree < .25) & (loose < .75)
    if short:
        return (static & (loose < .4) & (opening < .4) & (disagree < .05)
                & (close < .35) & (direction > .97))
    ambiguous = (loose > .55) & (opening > .65)
    switch = (disagree > .20) | ((close > .65) & (opening > .65) & (loose > .65))
    switch |= (direction < .96) & (depth < 24)
    if ambiguity > .7:
        switch |= loose > .6
    if divergent < .05 and ambiguity < .65:
        parallel = (direction > .98) & (opening > .65) & (disagree < .20)
        switch &= ~parallel
        ambiguous &= ~parallel
    return static & ~switch & ~(ambiguous & (disagree > .05))
