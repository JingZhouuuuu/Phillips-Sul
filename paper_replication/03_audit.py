import hashlib, json
from pathlib import Path
from itertools import combinations
import numpy as np
import pandas as pd
from scipy.stats import spearmanr
import verify as v
from checks.independent_ps import test

R = Path(__file__).resolve().parent
P = R / "prepared"
D = R / "results/python"


def load(folder, name):
    return pd.read_csv(folder / (name + ".csv"), float_precision="round_trip")


def main():
    source = R / "data/shuju.xlsx"
    assert (
        hashlib.sha256(source.read_bytes()).hexdigest()
        == "b7f891e7954ae0505411f9571d1ead8f3dc89f9da117bf2764610186ce725c3e"
    )
    raw = pd.read_excel(source).set_index(["city_id", "year"]).sort_index()
    raw.city_name = raw.city_name.str.strip()
    raw.province = raw.province.str.strip()
    raw = raw[raw.index.get_level_values(1) <= 2023]
    base = load(P, "base_index").set_index(["city_id", "year"])
    cfg = load(P, "panel_config")
    plan = load(P, "design")
    panels = pd.read_stata(P / "panels.dta")
    cases = load(P, "four_cells")
    audit = load(P, "imputations")
    cell_names = {
        "快递业务量（万件）": "parcel",
        "R&D经费内部支出": "rd",
        "电信业务收入（万元）": "telecom",
    }
    parcel = "快递业务量（万件）"
    direct = raw[raw.province == "安徽"][parcel].unstack()
    cv = load(P, "backtest_detail")
    abs_errors = {}
    for method in ["full", "near3", "flat"]:
        errors = []
        for anchor in [2015, 2017, 2019]:
            obs = direct.loc[:, anchor:2023].to_numpy()
            delta = np.diff(np.log(obs), axis=1)
            mu = np.exp(delta)
            fac = (
                np.median(mu[:, :3] if method == "near3" else mu, axis=1)
                if method != "flat"
                else np.ones(len(obs))
            )
            for k in [1, 2]:
                predicted = obs[:, 0] * np.power(fac, -k)
                actual = direct[anchor - k].to_numpy()
                reported = cv[
                    (cv.method == method) & (cv.anchor == anchor) & (cv.horizon == k)
                ].sort_values("city_id")
                np.testing.assert_allclose(predicted, reported.prediction, rtol=1e-12)
                np.testing.assert_allclose(actual, reported.actual, rtol=0, atol=0)
                errors.extend(abs(np.log(predicted) - np.log(actual)))
        abs_errors[method] = np.median(errors)
    assert min(abs_errors, key=abs_errors.get) == (P / "selected.txt").read_text()
    for c in cfg.itertuples(index=False):
        data = raw.loc[raw.index.get_level_values(1) >= c.start].copy()
        for j, t in enumerate(cases.itertuples(index=False)):
            if c.rest & (1 << j):
                data.at[(t.city_id, t.year), "电信业务收入（万元）"] = t.previous_value
        if c.chizhou != "as_is":
            cid = int(data[data.city_name == "池州"].index.get_level_values(0)[0])
            data.at[(cid, 2015), parcel] = np.nan
        prefill = []
        for city, g in data[data.province.eq("安徽")].groupby(level=0):
            local = g[parcel].droplevel(0).copy()
            if not c.keep:
                local.loc[local.index <= 2012] = np.nan
            if local.notna().all():
                continue
            valid = local.dropna()
            dt = np.diff(valid.index)
            annualized = np.exp(np.diff(np.log(valid.values)) / dt)
            factor = (
                np.median(annualized[:3] if c.method == "near3" else annualized)
                if c.method != "flat"
                else 1
            )
            for yr in local.index[local.isna() & (local.index <= 2012)]:
                estimate = valid.iloc[0] / factor ** (valid.index[0] - yr)
                data.at[(city, yr), parcel] = estimate
                prefill.append((city, yr, parcel, estimate))
        if c.chizhou != "as_is":
            v14, v16 = [data.at[(cid, y), parcel] for y in (2014, 2016)]
            data.at[(cid, 2015), parcel] = (
                (v14 + v16) / 2 if c.chizhou == "linear" else (v14 * v16) ** 0.5
            )
        a, b, rest = v.independent_scores(data, c.internal, c.boundary == "flat")
        if c.switch >= 0:
            for j in range(3):
                if not c.switch & (1 << j):
                    b[j] = a[j]
        mat = panels[panels.panel_id == c.panel_id].set_index(["city_id", "year"]).sort_index()
        assert data.index.equals(mat.index)
        np.testing.assert_allclose(
            np.stack([a.mean(0), b.mean(0)]).T, mat[["ew", "en"]].values, atol=2e-14, rtol=0
        )
        if c.panel_id == 1:
            ledger = {(i, y, cell_names[k]): x for i, y, k, x in prefill + rest}
            stored = audit.set_index(["city_id", "year", "indicator"]).filled_value.to_dict()
            assert ledger.keys() == stored.keys() and len(ledger) == 119
            np.testing.assert_allclose([ledger[k] for k in stored], list(stored.values()), rtol=1e-12)
    v.check_archived()
    error, count = v.check_current(plan, panels)
    stats = load(D, "summary").set_index("run_id")
    m = load(D, "membership")
    bycity = m[m.run_id == 1].set_index("city_id")
    # Independently check each reference comparison, pooled correlation and OLS slope (the verifier above covers all t tests, initial/final labels and ranks).
    seeds = {
        s: v.pair_set(bycity.index.to_list(), bycity["final_" + s].to_dict()) for s in ["ew", "en"]
    }
    msets = {k: u.sort_values("city_id").set_index("city_id") for k, u in m.groupby("run_id")}
    mats = {}
    for pid, u in panels.groupby("panel_id"):
        mats[pid] = [
            u.pivot(index="city_id", columns="year", values=k).sort_index() for k in ["ew", "en"]
        ]
    for t in plan.itertuples(index=False):
        row = stats.loc[t.run_id]
        labs = msets[t.run_id]
        left, right = [x.loc[:, t.start : t.stop_year].values for x in mats[t.panel_id]]
        mix = (
            right
            if t.step == 100
            else left if t.step == 0 else left * (1 - t.step / 100) + right * t.step / 100
        )
        np.testing.assert_allclose(
            np.corrcoef(left.ravel(), mix.ravel())[0, 1], row.pearson, atol=1e-12
        )
        for label, mat in [("ew", left), ("en", mix)]:
            yy = np.var(mat / mat.mean(axis=0), axis=0)
            obs = int(mat.shape[1] - int(np.floor(t.trim * mat.shape[1] + 0.5)))
            tval = np.arange(mat.shape[1] - obs + 1, mat.shape[1] + 1)
            x = np.log(tval)
            y = np.log(yy[0] / yy[-obs:]) - 2 * np.log(x)
            beta = np.sum((x - x.mean()) * (y - y.mean())) / np.sum((x - x.mean()) ** 2)
            np.testing.assert_allclose(beta, row["beta_" + label], atol=1e-10)
            assert int(row.nreg) == obs
            A = v.pair_set(labs.index.to_list(), labs["final_" + label].to_dict())
            B = seeds[label]
            assert len(A ^ B) == row["base_diff_" + label]
            np.testing.assert_allclose(len(A & B) / len(A | B), row["base_j_" + label], atol=1e-12)
    pairs = load(D, "baseline_pairs")
    assert (
        len(pairs) == 820
        and (pairs.id1 < pairs.id2).all()
        and not pairs.duplicated(["id1", "id2"]).any()
    )
    for k in ["ew", "en"]:
        labels = bycity["final_" + k]
        for row in pairs.itertuples():
            assert (labels[row.id1] > 0 and labels[row.id1] == labels[row.id2]) == getattr(
                row, "same_" + k
            )
    years = load(D, "annual")
    loo = load(D, "leave_one")
    transition = load(D, "transition")
    club = load(D, "club_tests")
    for scheme in ["ew", "en"]:
        panel = base[scheme].unstack()
        h = panel / panel.mean()
        for row in club[club.scheme == scheme].itertuples():
            members = bycity[bycity["final_" + scheme] == row.club].index
            assert len(members) == row.n_city
            np.testing.assert_allclose(test(panel.loc[members].values), row.tstat, atol=1e-8)
            mean = h.loc[members].mean(0)
            estimates = transition[
                (transition.scheme == scheme) & (transition.club == row.club)
            ].set_index("year")
            np.testing.assert_allclose(mean, estimates.mean_h, atol=1e-12)
            for a in loo[(loo.scheme == scheme) & (loo.club == row.club)].itertuples():
                np.testing.assert_allclose(
                    test(panel.loc[members.drop(a.omitted_id)].values), a.tstat, atol=1e-8
                )
    assert len(stats) == 859 and len(m) == 859 * 41 and len(loo) == 82 and len(club) == 4
    assert not m.duplicated(["run_id", "city_id"]).any()
    baseline_path = plan.query("family=='path'").join(stats, on="run_id").sort_values("step")
    assert baseline_path.step.tolist() == list(range(101))
    assert baseline_path.loc[baseline_path.changed > 0, "step"].tolist() == list(range(29, 52))
    assert baseline_path.changed.max() == 78
    assert baseline_path.final_en.eq(2).all()
    assert stats.loc[1, "overlap"] == stats.loc[1, "union_n"] == 610
    assert set(bycity[bycity.final_en == 1].city_name) == {
        "上海",
        "南京",
        "杭州",
        "苏州",
        "合肥",
        "金华",
    }
    np.testing.assert_allclose(
        stats.loc[1, ["pearson", "spearman", "t_ew", "t_en"]].to_numpy(dtype=float),
        [0.9772918879190792, 0.996274457250067, -6.055320168544238, -7.861207820912128],
        rtol=0,
        atol=1e-9,
    )
    print(
        "VERIFIED CURRENT",
        len(cfg),
        "panels;",
        len(plan),
        "comparisons;",
        count,
        "classification keys; max t discrepancy",
        error,
        flush=True,
    )
    (R / "checks/audit.json").write_text(
        json.dumps(
            dict(
                input_sha=hashlib.sha256(source.read_bytes()).hexdigest(),
                n_panels=len(cfg),
                n_specs=len(plan),
                classification_keys=count,
                max_t_error=error,
                base_imputations=len(audit),
                backtest_cases=96,
                archived_stata_match=True,
                native_stata_current=False,
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
