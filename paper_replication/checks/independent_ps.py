"""Independent OLS / covariance-matrix check of Du's default Mata specification."""

from functools import lru_cache
import numpy as np


def test(panel, r=0.30):
    n_time = panel.shape[1]
    cut = int(np.floor(r * n_time + 0.5))
    time = np.arange(1, n_time + 1)[cut:]
    h = np.var(panel / panel.mean(0), axis=0)
    y = np.log(h[0] / h[cut:]) - 2 * np.log(np.log(time))
    X = np.column_stack([np.log(time), np.ones(len(time))])
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    e = y - X @ b
    e -= e.mean()
    rho = (e[:-1] @ e[1:]) / (e[:-1] @ e[:-1])
    bw = 1.3221 * (4 * rho**2 * len(e) / (1 - rho) ** 4) ** 0.2
    # Du's off-diagonals use residuals 1,...,m-1; all m are on the diagonal.
    W = np.eye(len(e))
    for i in range(len(e) - 1):
        for j in range(i + 1, len(e) - 1):
            z = (j - i) / bw
            q = 1.2 * np.pi * z
            W[i, j] = W[j, i] = 25 / (12 * np.pi**2 * z**2) * (np.sin(q) / q - np.cos(q))
    variance = np.linalg.inv(X.T @ X)[0, 0] * (e @ W @ e) / (len(e) - 1)
    return b[0] / np.sqrt(variance)


def labels(panel, cr=0.0, r=0.3):
    @lru_cache(maxsize=None)
    def cached(ids):
        v = test(panel[list(ids)], r)
        if not np.isfinite(v):
            raise ArithmeticError("Undefined candidate test in the independent check")
        return v

    def t(ids):
        return cached(tuple(sorted(ids)))

    def encode(groups):
        a = np.full(len(panel), -1, dtype=int)
        for i, g in enumerate(groups, 1):
            a[g] = i
        return a

    remaining = list(range(len(panel)))
    if t(remaining) >= -1.65:
        a = encode([remaining])
        return a.copy(), a
    clubs = []
    while len(remaining) > 1:
        if clubs and t(remaining) > -1.65:
            clubs.append(remaining)
            break
        order = sorted(remaining, key=lambda j: (-panel[j, -1], j))
        start = next((j for j in range(len(order) - 1) if t(order[j : j + 2]) > -1.65), None)
        if start is None:
            break
        choices = []
        for stop in range(start + 2, len(order) + 1):
            stat = t(order[start:stop])
            choices.append((stat, stop))
            if stat <= -1.65:
                break
        stop = max(choices, key=lambda item: item[0])[1]
        core = order[start:stop]
        candidates = {i: t(core + [i]) for i in order if i not in core}
        picked = core + [i for i, val in candidates.items() if val > cr]
        while t(picked) <= -1.65 and cr < 50 and len(picked) > len(core):
            cr += 0.05
            picked = core + [i for i, val in candidates.items() if val > cr]
        if t(picked) <= -1.65:
            picked = core
        clubs.append(picked)
        remaining = [i for i in remaining if i not in picked]
    initial = encode(clubs)
    while len(clubs) > 1:
        merged = [clubs[0].copy()]
        for club in clubs[1:]:
            if t(merged[-1] + club) > -1.65:
                merged[-1].extend(club)
            else:
                merged.append(club.copy())
        if len(merged) == len(clubs):
            break
        clubs = merged
    return initial, encode(clubs)
