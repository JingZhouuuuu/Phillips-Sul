from pathlib import Path

import pandas as pd
import numpy as np

R = Path(__file__).resolve().parent
P = R / "prepared"
OLD = R / "data/archive"
import indicators as p0

SHA = "b7f891e7954ae0505411f9571d1ead8f3dc89f9da117bf2764610186ce725c3e"
METHODS = ["full", "near3", "flat"]


def dump(name, frame):
    frame.to_csv(P / (name + ".csv"), index=False, encoding="utf-8-sig", float_format="%.17g")


def factor(obs, method):
    assert (
        obs.notna().all() and (obs > 0).all() and len(obs) >= 2 and obs.index.is_monotonic_increasing
    )
    multipliers = (obs.values[1:] / obs.values[:-1]) ** (1 / np.diff(obs.index.to_numpy()))
    if method == "flat":
        return 1.0
    return np.median(multipliers[:3] if method == "near3" else multipliers)


def validate(ah):
    """Select the two-year backcast using observed values only, before running any clustering."""
    rows = []
    for anchor in (2015, 2017, 2019):
        for city, one in ah.groupby(level=0):
            obs = one.parcel.droplevel(0)
            # Treat the series as if it had begun at the anchor. Training never uses the masked pair or earlier dates.
            data = obs.loc[anchor:].dropna()
            assert len(data) >= 4 and data.index[0] == anchor
            for method in METHODS:
                mult = factor(data, method)
                for gap in [1, 2]:
                    actual = obs.loc[anchor - gap]
                    assert actual > 0
                    pred = data.loc[anchor] / mult**gap
                    rows.append(
                        (
                            city,
                            one.city_name.iloc[0],
                            anchor,
                            anchor - gap,
                            gap,
                            method,
                            mult,
                            actual,
                            pred,
                            abs(np.log(pred / actual)),
                            abs(pred / actual - 1),
                        )
                    )
    details = pd.DataFrame(
        rows,
        columns=[
            "city_id",
            "city_name",
            "anchor",
            "year",
            "horizon",
            "method",
            "factor",
            "actual",
            "prediction",
            "abs_log",
            "ape",
        ],
    )

    def agg(g):
        return pd.Series(
            dict(
                n=len(g),
                mdale=g.abs_log.median(),
                mdape=g.ape.median(),
                wape=(g.prediction - g.actual).abs().sum() / g.actual.sum(),
                bias=(g.prediction.sum() / g.actual.sum() - 1),
            )
        )

    tabs = []
    for name, subset in [
        ("all", details),
        *[(str(a), details[details.anchor == a]) for a in (2015, 2017, 2019)],
        *[(f"h{h}", details[details.horizon == h]) for h in [1, 2]],
    ]:
        out = subset.groupby("method").apply(agg, include_groups=False).reset_index()
        out["fold"] = name
        tabs.append(out)
    val = pd.concat(tabs, ignore_index=True)
    dump("backtest", val)
    dump("backtest_detail", details)
    chosen = val[val.fold.eq("all")].sort_values(["mdale", "method"]).method.iloc[0]
    assert details.groupby("method").size().eq(96).all()
    return chosen


def front_fill(raw, method, keep_obs):
    data = raw.copy()
    if not keep_obs:
        data.loc[(data.province == "安徽") & (data.index.get_level_values(1) <= 2012), "parcel"] = (
            np.nan
        )
    rec = []
    for city, block in data[data.province == "安徽"].groupby(level=0):
        series = block.parcel.droplevel(0)
        obs = series.dropna()
        assert obs.index.is_monotonic_increasing and obs.index.min() >= series.index.min()
        target = series[series.isna() & (series.index <= 2012)]
        if target.empty:
            continue
        g = factor(obs, method)
        anchor = int(obs.index[0])
        anchor_value = obs.loc[anchor]
        for y in target.index:
            assert y in [2011, 2012] and y < anchor
            pred = anchor_value / g ** (anchor - y)
            rec.append(
                (
                    city,
                    block.city_name.iloc[0],
                    y,
                    "parcel",
                    "front",
                    pred,
                    np.nan,
                    anchor,
                    g,
                    method,
                    raw.at[(city, y), "parcel"],
                    anchor_value,
                )
            )
            data.at[(city, y), "parcel"] = pred
    cols = [
        "city_id",
        "city_name",
        "year",
        "indicator",
        "position",
        "filled_value",
        "left_year",
        "right_year",
        "observed_growth_factor",
        "method",
        "source_value",
        "anchor_value",
    ]
    return data, pd.DataFrame(rec, columns=cols)


