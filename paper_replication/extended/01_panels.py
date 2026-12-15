"""第一步。与 source_selected.csv 和 base_index.dta 放一起运行。可选 previous.xlsx。
生成本地扩展面板，不联网。请勿公开生成的文件。使用 Python 3.10+，numpy、pandas、openpyxl。
"""
from pathlib import Path
from io import StringIO
import hashlib
import numpy as np
import pandas as pd

root = Path(__file__).resolve().parent
src = root
p = root / "extended_inputs"
CONFIG = """panel_id,start,method,keep,internal,boundary,switch,rest,chizhou
1,2011,near3,0,linear,growth,-1,0,as_is
2,2011,near3,0,log,growth,-1,0,as_is
3,2011,flat,0,linear,flat,-1,0,as_is
4,2011,flat,0,log,flat,-1,0,as_is
5,2011,full,0,linear,growth,-1,0,as_is
6,2011,flat,0,linear,growth,-1,0,as_is
7,2011,near3,1,linear,growth,-1,0,as_is
8,2011,full,1,linear,growth,-1,0,as_is
9,2012,near3,0,linear,growth,-1,0,as_is
10,2013,near3,0,linear,growth,-1,0,as_is
11,2014,near3,0,linear,growth,-1,0,as_is
12,2015,near3,0,linear,growth,-1,0,as_is
13,2016,near3,0,linear,growth,-1,0,as_is
14,2011,near3,0,linear,growth,0,0,as_is
15,2011,near3,0,linear,growth,1,0,as_is
16,2011,near3,0,linear,growth,2,0,as_is
17,2011,near3,0,linear,growth,3,0,as_is
18,2011,near3,0,linear,growth,4,0,as_is
19,2011,near3,0,linear,growth,5,0,as_is
20,2011,near3,0,linear,growth,6,0,as_is
21,2011,near3,0,linear,growth,7,0,as_is
22,2011,near3,0,linear,growth,-1,1,as_is
23,2011,near3,0,linear,growth,-1,2,as_is
24,2011,near3,0,linear,growth,-1,3,as_is
25,2011,near3,0,linear,growth,-1,4,as_is
26,2011,near3,0,linear,growth,-1,5,as_is
27,2011,near3,0,linear,growth,-1,6,as_is
28,2011,near3,0,linear,growth,-1,7,as_is
29,2011,near3,0,linear,growth,-1,8,as_is
30,2011,near3,0,linear,growth,-1,9,as_is
31,2011,near3,0,linear,growth,-1,10,as_is
32,2011,near3,0,linear,growth,-1,11,as_is
33,2011,near3,0,linear,growth,-1,12,as_is
34,2011,near3,0,linear,growth,-1,13,as_is
35,2011,near3,0,linear,growth,-1,14,as_is
36,2011,near3,0,linear,growth,-1,15,as_is
37,2011,near3,0,linear,growth,-1,0,linear
38,2011,near3,0,linear,growth,-1,0,log
"""
# 各路径仅记录步长为0的首行，按原始 run_id 展开到100。
SEEDS = """run_id,panel_id,family,spec,step,trim,cr,start,stop_year,mask
1,1,base,base,100,0.3,0.0,2011,2023,-1
2,1,path,path_000,0,0.3,0.0,2011,2023,-1
103,1,cr,cr_0.05,100,0.3,0.05,2011,2023,-1
104,1,cr,cr_0.1,100,0.3,0.1,2011,2023,-1
105,1,cr,cr_0.125,100,0.3,0.125,2011,2023,-1
106,1,cr,cr_0.15,100,0.3,0.15,2011,2023,-1
107,1,cr,cr_0.175,100,0.3,0.175,2011,2023,-1
108,1,cr,cr_0.2,100,0.3,0.2,2011,2023,-1
109,1,trim,trim_020,100,0.2,0.0,2011,2023,-1
110,2,impute,log_growth,100,0.3,0.0,2011,2023,-1
111,3,impute,linear_flat,100,0.3,0.0,2011,2023,-1
112,4,impute,log_flat,100,0.3,0.0,2011,2023,-1
113,5,ah_alternative,ah_full,100,0.3,0.0,2011,2023,-1
215,6,ah_alternative,ah_flat,100,0.3,0.0,2011,2023,-1
317,7,ah_alternative,ah_keep_obs,100,0.3,0.0,2011,2023,-1
114,5,path_ah_full,path_ah_full_000,0,0.3,0.0,2011,2023,-1
216,6,path_ah_flat,path_ah_flat_000,0,0.3,0.0,2011,2023,-1
318,7,path_keep_obs,path_keep_obs_000,0,0.3,0.0,2011,2023,-1
419,8,bridge,new_raw_old_convention,100,0.3,0.0,2011,2023,-1
420,1,window_fixed,fixed_2012,100,0.3,0.0,2012,2023,-1
422,1,window_fixed,fixed_2013,100,0.3,0.0,2013,2023,-1
525,1,window_fixed,fixed_2014,100,0.3,0.0,2014,2023,-1
527,1,window_fixed,fixed_2015,100,0.3,0.0,2015,2023,-1
529,1,window_fixed,fixed_2016,100,0.3,0.0,2016,2023,-1
421,9,window_rebuilt,rebuilt_2012,100,0.3,0.0,2012,2023,-1
423,10,window_rebuilt,rebuilt_2013,100,0.3,0.0,2013,2023,-1
526,11,window_rebuilt,rebuilt_2014,100,0.3,0.0,2014,2023,-1
528,12,window_rebuilt,rebuilt_2015,100,0.3,0.0,2015,2023,-1
530,13,window_rebuilt,rebuilt_2016,100,0.3,0.0,2016,2023,-1
424,10,path_win2013_rebuilt,path_win2013_rebuilt_000,0,0.3,0.0,2013,2023,-1
531,14,dim_switch,dim_0,100,0.3,0.0,2011,2023,0
532,15,dim_switch,dim_1,100,0.3,0.0,2011,2023,1
533,16,dim_switch,dim_2,100,0.3,0.0,2011,2023,2
534,17,dim_switch,dim_3,100,0.3,0.0,2011,2023,3
535,18,dim_switch,dim_4,100,0.3,0.0,2011,2023,4
536,19,dim_switch,dim_5,100,0.3,0.0,2011,2023,5
537,20,dim_switch,dim_6,100,0.3,0.0,2011,2023,6
538,21,dim_switch,dim_7,100,0.3,0.0,2011,2023,7
539,1,source,source_00,100,0.3,0.0,2011,2023,0
540,22,source,source_01,100,0.3,0.0,2011,2023,1
541,23,source,source_02,100,0.3,0.0,2011,2023,2
542,24,source,source_03,100,0.3,0.0,2011,2023,3
543,25,source,source_04,100,0.3,0.0,2011,2023,4
544,26,source,source_05,100,0.3,0.0,2011,2023,5
545,27,source,source_06,100,0.3,0.0,2011,2023,6
546,28,source,source_07,100,0.3,0.0,2011,2023,7
547,29,source,source_08,100,0.3,0.0,2011,2023,8
548,30,source,source_09,100,0.3,0.0,2011,2023,9
549,31,source,source_10,100,0.3,0.0,2011,2023,10
550,32,source,source_11,100,0.3,0.0,2011,2023,11
551,33,source,source_12,100,0.3,0.0,2011,2023,12
552,34,source,source_13,100,0.3,0.0,2011,2023,13
553,35,source,source_14,100,0.3,0.0,2011,2023,14
554,36,source,source_15,100,0.3,0.0,2011,2023,15
555,36,path_restore4,path_restore4_000,0,0.3,0.0,2011,2023,-1
656,37,chizhou,chizhou_linear,100,0.3,0.0,2011,2023,-1
758,38,chizhou,chizhou_log,100,0.3,0.0,2011,2023,-1
657,37,path_chizhou_linear,path_chizhou_linear_000,0,0.3,0.0,2011,2023,-1
759,38,path_chizhou_log,path_chizhou_log_000,0,0.3,0.0,2011,2023,-1
"""


