"""Verify the released results; --stata also checks the locally executed Stata files."""

from functools import lru_cache
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import entropy, spearmanr
from checks.independent_ps import test, labels

ROOT = Path(__file__).resolve().parent
PRE = ROOT / "prepared"
REF = ROOT / "results" / "python"
DIMS = [
    ["internet", "mobile", "telecom"],
    ["finance", "parcel"],
    ["rd", "science", "students", "inventions"],
]


def load(pre, name):
    return pd.read_csv(pre / (name + ".csv"), float_precision="round_trip")


def independent_scores(raw, internal="linear", flat=False):
    data = raw.copy()
    logbook = []
    for city, g in raw.groupby(level=0):
        for col in ["快递业务量（万件）", "R&D经费内部支出", "电信业务收入（万元）"]:
            series = g[col].droplevel(0).sort_index()
            if series.notna().all():
                continue
            true = series.dropna()
            growth = 1 + np.median(np.expm1(np.diff(np.log(true)) / np.diff(true.index)))
            gfactor = 1 if flat else growth
            interp = (np.log(series) if internal == "log" else series).interpolate(
                method="index", limit_area="inside"
            )
            if internal == "log":
                interp = np.exp(interp)
            for year in series.index[series.isna()]:
                if year < true.index[0]:
                    value = true.iloc[0] / gfactor ** (true.index[0] - year)
                elif year > true.index[-1]:
                    value = true.iloc[-1] * gfactor ** (year - true.index[-1])
                else:
                    value = interp.loc[year]
                data.at[(city, year), col] = value
                logbook.append((city, year, col, value))
    p = data["pop"]
    z = pd.DataFrame(
        dict(
            internet=data.internet_users / p,
            mobile=data.mobile_users / p,
            telecom=data["电信业务收入（万元）"] / p,
            parcel=data["快递业务量（万件）"] / p,
            finance=(
                data["普惠金融使用深度指数"]
                + data["普惠金融覆盖范围指数"]
                + data["普惠金融数字化水平"]
            )
            / 3,
            rd=data["R&D经费内部支出"] / p,
            science=data["科学技术支出（万元）"] / data["公共财政支出（万元）"],
            students=data["普通高等学校在校学生数"] / p,
            inventions=data["当年申请的关键数字技术发明数量"] / p,
        )
    )
    z = (z - z.min()) / (z.max() - z.min())
    a, b = [], []
    for group in DIMS:
        matrix = z[group].to_numpy()
        info = 1 - entropy(matrix, axis=0) / np.log(len(z))
        a.append(np.mean(matrix, axis=1))
        b.append(np.average(matrix, axis=1, weights=info))
    return np.stack(a), np.stack(b), logbook


def check_archived():
    archive = pd.read_stata(ROOT / "checks" / "archived_stata.dta")
    recorded = pd.read_excel(ROOT / "checks" / "archived_fit.xlsx").set_index("index_type")
    for key, scheme, prefix in [
        ("digital_economy_index", "Equal", "eq"),
        ("entropy_index", "Entropy", "en"),
    ]:
        v = archive.pivot(index="city_id", columns="year", values=key)
        want = archive.drop_duplicates("city_id").set_index("city_id").loc[v.index]
        np.testing.assert_allclose(test(v.values), recorded.at[scheme, "logt_t"], rtol=0, atol=1e-6)
        ini, fin = labels(v.values)
        for a, k in [(ini, "initial"), (fin, "final")]:
            np.testing.assert_array_equal(a, want[prefix + "_" + k + "_M"].fillna(-1))


def pair_set(cities, labs):
    return {(i, j) for i, j in combinations(cities, 2) if labs[i] > 0 and labs[i] == labs[j]}


