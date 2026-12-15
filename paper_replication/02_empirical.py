"""Executable Python replication of the Stata specifications for this release."""

from pathlib import Path
from functools import lru_cache
import json
import numpy as np
import pandas as pd
from ps_core import cluster, logt

ROOT = Path(__file__).resolve().parent
PRE = ROOT / "prepared"
OUT = ROOT / "results" / "python"


def save(df, name):
    pd.DataFrame(df).to_csv(
        OUT / (name + ".csv"), index=False, encoding="utf-8-sig", float_format="%.17g"
    )


def classify(x, trim, cr):
    fit = logt(x, trim)
    if not np.isfinite(fit["tstat"]):
        raise ValueError("Undefined full-panel test")
    if np.unique(x[:, -1]).size != len(x):
        raise ValueError("Terminal scores are tied; a tie rule must be audited")
    if fit["tstat"] >= -1.65:
        final = np.ones(len(x), dtype=int)
        return fit, final.copy(), final
    trace = []
    final, _ = cluster(x, r=trim, cr=cr, trace=trace)
    groups = next(item["clubs"] for item in trace if item["stage"] == "initial")
    initial = np.full(len(x), -1, dtype=int)
    for g, members in enumerate(groups, 1):
        initial[members] = g
    return fit, initial, final


def paired(a, b):
    i, j = np.triu_indices(len(a), 1)
    left = (a[i] == a[j]) & (a[i] > 0)
    right = (b[i] == b[j]) & (b[i] > 0)
    joint = (a > 0) & (b > 0)
    both = joint[i] & joint[j]
    u = left | right
    intersection = left & right
    changed = left ^ right
    return dict(
        npairs=len(i),
        same_ew=int(left.sum()),
        same_en=int(right.sum()),
        overlap=int(intersection.sum()),
        union_n=int(u.sum()),
        changed=int(changed.sum()),
        jaccard=intersection.sum() / u.sum() if u.any() else np.nan,
        common_city=int(joint.sum()),
        common_pairs=int(both.sum()),
        common_diff=int(changed[both].sum()),
        common_j=intersection[both].sum() / u[both].sum() if u[both].any() else np.nan,
    )