def constructed(raw, method, keep_obs=False, internal="linear", edge="growth", chizhou="as_is"):
    if chizhou != "as_is":
        raw = raw.copy()
        cid = int(raw[raw.city_name == "池州"].index.get_level_values(0)[0])
        assert raw.at[(cid, 2015), "parcel"] > 0
        raw.at[(cid, 2015), "parcel"] = np.nan
    data, early = front_fill(raw, method, keep_obs)
    if chizhou != "as_is":
        endpoints = raw.loc[[(cid, 2014), (cid, 2016)], "parcel"].to_numpy()
        data.at[(cid, 2015), "parcel"] = (
            np.mean(endpoints) if chizhou == "linear" else np.exp(np.log(endpoints).mean())
        )
    idx, w, z, v, other, dim = p0.construct(data, internal, edge)
    other = other.assign(
        method=np.where(other.position == "internal", internal, edge),
        source_value=np.nan,
        anchor_value=np.nan,
    )
    audit = other.copy() if early.empty else pd.concat([early, other], ignore_index=True)
    assert not audit.duplicated(["city_id", "year", "indicator"]).any()
    return idx, w, z, v, audit, dim


def main():
    P.mkdir(exist_ok=True)
    allraw = p0.read_book("shuju.xlsx", SHA)
    full = allraw[allraw.index.get_level_values(1) <= 2023].copy()
    assert len(full) == 533 and allraw.xs(2024, level="year")[p0.FIN].isna().all().all()
    # Archived data enter the source comparison and the four-record sensitivity check only.
    oldscore = (
        pd.read_csv(OLD / "prepared/source_selected.csv", float_precision="round_trip")
        .set_index(["city_id", "year"])
        .sort_index()
    )
    for col in ["city_name", "province", *p0.RAW_COL]:
        if col == "parcel":
            continue
        assert (
            np.array_equal(full[col], oldscore[col], equal_nan=True)
            if pd.api.types.is_numeric_dtype(full[col])
            else full[col].equals(oldscore[col])
        )
    ch = full[["city_name", "province", "parcel"]].join(oldscore.parcel.rename("old"))
    ch = ch[~(ch.parcel.eq(ch.old) | (ch.parcel.isna() & ch.old.isna()))]
    assert len(ch) == 75 and ch.province.eq("安徽").all()
    dump("changes", ch.reset_index())
    dump("source_selected", full.reset_index())
    dump(
        "source_missing_by_year", allraw[list(p0.RAW_COL)].isna().groupby(level=1).sum().reset_index()
    )
    ah = full[full.province == "安徽"]
    early = ah.loc[ah.index.get_level_values(1) <= 2012]
    assert len(early) == 32 and early.parcel.notna().sum() == 1
    assert (
        early.dropna(subset=["parcel"]).iloc[0].city_name == "亳州"
        and np.isfinite(early.parcel.dropna().iloc[0])
    )
    method = validate(ah)
    (P / "selected.txt").write_text(method)
    print("Primary backcast selected before classification:", method, flush=True)
    base, w, z, v, imp, dim = constructed(full, method)
    assert len(imp) == 119 and len(imp[imp.source_value.notna()]) == 1
    dump("weights", w)
    dump("scores", z.reset_index())
    dump("raw_ratios", v.reset_index())
    dump("imputations", imp)
    dump("dimensions", dim.reset_index())
    dump("base_index", base.join(full[["city_name", "province"]]).reset_index())
    for name, mat in [("dimensions", dim), ("indicators", v)]:
        for k, values in [
            ("pooled", mat),
            ("within_year", mat - mat.groupby(level="year").transform("mean")),
        ]:
            dump(name + "_" + k, values.corr().rename_axis("variable").reset_index())
    both = ah.parcel.unstack().join(ah.xs(2013, level=1).city_name)
    for yr in [2015, 2016]:
        both["old_" + str(yr)] = oldscore[oldscore.province == "安徽"].xs(yr, level=1).parcel
    both["ratio_old"] = both.old_2016 / both.old_2015
    both["ratio_new"] = both[2016] / both[2015]
    dump("anhui_parcel", both.reset_index())
    ledger = (
        pd.read_csv(OLD / "prepared/five_cells.csv", float_precision="round_trip")
        .query("indicator=='telecom'")
        .reset_index(drop=True)
    )
    ancient = pd.read_excel(OLD / "data/previous.xlsx").set_index(["city_name", "year"])
    for r in ledger.itertuples(index=False):
        assert (
            pd.isna(full.at[(r.city_id, r.year), r.indicator])
            and ancient.at[(r.city_name, r.year), p0.RAW_COL[r.indicator]] == r.previous_value
        )
    dump("four_cells", ledger)
    panels = []
    cfg = []
    plan = []

    def store(
        ix,
        start=2011,
        method0=method,
        keep=False,
        inside="linear",
        boundary="growth",
        switch=-1,
        rest=0,
        chizhou="as_is",
    ):
        pid = len(panels) + 1
        panels.append(ix.join(full[["city_name"]]).assign(panel_id=pid).reset_index())
        cfg.append([pid, start, method0, int(keep), inside, boundary, switch, rest, chizhou])
        return pid

    def add(pid, fam, spec, step=100, trim=0.30, cr=0.0, start=2011, mask=-1):
        plan.append(
            dict(
                run_id=len(plan) + 1,
                panel_id=pid,
                family=fam,
                spec=spec,
                step=step,
                trim=trim,
                cr=cr,
                start=start,
                stop_year=2023,
                mask=mask,
            )
        )

    def path(pid, fam, start=2011):
        for step in range(101):
            add(pid, fam, f"{fam}_{step:03d}", step=step, start=start)

    bp = store(base)
    add(bp, "base", "base")
    path(bp, "path")
    for cr in [0.05, 0.1, 0.125, 0.15, 0.175, 0.20]:
        add(bp, "cr", f"cr_{cr}", cr=cr)
    add(bp, "trim", "trim_020", trim=0.20)
    for internal, edge in [("log", "growth"), ("linear", "flat"), ("log", "flat")]:
        mm = "flat" if edge == "flat" else method
        ix = constructed(full, mm, False, internal, edge)[0]
        pid = store(ix, method0=mm, inside=internal, boundary=edge)
        add(pid, "impute", internal + "_" + edge)
    target = []
    for mm in METHODS:
        ix, w2, z2, v2, audit, d2 = constructed(full, mm)
        target.append(
            audit[
                (audit.indicator == "parcel")
                & (audit.city_id.isin(ah.index.get_level_values(0)))
                & (audit.year <= 2012)
            ].assign(target_case=mm)
        )
        if mm != method:
            pid = store(ix, method0=mm)
            add(pid, "ah_alternative", "ah_" + mm)
            path(pid, "path_ah_" + mm)
    ix, w2, z2, v2, audit, d2 = constructed(full, method, True)
    target.append(
        audit[
            (audit.indicator == "parcel")
            & (audit.city_id.isin(ah.index.get_level_values(0)))
            & (audit.year <= 2012)
        ].assign(target_case="retain_obs")
    )
    pid = store(ix, method0=method, keep=True)
    add(pid, "ah_alternative", "ah_keep_obs")
    path(pid, "path_keep_obs")
    # Reproduce the previous generic imputation convention on the new input exactly, to disentangle source and rule.
    orig = constructed(full, "full", True)[0]
    pid = store(orig, method0="full", keep=True)
    add(pid, "bridge", "new_raw_old_convention")
    dump("target_comparison", pd.concat(target, ignore_index=True))
    for start in range(2012, 2017):
        add(bp, "window_fixed", f"fixed_{start}", start=start)
        raw = full[full.index.get_level_values(1) >= start]
        ix = constructed(raw, method)[0]
        pid = store(ix, start=start)
        add(pid, "window_rebuilt", f"rebuilt_{start}", start=start)
        if start == 2013:
            path(pid, "path_win2013_rebuilt", start=start)
    weights = w.set_index("indicator")
    for bits in range(8):
        mix = weights.ew.copy()
        for j, group in enumerate(p0.DIM):
            if bits & (1 << j):
                mix.loc[group] = weights.loc[group, "en"]
        ix = base.copy()
        ix["en"] = z @ mix
        pid = store(ix, switch=bits)
        add(pid, "dim_switch", f"dim_{bits}", mask=bits)
    for bits in range(16):
        raw = full.copy()
        for j, c in enumerate(ledger.itertuples(index=False)):
            if bits & (1 << j):
                raw.at[(c.city_id, c.year), c.indicator] = c.previous_value
        pid = bp if not bits else store(constructed(raw, method)[0], rest=bits)
        add(pid, "source", f"source_{bits:02}", mask=bits)
        if bits == 15:
            path(pid, "path_restore4")
    for how in ["linear", "log"]:
        ix = constructed(full, method, chizhou=how)[0]
        pid = store(ix, chizhou=how)
        add(pid, "chizhou", "chizhou_" + how)
        path(pid, "path_chizhou_" + how)
    config = pd.DataFrame(
        cfg,
        columns=[
            "panel_id",
            "start",
            "method",
            "keep",
            "internal",
            "boundary",
            "switch",
            "rest",
            "chizhou",
        ],
    )
    pp = pd.concat(panels, ignore_index=True).sort_values(["panel_id", "city_id", "year"])
    plan = pd.DataFrame(plan)
    assert len(plan) == 859 and len(config) == 38
    assert plan.spec.is_unique and plan.run_id.is_unique
    assert not pp.duplicated(["panel_id", "city_id", "year"]).any()
    dump("panel_config", config)
    dump("design", plan)
    for d, k in [(plan, "design"), (pp, "panels")]:
        d.to_stata(P / (k + ".dta"), write_index=False, version=118)
    print(len(plan), "paired specs;", len(config), "panels;", len(imp), "imputations.")


if __name__ == "__main__":
    main()