def design():
    items = []
    for row in pd.read_csv(StringIO(SEEDS),float_precision="round_trip").to_dict("records"):
        if row["family"].startswith("path"):
            for j in range(101):
                items.append(dict(row,run_id=row["run_id"]+j,step=j,spec=f"{row['family']}_{j:03d}"))
        else:
            items.append(row)
    result = pd.DataFrame(items).sort_values("run_id").reset_index(drop=True)
    assert result.run_id.tolist()==list(range(1,860))
    return result


RAW_COL = {
    "finance_digital": "普惠金融数字化水平",
    "finance_depth": "普惠金融使用深度指数",
    "finance_cover": "普惠金融覆盖范围指数",
    "rd": "R&D经费内部支出",
    "students": "普通高等学校在校学生数",
    "mobile": "mobile_users",
    "internet": "internet_users",
    "parcel": "快递业务量（万件）",
    "budget": "公共财政支出（万元）",
    "telecom": "电信业务收入（万元）",
    "science": "科学技术支出（万元）",
    "inventions": "当年申请的关键数字技术发明数量",
    "pop": "pop",
}
FIN = ["finance_cover", "finance_depth", "finance_digital"]
IMPUTE = ["rd", "parcel", "telecom"]
DIM = [
    ["internet", "mobile", "telecom"],
    ["finance", "parcel"],
    ["rd", "science", "students", "inventions"],
]
IDCOL = sum(DIM, [])
NAMES = [
    "人均互联网用户数",
    "人均移动电话用户数",
    "人均电信业务收入",
    "数字普惠金融三分项均值",
    "人均快递业务量",
    "人均全社会研发经费",
    "财政科技支出占比",
    "每万人高校在校学生数",
    "每万人关键数字技术发明申请数",
]


