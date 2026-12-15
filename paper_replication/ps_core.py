"""Numerical reference for Du’s fr(0), default candidate screen and repeated adjacent merging."""

import numpy as np


def logt(x, r=0.3):
    x = np.asarray(x, float)
    n, T = x.shape
    empty = {"beta": np.nan, "tstat": np.nan, "se": np.nan, "nreg": T - int(np.floor(r * T + 0.5))}
    if n < 2 or not np.isfinite(x).all() or np.any(x.mean(axis=0) <= 0):
        return empty
    H = ((x / x.mean(axis=0) - 1) ** 2).mean(axis=0)
    if (H <= 0).any():
        return empty
    p = int(np.floor(r * T + 0.5))
    tt = np.arange(1, T + 1)[p:]
    if p < 1 or len(tt) < 4:
        return empty
    y = np.log(H[0] / H[p:]) - 2 * np.log(np.log(tt))
    X = np.column_stack([np.log(tt), np.ones(len(tt))])
    inv = np.linalg.inv(X.T @ X)
    b = inv @ X.T @ y
    e = y - X @ b
    e = e - e.mean()
    m = len(e)
    den = e[:-1] @ e[:-1]
    if den < 1e-27:
        return {**empty, "beta": float(b[0])}
    rho = e[:-1] @ e[1:] / den
    a2 = 4 * rho**2 / (1 - rho) ** 4 if abs(rho - 1) > 1e-12 else np.inf
    band = 1.3221 * (a2 * m) ** 0.2
    omega = e @ e / (m - 1)
    if np.isfinite(band) and band > 1e-12:
        for lag in range(1, m - 1):
            z = lag / band
            q = 1.2 * np.pi * z
            kernel = 25 / (12 * np.pi**2 * z * z) * (np.sin(q) / q - np.cos(q))
            omega += 2 * kernel * (e[: m - 1 - lag] @ e[lag : m - 1]) / (m - 1)
    if not np.isfinite(omega) or omega <= 0:
        return {**empty, "beta": float(b[0])}
    se = np.sqrt(inv[0, 0] * omega)
    return {"beta": float(b[0]), "tstat": float(b[0] / se), "se": float(se), "nreg": m}


def cluster(x, r=0.3, cr=0.0, incr=0.05, maxcr=50.0, trace=None):
    x = np.asarray(x, float)
    n, T = x.shape
    cache = {}
    if trace is None:
        trace = []

    def test(ids):
        k = tuple(sorted(ids))
        if k not in cache:
            cache[k] = logt(x[list(k)], r)["tstat"]
            if not np.isfinite(cache[k]):
                raise ArithmeticError(f"Undefined candidate test for rows {k}")
        return cache[k]

    active_cr = cr

    def find(ids):
        nonlocal active_cr
        order = sorted(ids, key=lambda i: (-x[i, -1], i))
        start = None
        for a in range(len(order) - 1):
            if test(order[a : a + 2]) > -1.65:
                start = a
                break
        if start is None:
            return []
        best = -np.inf
        core_stats = []
        core = []
        for end in range(start + 2, len(order) + 1):
            t = test(order[start:end])
            if not np.isfinite(t):
                break
            core_stats.append(float(t))
            if t > best:
                best = t
                core = order[start:end]
            if t <= -1.65:
                break
        if not core:
            return []
        cand = [i for i in order if i not in core]
        addition = {i: test(core + [i]) for i in cand}
        threshold = active_cr
        selected = core + [i for i in cand if addition[i] > threshold]
        while test(selected) <= -1.65 and len(selected) > len(core) and (threshold < maxcr):
            threshold += incr
            selected = core + [i for i in cand if addition[i] > threshold]
        if test(selected) <= -1.65:
            selected = core
        active_cr = threshold
        trace.append(
            {
                "core_stats": core_stats,
                "stage": "find",
                "remaining": ids.copy(),
                "order": order,
                "core": core.copy(),
                "admission_stats": addition.copy(),
                "threshold": threshold,
                "selected": selected.copy(),
            }
        )
        return selected

    remaining = list(range(n))
    clubs = []
    while len(remaining) >= 2:
        if clubs and test(remaining) > -1.65:
            trace.append({"stage": "remainder", "members": remaining.copy(), "t": test(remaining)})
            clubs.append(remaining)
            remaining = []
            break
        c = find(remaining)
        if not c:
            break
        clubs.append(c)
        remaining = [i for i in remaining if i not in c]
    trace.append({"stage": "initial", "clubs": [c.copy() for c in clubs]})
    initial = len(clubs)
    while len(clubs) > 1:
        merged = [clubs[0]]
        for c in clubs[1:]:
            trace.append(
                {
                    "stage": "merge",
                    "left": merged[-1].copy(),
                    "right": c.copy(),
                    "t": test(merged[-1] + c),
                }
            )
            if test(merged[-1] + c) > -1.65:
                merged[-1] = merged[-1] + c
            else:
                merged.append(c)
        if len(merged) == len(clubs):
            break
        clubs = merged
    labels = np.full(n, -1, int)
    for k, c in enumerate(clubs, 1):
        labels[c] = k
    return (labels, initial)