def check_current(plan, panels):
    output = load(REF, "summary").set_index("run_id")
    recorded = load(REF, "membership")
    yearly = load(REF, "annual").set_index(["run_id", "year"])
    piv = {k: v for k, v in panels.groupby("panel_id")}

    @lru_cache(maxsize=None)
    def get(k, start, end, step):
        x = piv[k]
        x = x[x.year.between(start, end)]
        v = x.pivot(index="city_id", columns="year", values="ew")
        w = x.pivot(index="city_id", columns="year", values="en")
        return (1 - step / 100) * v + step / 100 * w if 0 < step < 100 else (v if step == 0 else w)

    @lru_cache(maxsize=None)
    def output_for(k, start, end, step, r, cr):
        v = get(k, start, end, step)
        ai, af = labels(v.values, cr, r)
        return test(v.values, r), ai, af

    maxerr = 0
    for s in plan.itertuples(index=False):
        sr = output.loc[s.run_id]
        lab = recorded[recorded.run_id.eq(s.run_id)].set_index("city_id").sort_index()
        a = get(s.panel_id, s.start, s.stop_year, 0)
        b = get(s.panel_id, s.start, s.stop_year, s.step)
        for scheme, step in [("ew", 0), ("en", s.step)]:
            t, i, c = output_for(s.panel_id, s.start, s.stop_year, step, s.trim, s.cr)
            np.testing.assert_allclose(t, sr["t_" + scheme], atol=1e-7, rtol=0)
            maxerr = max(maxerr, abs(t - sr["t_" + scheme]))
            np.testing.assert_array_equal(i, lab["init_" + scheme])
            np.testing.assert_array_equal(c, lab["final_" + scheme])
        rho = [spearmanr(a[y], b[y]).statistic for y in a.columns]
        np.testing.assert_allclose(yearly.loc[s.run_id].sort_index().rho, rho, rtol=0, atol=1e-12)
        np.testing.assert_allclose(sr.spearman, np.mean(rho), atol=1e-12, rtol=0)
        cities = lab.index.to_list()
        l = lab.final_ew.to_dict()
        r = lab.final_en.to_dict()
        A, B = pair_set(cities, l), pair_set(cities, r)
        common = [j for j in cities if min(l[j], r[j]) > 0]
        C, D = pair_set(common, l), pair_set(common, r)
        assert (len(A & B), len(A | B), len(A ^ B), len(C ^ D)) == (
            sr.overlap,
            sr.union_n,
            sr.changed,
            sr.common_diff,
        )
        assert (len(common), len(common) * (len(common) - 1) // 2) == (
            sr.common_city,
            sr.common_pairs,
        )
        if A | B:
            np.testing.assert_allclose(len(A & B) / len(A | B), sr.jaccard, atol=1e-12)
        if C | D:
            np.testing.assert_allclose(len(C & D) / len(C | D), sr.common_j, atol=1e-12)
    return maxerr, output_for.cache_info().currsize


def check_stata():
    out = ROOT / "results" / "stata"
    if not (out / "_SUCCESS.txt").is_file():
        raise RuntimeError("Run 02_empirical.do in Stata to completion first.")
    keys = {
        "summary": ["run_id"],
        "membership": ["run_id", "city_id"],
        "annual": ["run_id", "year"],
        "club_tests": ["scheme", "club"],
        "leave_one": ["scheme", "club", "omitted_id"],
        "baseline_pairs": ["id1", "id2"],
        "transition": ["scheme", "club", "year"],
        "decision_checks": ["run_id", "step", "gate"],
    }
    for name, ids in keys.items():
        a = load(REF, name).set_index(ids).sort_index()
        b = load(out, name).set_index(ids).sort_index()
        assert a.index.equals(b.index) and set(a) == set(b), name
        for col in a:
            if pd.api.types.is_numeric_dtype(a[col]):
                atol = 1e-6 if col.startswith(("t_", "tstat", "beta")) else 1e-10
                np.testing.assert_allclose(
                    a[col], b[col], rtol=0, atol=atol, equal_nan=True, err_msg=name + "." + col
                )
            else:
                np.testing.assert_array_equal(
                    a[col].to_numpy(), b[col].to_numpy(), err_msg=name + "." + col
                )
    print("Local native Stata results match the reference in all eight exports.")