def fill_values(source, internal="linear", boundary="growth"):
    filled = source.copy()
    audit = []
    for city_id, block in source.groupby(level="city_id"):
        all_t = block.index.get_level_values("year").to_numpy()
        for col in IMPUTE:
            values = block[col].to_numpy(dtype=float)
            good = np.isfinite(values)
            if good.all():
                continue
            t, x = all_t[good], values[good]
            if len(t) < 2 or min(x) <= 0:
                raise ValueError(f"Cannot impute {city_id}/{col} from positive observed data.")
            # Adjacent genuine observations can be multiple years apart.
            mult = np.median((x[1:] / x[:-1]) ** (1 / np.diff(t)))
            edge = 1.0 if boundary == "flat" else mult
            for y in all_t[~good]:
                if y < t[0]:
                    kind, value = "front", x[0] * edge ** (y - t[0])
                elif y > t[-1]:
                    kind, value = "back", x[-1] * edge ** (y - t[-1])
                else:
                    kind = "internal"
                    value = (
                        np.interp(y, t, x)
                        if internal == "linear"
                        else np.exp(np.interp(y, t, np.log(x)))
                    )
                filled.at[(city_id, y), col] = value
                audit.append(
                    [
                        city_id,
                        block.city_name.iat[0],
                        y,
                        col,
                        kind,
                        value,
                        max(t[t < y], default=np.nan),
                        min(t[t > y], default=np.nan),
                        mult,
                    ]
                )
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
    ]
    return filled, pd.DataFrame(audit, columns=cols)


def construct(source, internal="linear", boundary="growth"):
    d, audit = fill_values(source, internal, boundary)
    assert d[list(RAW_COL)].notna().all().all() and (d[list(RAW_COL)] >= 0).all().all()
    assert (d[["pop", "budget"]] > 0).all().all()
    assert (d.science <= d.budget).all()
    v = d[["internet", "mobile", "telecom", "parcel", "rd", "students", "inventions"]].div(
        d["pop"], axis=0
    )
    v["finance"] = d[FIN].mean(axis=1, skipna=False)
    v["science"] = d.science / d.budget
    v = v[IDCOL]
    spread = v.max() - v.min()
    assert (spread > 0).all()
    z = (v - v.min()) / spread
    shares = z / z.sum()
    logp = np.log(shares.where(shares > 0, 1.0))
    utility = 1 + (shares * logp).sum() / np.log(len(z))
    assert (utility > 0).all()
    w = pd.DataFrame(index=IDCOL, columns=["ew", "en"], dtype=float)
    dims = {}
    for j, group in enumerate(DIM, 1):
        w.loc[group, "ew"] = 1 / (3 * len(group))
        w.loc[group, "en"] = utility[group] / (3 * utility[group].sum())
        np.testing.assert_allclose(w.loc[group].sum(), [1 / 3, 1 / 3])
        dims[f"dimension{j}"] = z[group].mean(axis=1)
    ix = z @ w
    assert np.isfinite(ix.values).all() and (ix > 0).all().all()
    weights = w.assign(information=utility, indicator_cn=NAMES).rename_axis("indicator").reset_index()
    return ix, weights, z, v, audit, pd.DataFrame(dims)

def factor(obs, method):
    assert (
        obs.notna().all() and (obs > 0).all() and len(obs) >= 2 and obs.index.is_monotonic_increasing
    )
    multipliers = (obs.values[1:] / obs.values[:-1]) ** (1 / np.diff(obs.index.to_numpy()))
    if method == "flat":
        return 1.0
    return np.median(multipliers[:3] if method == "near3" else multipliers)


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
    idx, w, z, v, other, dim = construct(data, internal, edge)
    other = other.assign(
        method=np.where(other.position == "internal", internal, edge),
        source_value=np.nan,
        anchor_value=np.nan,
    )
    audit = other.copy() if early.empty else pd.concat([early, other], ignore_index=True)
    assert not audit.duplicated(["city_id", "year", "indicator"]).any()
    return idx, w, z, v, audit, dim