def matrix_rho(a, b):
    ar = pd.DataFrame(a).rank(axis=0).to_numpy()
    br = pd.DataFrame(b).rank(axis=0).to_numpy()
    return np.array([np.corrcoef(p, q)[0, 1] for p, q in zip(ar.T, br.T)])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    panel = pd.read_stata(PRE / "panels.dta")
    plan = pd.read_stata(PRE / "design.dta")
    cities = panel[["city_id", "city_name"]].drop_duplicates().sort_values("city_id")
    ids = cities.city_id.to_numpy()
    names = cities.city_name.to_numpy()
    pivot = {}
    for k, p in panel.groupby("panel_id"):
        ew = p.pivot(index="city_id", columns="year", values="ew").reindex(ids)
        en = p.pivot(index="city_id", columns="year", values="en").reindex(ids)
        pivot[k] = (ew.columns.to_numpy(), ew.to_numpy(), en.to_numpy())

    def data(panel_id, start, end, step):
        yrs, ew, en = pivot[panel_id]
        keep = (yrs >= start) & (yrs <= end)
        a, b = ew[:, keep], en[:, keep]
        if step == 0:
            b = a
        elif step < 100:
            b = (1 - step / 100) * a + step / 100 * b
        return yrs[keep], a, b

    @lru_cache(maxsize=None)
    def get_fit(panel_id, start, end, step, trim, cr):
        _, _, v = data(panel_id, start, end, step)
        return classify(v, trim, cr)

    result, members, annual, within, leave, transition = [], [], [], [], [], []
    decisions = []
    diagnostics = []
    base_a = base_b = None
    for s in plan.itertuples(index=False):
        y, a, b = data(s.panel_id, s.start, s.stop_year, s.step)
        keys = (s.panel_id, s.start, s.stop_year)
        f1, i1, c1 = get_fit(*keys, 0, s.trim, s.cr)
        f2, i2, c2 = get_fit(*keys, s.step, s.trim, s.cr)
        yr_rho = matrix_rho(a, b)
        corr = np.corrcoef(a.ravel(), b.ravel())[0, 1]
        row = dict(
            run_id=s.run_id,
            periods=len(y),
            nreg=f1["nreg"],
            pearson=corr,
            spearman=yr_rho.mean(),
            beta_ew=f1["beta"],
            t_ew=f1["tstat"],
            beta_en=f2["beta"],
            t_en=f2["tstat"],
        )
        for key, ini, end in [("ew", i1, c1), ("en", i2, c2)]:
            row["initial_" + key] = len(set(ini[ini > 0]))
            row["final_" + key] = len(set(end[end > 0]))
            row["uncl_" + key] = sum(end < 0)
        if s.family == "base":
            base_a, base_b = c1, c2
            idx1, idx2 = np.triu_indices(len(ids), 1)
            cp = pd.DataFrame(
                {"id1": ids[idx1], "id2": ids[idx2], "name1": names[idx1], "name2": names[idx2]}
            )
            for k, c in [("ew", c1), ("en", c2)]:
                cp["same_" + k] = ((c[idx1] == c[idx2]) & (c[idx1] > 0)).astype(int)
            save(cp, "baseline_pairs")
            for scheme, mat, lab in [("ew", a, c1), ("en", b, c2)]:
                for g in sorted(set(lab[lab > 0])):
                    mask = lab == g
                    sub = mat[mask]
                    rel = (sub / mat.mean(axis=0)).mean(axis=0)
                    for year, level, h in zip(y, sub.mean(axis=0), rel):
                        transition.append(
                            dict(
                                scheme=scheme,
                                club=g,
                                year=year,
                                n_city=sum(mask),
                                mean_index=level,
                                mean_h=h,
                            )
                        )
                    fit = logt(sub, s.trim)
                    within.append(
                        dict(
                            scheme=scheme,
                            club=g,
                            n_city=sum(mask),
                            beta=fit["beta"],
                            tstat=fit["tstat"],
                        )
                    )
                    if len(sub) > 2:
                        for j, city in enumerate(ids[mask]):
                            leave.append(
                                dict(
                                    scheme=scheme,
                                    club=g,
                                    omitted_id=city,
                                    tstat=logt(np.delete(sub, j, axis=0), s.trim)["tstat"],
                                )
                            )
        if s.family == "path":
            trace = []
            if f2["tstat"] < -1.65:
                traced, _ = cluster(b, r=s.trim, cr=s.cr, trace=trace)
                np.testing.assert_array_equal(traced, c2)
            # Subset tests at the four observed changes of the revised baseline.
            if s.step in [28, 29, 32, 33, 43, 44, 51, 52]:
                first = trace[0]
                cutoff = -1.65
                if s.step in [28, 29]:
                    gate = "remainder_37"
                    subset = sorted(set(range(len(ids))) - set(first["selected"]))
                elif s.step in [43, 44]:
                    gate = "top_three"
                    subset = first["order"][:3]
                else:
                    cutoff = first["threshold"]
                    city = "苏州" if s.step in [32, 33] else "无锡"
                    gate = "candidate_suzhou" if city == "苏州" else "candidate_wuxi"
                    subset = first["core"] + [names.tolist().index(city)]
                diagnostic = logt(b[subset], s.trim)
                diagnostics.append(
                    dict(
                        run_id=s.run_id,
                        step=s.step,
                        gate=gate,
                        n_city=len(subset),
                        beta=diagnostic["beta"],
                        tstat=diagnostic["tstat"],
                        cutoff=cutoff,
                        above=int(diagnostic["tstat"] > cutoff),
                    )
                )
            decisions.append({"run_id": int(s.run_id), "step": int(s.step), "trace": trace})
        row.update(paired(c1, c2))
        for scheme, lab, anchor in [("ew", c1, base_a), ("en", c2, base_b)]:
            compare = paired(lab, anchor)
            row["base_diff_" + scheme] = compare["changed"]
            row["base_j_" + scheme] = compare["jaccard"]
        result.append(row)
        annual.extend(dict(run_id=s.run_id, year=int(yr), rho=rho) for yr, rho in zip(y, yr_rho))
        members.extend(
            dict(
                run_id=s.run_id,
                city_id=city_id,
                city_name=name,
                init_ew=u,
                init_en=v,
                final_ew=w,
                final_en=x,
            )
            for city_id, name, u, v, w, x in zip(ids, names, i1, i2, c1, c2)
        )
    for table, name in [
        (result, "summary"),
        (annual, "annual"),
        (members, "membership"),
        (within, "club_tests"),
        (leave, "leave_one"),
        (transition, "transition"),
    ]:
        save(table, name)
    save(diagnostics, "decision_checks")
    (OUT / "trace.json").write_text(json.dumps(decisions, ensure_ascii=False), encoding="utf-8")
    print(
        f"Python reference: completed {len(result)} specifications; {len(members)} city-classification comparisons."
    )


if __name__ == "__main__":
    main()