def history(raw):
    csv = src / "four_cells.csv"
    book = src / "previous.xlsx"
    if csv.is_file():
        old = pd.read_csv(csv, float_precision="round_trip")
        old = old[old.indicator.eq("telecom")].copy()
    elif book.is_file():
        col = RAW_COL["telecom"]
        prev = pd.read_excel(book, sheet_name=0).set_index(["city_id","year"])
        old = raw[["city_name","telecom"]].join(prev[[col]].rename(columns={col:"previous_value"}))
        old = old[old.telecom.isna() & old.previous_value.notna()].reset_index()
    else:
        return []
    keys = [(39,2014),(33,2018),(35,2014),(35,2015)]
    old = old.set_index(["city_id","year"])
    if len(old)!=4 or set(old.index)!=set(keys):
        raise ValueError("历史记录键与原版不符，请使用原版 four_cells.csv 或 previous.xlsx。")
    vals = [float(old.at[k,"previous_value"]) for k in keys]
    if not np.isfinite(vals).all() or min(vals)<=0 or not all(pd.isna(raw.at[k,"telecom"]) for k in keys):
        raise ValueError("历史记录不符合原版要求。")
    return list(zip(keys,vals))


def main():
    if not __debug__:
        raise ValueError("请使用普通 Python 模式。")
    p.mkdir(exist_ok=True)
    flag = p/"ready.txt"
    flag.unlink(missing_ok=True)
    raw = pd.read_csv(src/"source_selected.csv",float_precision="round_trip").set_index(["city_id","year"]).sort_index()
    baseline = pd.read_stata(src/"base_index.dta").set_index(["city_id","year"]).sort_index()
    raw["telecom"] = raw.telecom.astype(float)
    if not raw.index.is_unique or len(raw)!=533 or not raw.index.equals(baseline.index):
        raise ValueError("请检查城市年份及重复值。")
    old = history(raw)
    cfg = pd.read_csv(StringIO(CONFIG))
    panels=[]
    for row in cfg.itertuples(index=False):
        if row.rest and not old:
            continue
        d = raw[raw.index.get_level_values(1)>=row.start].copy()
        for bit,(k,value) in enumerate(old):
            if row.rest & (1<<bit):
                d.at[k,"telecom"]=value
        ix,w,z,_,_,_ = constructed(d,row.method,bool(row.keep),row.internal,row.boundary,row.chizhou)
        if row.panel_id==1:
            np.testing.assert_allclose(ix.to_numpy(),baseline[["ew","en"]].to_numpy(),atol=1e-12,rtol=0)
            assert raw.city_name.tolist()==baseline.city_name.tolist()
        if row.switch>=0:
            w=w.set_index("indicator")
            mix=w.ew.copy()
            for j,group in enumerate(DIM):
                if row.switch & (1<<j):
                    mix.loc[group]=w.loc[group,"en"]
            ix["en"]=z @ mix
        panels.append(ix.join(d[["city_name"]]).assign(panel_id=row.panel_id).reset_index())
    out = pd.concat(panels,ignore_index=True).sort_values(["panel_id","city_id","year"])
    plan = design()
    use = plan.panel_id.isin(out.panel_id)
    assert use.sum()==(859 if old else 743)
    assert not out.duplicated(["panel_id","city_id","year"]).any()
    sig = hashlib.sha256()
    for r in out.itertuples():
        sig.update(f"{r.panel_id},{r.city_id},{r.year},{r.city_name},{r.ew:.10f},{r.en:.10f}\n".encode())
    if sig.hexdigest() != ("4029d877d871116d5187b4912e532da5eaf69d2355a8e907cc5afa86399e7f99" if old else "ef3bba19140bbaf1208d7562be5bd1709f315adb88977e30642c8f50f7bf80d7"):
        raise ValueError("扩展面板与原论文不一致，请检查输入文件及版本。")
    out.to_stata(p/"panels.dta",write_index=False,version=118)
    pd.testing.assert_frame_equal(pd.read_stata(p/"panels.dta"),out.reset_index(drop=True),check_dtype=False,check_exact=True)
    active = plan[use].reset_index(drop=True)
    active.to_stata(p/"design.dta",write_index=False,version=118)
    pd.testing.assert_frame_equal(pd.read_stata(p/"design.dta"),active,check_dtype=False,check_exact=True)
    active.to_csv(p/"active.csv",index=False)
    plan[~use].to_csv(p/"skipped.csv",index=False)
    flag.write_text(str(int(use.sum())),encoding="ascii")
    print("输出目录",p)
    print("已生成",len(panels),"组面板，可运行",int(use.sum()),"项设定。未运行项见 extended_inputs/skipped.csv。")


if __name__=="__main__":
    import traceback
    try:
        main()
    except Exception:
        (root/"prepare_error.txt").write_text(traceback.format_exc(),encoding="utf-8")
        raise
    (root/"prepare_error.txt").unlink(missing_ok=True)
