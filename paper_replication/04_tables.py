from pathlib import Path
from itertools import combinations
from collections import OrderedDict
import json
import numpy as np
import pandas as pd
import xlsxwriter
from checks.independent_ps import test
from ps_core import logt

R = Path(__file__).resolve().parent
P = R / "prepared"
Q = R / "results/python"
OUT = R / "tables"
OUT.mkdir(exist_ok=True)
OLD = R / "data/archive"


def read(dir, name):
    return pd.read_csv(dir / (name + ".csv"), float_precision="round_trip")


def statement(data):
    return pd.DataFrame(data, columns=["项目", "说明"])


def frac(x):
    return f"{100*x:.2f}%"


def count_groups(series):
    return " / ".join(str(x) for x in series[series.gt(0)].value_counts().sort_index().tolist())


ALL = read(P, "design").merge(read(Q, "summary"), on="run_id", validate="one_to_one")
M = read(Q, "membership")
BASE = ALL[ALL.family == "base"].iloc[0]
BM = M[M.run_id == 1].sort_values("city_id")
W = read(P, "weights")
IM = read(P, "imputations")
SOURCE = read(P, "source_selected")
IND = read(P, "base_index")
SC = ["ew", "en"]
CN = {"ew": "等权", "en": "熵权"}
METHOD = {
    "near3": "本市近三段增长因子中位数",
    "full": "本市全期增长因子中位数",
    "flat": "端点持平",
    "retain_obs": "保留亳州原记录，其余近三段回推",
}
DIM = ["通信接入与服务", "数字金融与物流", "创新投入与产出"]
WINDOW_LABEL = {
    "base": "全期基准",
    "window_fixed": "固定全期指数",
    "window_rebuilt": "窗口内重建指数",
}
FAM = {
    "base": "全期基准",
    "path": "全期主权重路径",
    "cr": "准入阈值",
    "trim": "截尾比例",
    "impute": "一般插补设定",
    "ah_alternative": "安徽前端对照",
    "window_fixed": "固定全期指数",
    "window_rebuilt": "窗口内重建指数",
    "source": "四项电信存疑记录",
    "dim_switch": "逐维熵权",
    "bridge": "新版数据按前版插补规则",
    "chizhou": "池州2015快递量单项对照",
    "path_ah_full": "安徽全期中位数路径",
    "path_ah_flat": "安徽前端持平路径",
    "path_keep_obs": "保留亳州原记录路径",
    "path_chizhou_linear": "池州2015单项线性替代路径",
    "path_chizhou_log": "池州2015单项对数线性替代路径",
    "path_restore4": "四项电信原记录均恢复路径",
    "path_win2013_rebuilt": "2013起独立重建路径",
}
metric = {
    "run_id": "运行编号",
    "spec": "设定",
    "step": "网格序号",
    "start": "起始年",
    "stop_year": "结束年",
    "periods": "样本年数",
    "nreg": "回归期数",
    "trim": "截尾比例",
    "cr": "CR初值",
    "pearson": "合并Pearson",
    "spearman": "年均Spearman",
    "beta_ew": "左侧斜率",
    "t_ew": "左侧t",
    "beta_en": "右侧斜率",
    "t_en": "右侧t",
    "initial_ew": "左侧初始组数",
    "final_ew": "左侧最终组数",
    "uncl_ew": "左侧未分类市数",
    "initial_en": "右侧初始组数",
    "final_en": "右侧最终组数",
    "uncl_en": "右侧未分类市数",
    "npairs": "全部城市对数",
    "same_ew": "左侧同组对数",
    "same_en": "右侧同组对数",
    "overlap": "同组交集",
    "union_n": "同组并集",
    "changed": "改变对数",
    "jaccard": "Jaccard",
    "common_city": "共同分类市数",
    "common_pairs": "共同分类城市对数",
    "common_diff": "共同分类改变对数",
    "common_j": "共同分类Jaccard",
    "base_diff_ew": "左侧相对全期等权改变对数",
    "base_j_ew": "左侧相对全期等权Jaccard",
    "base_diff_en": "右侧相对全期熵权改变对数",
    "base_j_en": "右侧相对全期熵权Jaccard",
    "mask": "切换掩码",
}


def summarize(rows, columns):
    return rows[columns].rename(columns=metric).reset_index(drop=True)


def grid_ranges(steps):
    from itertools import groupby

    pieces = []
    for _, g in groupby(enumerate(steps), key=lambda t: t[1] - t[0]):
        k = [p[1] for p in g]
        pieces.append(f"{k[0]/100:.2f}" if len(k) == 1 else f"{k[0]/100:.2f}–{k[-1]/100:.2f}")
    return "，".join(pieces) or "—"


def gridsets(family):
    data = M.merge(ALL.loc[ALL.family == family, ["run_id", "step"]], on="run_id")
    g = data.pivot(index="city_id", columns="step", values="final_en").sort_index()
    assert g.shape == (41, 101)
    x, y = np.triu_indices(41, 1)
    val = g.values
    return (val[x, :] == val[y, :]) & (val[x, :] > 0), g


MAIN, gmain = gridsets("path")
upper = np.triu_indices(41, 1)
cityid = gmain.index
names = BM.set_index("city_id").city_name
assert (MAIN != MAIN[:, [0]]).sum(axis=0).tolist() == ALL[ALL.family == "path"].sort_values(
    "step"
).changed.to_list()


def endpoint():
    return pd.DataFrame(
        [
            dict(
                赋权=CN[k],
                回归系数=BASE["beta_" + k],
                t统计量=BASE["t_" + k],
                初始组人数=count_groups(BM["init_" + k]),
                最终组人数=count_groups(BM["final_" + k]),
                未分类市数=int(BASE["uncl_" + k]),
            )
            for k in SC
        ]
    )


def segments():
    baseline = set(BM.loc[BM.final_ew == 1, "city_id"])
    series = ALL[ALL.family == "path"].set_index("step")
    rows = []
    for j in range(101):
        labs = gmain[j]
        gs = [set(labs.index[labs == i]) for i in labs.unique() if i > 0]
        assert len(gs) == 2
        best = max(gs, key=lambda item: len(item & baseline) / len(item | baseline))
        outside = "、".join(names.loc[sorted(baseline - best)])
        inside = "、".join(names.loc[sorted(best - baseline)])
        movement = (
            "、".join(
                t
                for t in [(outside + "移出") if outside else "", (inside + "移入") if inside else ""]
                if t
            )
            or "名单相同"
        )
        if not rows or rows[-1]["较小组变化"] != movement:
            row = series.loc[j]
            a0 = MAIN[:, 0]
            new = MAIN[:, j]
            rows.append(
                dict(
                    起点=j / 100,
                    终点=j / 100,
                    网格点数=0,
                    较小组变化=movement,
                    两组人数=f"{len(best)} / {41-len(best)}",
                    失去同组=int((a0 & ~new).sum()),
                    新增同组=int((~a0 & new).sum()),
                    改变对数=int(row.changed),
                    改变比例=row.changed / 820,
                    Jaccard=row.jaccard,
                )
            )
        rows[-1]["终点"] = j / 100
        rows[-1]["网格点数"] += 1
    return pd.DataFrame(rows)


def dimensions():
    rows = []
    for mask in [0, 1, 2, 4, 3, 5, 6, 7]:
        r = ALL[(ALL.family == "dim_switch") & (ALL["mask"] == mask)].iloc[0]
        members = M[M.run_id == r.run_id]
        group = "、".join(DIM[i] for i in range(3) if mask & (1 << i)) or "无（维度内均等权）"
        rows.append(
            [mask, group, r.spearman, count_groups(members.final_en), int(r.changed), r.jaccard]
        )
    return pd.DataFrame(
        rows, columns=["掩码", "采用熵权的维度", "年均Spearman", "两组人数", "改变对数", "Jaccard"]
    )


def windows():
    sel = ALL[ALL.family.isin(WINDOW_LABEL)].copy()
    sel["指数构建"] = sel.family.map(WINDOW_LABEL)
    return summarize(
        sel,
        [
            "指数构建",
            "start",
            "stop_year",
            "periods",
            "nreg",
            "beta_ew",
            "t_ew",
            "beta_en",
            "t_en",
            "final_ew",
            "final_en",
            "uncl_ew",
            "uncl_en",
            "common_city",
            "common_pairs",
            "changed",
            "jaccard",
            "common_diff",
            "common_j",
            "spearman",
        ],
    )


def footpaths():
    rows = []
    for f in ALL.family.unique():
        if not f.startswith("path"):
            continue
        mat, gs = gridsets(f)
        S = ALL[ALL.family == f].sort_values("step")
        b = S.iloc[-1]
        points = (mat != MAIN).any(axis=0)
        rows.append(
            dict(
                路径设定=FAM[f],
                参照区间="2013—2023" if f == "path_win2013_rebuilt" else "2011—2023",
                网格点数=len(S),
                偏离本方案等权的点数=int((S.changed > 0).sum()),
                单点最多改变对数=int(S.changed.max()),
                最低Jaccard=S.jaccard.min(),
                端点Jaccard=b.jaccard,
                相对全期主路径同一位置名单有别的点数=int(points.sum()),
                相异位置=grid_ranges(np.nonzero(points)[0].tolist()),
                最低年均Spearman=S.spearman.min(),
            )
        )
    return pd.DataFrame(rows)


def gate_table():
    trace = {q["step"]: q["trace"] for q in json.loads((Q / "trace.json").read_text())}
    B = IND.sort_values(["city_id", "year"])
    ew = B.pivot(index="city_id", columns="year", values="ew").to_numpy()
    en = B.pivot(index="city_id", columns="year", values="en").to_numpy()
    nm = names.to_list()
    out = []
    for step, kind in [
        (28, "remainder"),
        (29, "remainder"),
        (32, "suzhou"),
        (33, "suzhou"),
        (43, "order"),
        (44, "order"),
        (51, "wuxi"),
        (52, "wuxi"),
    ]:
        x = (1 - step / 100) * ew + (step / 100) * en
        first = trace[step][0]
        core = first["core"]
        selected = first["selected"]
        order = first["order"]
        if kind == "remainder":
            ids = sorted(set(range(41)) - set(selected))
            cut = -1.65
            label = "首个初始组识别后检验其余37市"
            assert set(nm[j] for j in selected) == {"杭州", "南京", "金华", "苏州"} and len(ids) == 37
        elif kind == "order":
            ids = order[:3]
            cut = -1.65
            label = "末年排序前三市的扩核检验（两点第三市不同）"
        else:
            cand = nm.index("苏州" if kind == "suzhou" else "无锡")
            ids = core + [cand]
            cut = first["threshold"]
            label = "候选" + nm[cand] + "准入"
            assert cand not in core and cut == 0
        xx = x[ids]
        fit = logt(xx)
        cross = test(xx)
        np.testing.assert_allclose(fit["tstat"], cross, atol=1e-8)
        if kind in ["suzhou", "wuxi"]:
            np.testing.assert_allclose(fit["tstat"], first["admission_stats"][str(cand)], atol=1e-8)
        if kind == "order":
            np.testing.assert_allclose(fit["tstat"], first["core_stats"][1], atol=1e-8)
        if kind == "remainder":
            passed = [
                j for j in trace[step] if j["stage"] == "remainder" and set(j["members"]) == set(ids)
            ]
            assert bool(passed) == (fit["tstat"] > cut)
        out.append(
            [
                step / 100,
                label,
                "、".join(nm[j] for j in core),
                "、".join(nm[j] for j in selected),
                "、".join(nm[j] for j in ids),
                len(ids),
                fit["tstat"],
                cut,
                "是" if fit["tstat"] > cut else "否",
                "、".join(nm[j] for j in order[:5]),
                x[nm.index("上海"), -1] - x[nm.index("金华"), -1],
            ]
        )
    return pd.DataFrame(
        out,
        columns=[
            "λ",
            "决策环节",
            "实际搜索核心",
            "首个初始组",
            "本次检验涉及城市",
            "城市数",
            "t统计量",
            "门槛",
            "高于门槛",
            "末年排序前五市",
            "上海减金华末年指数",
        ],
    )


def peers():
    pairs = []
    counts = MAIN.sum(axis=1)
    for k, (i, j) in enumerate(zip(*upper)):
        a, b = names.loc[cityid[i]], names.loc[cityid[j]]
        val = counts[k]
        state = "始终同组" if val == 101 else "始终异组" if val == 0 else "同组状态变化"
        pairs.append(
            [
                a,
                b,
                int(MAIN[k, 0]),
                int(MAIN[k, -1]),
                int(val),
                val / 101,
                state,
                grid_ranges(np.nonzero(MAIN[k])[0].tolist()),
            ]
        )
    pairs = pd.DataFrame(
        pairs,
        columns=[
            "城市甲",
            "城市乙",
            "等权同组",
            "熵权同组",
            "同组点数",
            "同组点占比",
            "路径状态",
            "同组的已测λ区间",
        ],
    )
    cities = []
    for name in names:
        z = pairs[(pairs["城市甲"] == name) | (pairs["城市乙"] == name)].copy()
        z["对方"] = np.where(z["城市甲"] == name, z["城市乙"], z["城市甲"])
        cts = []
        partners = []
        for cat in ["始终同组", "同组状态变化", "始终异组"]:
            lst = z[z["路径状态"] == cat]["对方"].tolist()
            cts.append(len(lst))
            partners.append("、".join(lst) or "—")
        assert sum(cts) == 40
        cities.append([name, *cts, *partners])
    return pairs, pd.DataFrame(
        cities,
        columns=[
            "城市",
            "始终同组数",
            "状态变化数",
            "始终异组数",
            "始终同组城市",
            "状态变化城市",
            "始终异组城市",
        ],
    )


def weights_tab():
    raw_counts = SOURCE[["rd", "parcel", "telecom"]].isna().sum().to_dict()
    effective = IM.groupby("indicator").size().to_dict()
    w = W.copy()
    w["维度"] = [DIM[j] for j in [0, 0, 0, 1, 1, 2, 2, 2, 2]]
    w["原表空缺"] = w.indicator.map(raw_counts).fillna(0).astype(int)
    w["实际填补数"] = w.indicator.map(effective).fillna(0).astype(int)
    return w[["维度", "indicator_cn", "原表空缺", "实际填补数", "ew", "en", "information"]].rename(
        columns={
            "indicator_cn": "指标",
            "ew": "等权总权重",
            "en": "熵权总权重",
            "information": "信息效用值",
        }
    )


def fmt_book(path, sheets):
    # Explicit cell formats retain numeric precision and do not convert identifiers to formulas.
    with pd.ExcelWriter(
        path,
        engine="xlsxwriter",
        engine_kwargs={"options": {"strings_to_formulas": False, "strings_to_urls": False}},
    ) as writer:
        book = writer.book
        head = book.add_format(
            {
                "bold": True,
                "font_color": "#FFFFFF",
                "bg_color": "#29485A",
                "valign": "vcenter",
                "text_wrap": True,
                "font_name": "Calibri",
                "font_size": 10,
            }
        )

        def form(props):
            return book.add_format(
                {"valign": "vcenter", "font_name": "Calibri", "font_size": 10, **props}
            )

        word = form({})
        wrap = form({"text_wrap": True})
        period = form({"num_format": "0.00"})
        vnum = form({"num_format": "0.0000"})
        pcent = form({"num_format": "0.00%"})
        mass = form({"num_format": "#,##0.00"})
        ints = form({"num_format": "0"})
        for name, df in sheets.items():
            df = df.reset_index(drop=True)
            df.to_excel(writer, sheet_name=name, index=False, header=False, startrow=1)
            sh = writer.sheets[name]
            sh.hide_gridlines(2)
            sh.set_zoom(90)
            sh.write_row(0, 0, df.columns.tolist(), head)
            sh.set_row(0, 40)
            sh.freeze_panes(1, 1 if len(df.columns) < 12 else 2)
            sh.autofilter(0, 0, len(df), len(df.columns) - 1)
            wrapcols = []
            for j, label in enumerate(df.columns):
                col = df[label]
                key = str(label)
                heading_width = min(32, max(12, len(key) * 1.7 + 2))
                width = heading_width
                if pd.api.types.is_numeric_dtype(col):
                    if any(
                        t in key
                        for t in [
                            "Jaccard",
                            "占比",
                            "比例",
                            "总权重",
                            "相对误差",
                            "加权绝对误差",
                            "加权相对偏差",
                            "总量相对偏差",
                        ]
                    ):
                        fmt = pcent
                    elif key in ["λ", "起点", "终点"]:
                        fmt = period
                    elif pd.api.types.is_integer_dtype(col):
                        fmt = ints
                    elif any(
                        t in key
                        for t in [
                            "快递量",
                            "万件",
                            "原表值",
                            "前版记录值",
                            "采用值",
                            "原值",
                            "锚点业务量",
                        ]
                    ):
                        fmt = mass
                    elif any(t in key for t in ["城市数", "年份", "年数", "期数", "数目"]):
                        fmt = ints
                    else:
                        fmt = vnum
                else:
                    mx = max([0] + [len(str(t)) for t in col.dropna().to_list()])
                    width = max(width, min(mx * 1.65 + 2, 52))
                    fmt = word
                    if key in ["说明", "可直接替换的文字", "解读"] or (mx > 40 and len(df) < 120):
                        width = 88 if key in ["说明", "可直接替换的文字", "解读"] else 47
                        fmt = wrap
                        wrapcols.append((j, width))
                sh.set_column(j, j, width, fmt)
            if wrapcols:
                for i, row in df.iterrows():
                    units = max(
                        1,
                        max(
                            (
                                sum(2 if ord(k) > 127 else 1 for k in str(row.iloc[j])) / (w * 0.86)
                                for j, w in wrapcols
                            ),
                            default=1,
                        ),
                    )
                    sh.set_row(i + 1, min(360, max(23, 16 * np.ceil(units) + 5)))
        book.set_properties({"title": path.stem, "author": "周静"})


def audit_and_imputation():
    details = read(P, "target_comparison")
    early = details[details.target_case == "near3"].sort_values(["city_id", "year"])
    main = (
        early.pivot(index=["city_id", "city_name"], columns="year", values="filled_value")
        .rename(columns={2011: "2011采用值（万件）", 2012: "2012采用值（万件）"})
        .reset_index()
    )
    left = early.drop_duplicates("city_id").set_index("city_id")
    main["2013锚点业务量（万件）"] = main.city_id.map(left.anchor_value)
    main["本市年增长因子"] = main.city_id.map(left.observed_growth_factor)
    ah = read(P, "anhui_parcel").set_index("city_id")
    main["2012原表值（万件）"] = main.city_id.map(ah["2012"])
    main["与2012原表值的处理关系"] = np.where(
        main["2012原表值（万件）"].isna(), "原表为空，回推", "原表有值，因两年口径待确认按同一规则回推"
    )
    main.rename(columns={"city_id": "编号", "city_name": "城市"}, inplace=True)
    assert len(main) == 16
    ta = SOURCE[SOURCE.province == "安徽"][["city_id", "city_name", "year", "parcel"]].merge(
        early[["city_id", "year", "filled_value"]], on=["city_id", "year"], how="left"
    )
    ta["采用值（万件）"] = ta.parcel.where(ta.filled_value.isna(), ta.filled_value)
    ta["状态"] = np.where(ta.filled_value.isna(), "原表记录", "回推")
    ah_panel = ta[["city_id", "city_name", "year", "parcel", "采用值（万件）", "状态"]].rename(
        columns={"city_id": "编号", "city_name": "城市", "year": "年份", "parcel": "原表值（万件）"}
    )
    full = SOURCE.copy()
    used = IM.pivot(index=["city_id", "year"], columns="indicator", values="filled_value")
    full = full.set_index(["city_id", "year"]).sort_index()
    for k in ["parcel", "telecom", "rd"]:
        full[k + "_used"] = used[k].reindex(full.index).combine_first(full[k])
    full = full.join(IND.set_index(["city_id", "year"])[["ew", "en"]]).reset_index()
    full = full.rename(
        columns={
            "city_id": "编号",
            "city_name": "城市",
            "province": "省级地区",
            "year": "年份",
            "finance_cover": "数字金融覆盖广度",
            "finance_depth": "数字金融使用深度",
            "finance_digital": "数字金融数字化程度",
            "parcel": "快递量原表值（万件）",
            "parcel_used": "快递量采用值（万件）",
            "rd": "R&D内部支出原表值",
            "rd_used": "R&D内部支出采用值",
            "telecom": "电信收入原表值（万元）",
            "telecom_used": "电信收入采用值（万元）",
            "mobile": "移动电话用户数",
            "internet": "互联网用户数",
            "students": "高校在校生数",
            "science": "财政科技支出（万元）",
            "budget": "公共财政支出（万元）",
            "inventions": "关键数字技术发明申请数",
            "pop": "人口（原表单位）",
            "ew": "等权指数",
            "en": "熵权指数",
        }
    )
    assert (
        len(full) == 533
        and not full[
            [
                "快递量采用值（万件）",
                "电信收入采用值（万元）",
                "R&D内部支出采用值",
                "等权指数",
                "熵权指数",
            ]
        ]
        .isna()
        .any()
        .any()
    )
    cv = read(P, "backtest")
    cv.method = cv.method.map(METHOD)
    cv["fold"] = cv["fold"].map(
        {
            "all": "合并三轮",
            "2015": "遮蔽2013–2014",
            "2017": "遮蔽2015–2016",
            "2019": "遮蔽2017–2018",
            "h1": "距锚点1年",
            "h2": "距锚点2年",
        }
    )
    cv.rename(
        columns={
            "method": "方法",
            "fold": "检验范围",
            "n": "观测数",
            "mdale": "绝对对数误差中位数",
            "mdape": "绝对相对误差中位数",
            "wape": "业务量加权绝对误差",
            "bias": "总量相对偏差",
        },
        inplace=True,
    )
    cvdetail = read(P, "backtest_detail")
    cvdetail.method = cvdetail.method.map(METHOD)
    cvdetail = cvdetail.rename(
        columns={
            "city_id": "编号",
            "city_name": "城市",
            "anchor": "锚点年份",
            "year": "遮蔽年份",
            "horizon": "回推年数",
            "method": "方法",
            "factor": "估计年增长因子",
            "actual": "遮蔽的实际快递量（万件）",
            "prediction": "回推快递量（万件）",
            "abs_log": "绝对对数误差",
            "ape": "绝对相对误差",
        }
    )
    alternative = early[["city_id", "city_name", "year", "source_value"]].copy()
    for scen in ["near3", "full", "flat", "retain_obs"]:
        tmp = details[details.target_case == scen].set_index(["city_id", "year"]).filled_value
        keys = pd.MultiIndex.from_frame(alternative[["city_id", "year"]])
        out = tmp.reindex(keys).to_numpy()
        if scen == "retain_obs":
            keep = (alternative.city_name == "亳州") & (alternative.year == 2012)
            out[keep.to_numpy()] = alternative.loc[keep, "source_value"].to_numpy()
        assert np.isfinite(out).all()
        title = {
            "near3": "近三段增长法回推量",
            "full": "全期增长法回推量",
            "flat": "端点持平回推量",
            "retain_obs": "保留亳州原记录方案采用量",
        }[scen]
        alternative[title + "（万件）"] = out
    alternative = alternative.rename(
        columns={
            "city_id": "编号",
            "city_name": "城市",
            "year": "年份",
            "source_value": "原表值（万件）",
        }
    )
    audit = IM.copy()
    audit["填补原因"] = np.where(
        audit.source_value.notna(), "原表有值，按两年口径说明回推", "原表空缺"
    )
    audit["method"] = audit.method.map(
        {**METHOD, "linear": "内部线性插值", "growth": "本市全期年化增长因子中位数外推"}
    )
    audit["indicator"] = audit.indicator.map(
        {"parcel": "快递量（万件）", "rd": "R&D经费（原表单位）", "telecom": "电信收入（万元）"}
    )
    audit["position"] = audit.position.map({"front": "前端", "internal": "内部", "back": "后端"})
    audit = audit.rename(
        columns={
            "city_id": "编号",
            "city_name": "城市",
            "year": "年份",
            "indicator": "指标",
            "position": "缺口位置",
            "filled_value": "采用值",
            "source_value": "原表值",
            "left_year": "左侧观测年份",
            "right_year": "右侧观测年份",
            "method": "方法",
            "observed_growth_factor": "年化增长因子",
            "anchor_value": "安徽快递锚点业务量（万件）",
        }
    )
    # Growth is irrelevant for internal linear interpolation.
    audit.loc[audit["缺口位置"] == "内部", "年化增长因子"] = np.nan
    changes = read(P, "changes").rename(
        columns={
            "city_id": "编号",
            "city_name": "城市",
            "province": "省份",
            "year": "年份",
            "parcel": "新版原表值（万件）",
            "old": "前版原表值（万件）",
        }
    )
    ratio = ah[
        ["city_name", "old_2015", "old_2016", "ratio_old", "2015", "2016", "ratio_new"]
    ].reset_index()
    ratio.columns = [
        "编号",
        "城市",
        "前版2015（万件）",
        "前版2016（万件）",
        "前版2016／2015",
        "新版2015（万件）",
        "新版2016（万件）",
        "新版2016／2015",
    ]
    info = statement(
        [
            (
                "研究文件",
                "本次上传的 shuju.xlsx。全部数据对照以城市编号与年份为键。快递量单位为万件。",
            ),
            (
                "样本",
                "2011—2023年41市、533个城市—年份。2024年三个数字金融分项在41市全部为空，未进入任何估计、插补或遮蔽检验。",
            ),
            (
                "原始记录与研究使用值",
                "安徽2011年16格均空。2012年15格为空、亳州有一条记录。主分析将两年32格视为口径待确认，保留原表值列并另列研究使用值。",
            ),
            (
                "基准回推",
                "以各市2013年为锚点。将2014／2013、2015／2014、2016／2015的业务量比取中位数g。2012年估计值为2013年值／g，2011年为2013年值／g²。",
            ),
            (
                "方法选择",
                "分别遮蔽2013—2014、2015—2016、2017—2018年，从下一年的观测起回推；全期法仅用该锚点至2023年。评价16市×3个窗口×2年，共96个已知值。按合并样本绝对对数误差中位数选择，不使用俱乐部结果选法。",
            ),
            (
                "误差指标",
                "绝对对数误差为 |ln(预测／实测)|。绝对相对误差为 |预测／实测−1|。业务量加权绝对误差为各市绝对误差之和除以实测量之和。总量相对偏差带正负号。",
            ),
            (
                "安徽16市估计合计",
                "2011年为4,725.55万件，2012年为8,033.55万件。合计是16个市级估计值之和。各市插补未按外部省级合计作校准。",
            ),
            (
                "其他缺口",
                "其他序列内部按原业务量或金额线性插值，端点按该市同一指标有效原始观测的全期年化增长因子中位数外推。最后计算人均值、占比并标准化。",
            ),
            (
                "实际填补量",
                "九项指标共4,797格。原表真空缺118格（2.46%）。另将1格口径待确认的亳州记录计入主分析回推，共119格（2.48%）。",
            ),
            (
                "池州记录",
                "基准使用2015年原记录。单项对照将其按缺失处理，分别使用线性和对数线性插值。两种对照均重新估计池州前端因子，因子只取实际观测的年化增长。",
            ),
            (
                "范围",
                "数据来源口径以作者提供的修正表为据。119条明细、修正前后75条变动及回推对照均可按城市与年份检索。显示保留的小数位不影响底层计算精度。",
            ),
        ]
    )
    sheet = OrderedDict(
        [
            ("说明", info),
            ("安徽16市补值", main),
            ("安徽早期方案对照", alternative),
            ("遮蔽误差汇总", cv),
            ("遮蔽检验逐项", cvdetail),
            ("安徽历年快递量", ah_panel),
            ("2015至2016倍率", ratio),
            ("较前版75格变动", changes),
            ("全样本119格填补", audit),
            ("全样本原值与采用值", full),
            ("九指标权重与缺口", weights_tab()),
        ]
    )
    fmt_book(OUT / "parcel_imputation.xlsx", sheet)


def results_book():
    peer, city = peers()
    seg = segments()
    win = windows()
    dim = dimensions()
    gates = gate_table()
    fps = footpaths()
    bst = endpoint()
    prev = read(OLD / "results/python", "summary").merge(
        read(OLD / "prepared", "design"), on="run_id"
    )
    pp = prev[prev.family == "path"].sort_values("step")
    oldbase = prev[prev.family == "base"].iloc[0]
    oldm = (
        read(OLD / "results/python", "membership")
        .merge(pp[["run_id", "step"]], on="run_id")
        .pivot(index="city_id", columns="step", values="final_en")
        .sort_index()
    )
    i, j = upper
    oval = oldm.values
    om = (oval[i] == oval[j]) & (oval[i] > 0)
    np.testing.assert_array_equal(om[:, 0], MAIN[:, 0])
    oldpairs = om.sum(1)
    newpairs = MAIN.sum(1)
    lookup = {
        (names.loc[cityid[i0]], names.loc[cityid[j0]]): k for k, (i0, j0) in enumerate(zip(*upper))
    }

    def freq(a, b):
        return lookup[(a, b)] if (a, b) in lookup else lookup[(b, a)]

    pm = ALL[ALL.family == "path"].sort_values("step")
    old_w = read(OLD / "prepared", "weights").set_index("indicator")
    new_w = W.set_index("indicator")
    old_imp = read(OLD / "prepared", "imputations")
    ver = pd.DataFrame(
        [
            [
                "原表缺失格",
                len(old_imp),
                int(SOURCE[["rd", "parcel", "telecom"]].isna().sum().sum()),
                "4,797个入模指标格；原表快递空缺增至71。",
            ],
            ["研究中填补格", len(old_imp), len(IM), "新主分析另含亳州2012年1格口径待确认值。"],
            [
                "熵权下快递总权重",
                old_w.at["parcel", "en"],
                new_w.at["parcel", "en"],
                "按占总指数的比例记录。",
            ],
            ["合并Pearson", oldbase.pearson, BASE.pearson, "533个城市—年份。"],
            ["年均Spearman", oldbase.spearman, BASE.spearman, "逐年按41市计算再作等权平均。"],
            ["等权整体t", oldbase.t_ew, BASE.t_ew, "均拒绝整体收敛。"],
            ["熵权整体t", oldbase.t_en, BASE.t_en, "均拒绝整体收敛。"],
            ["基准最终规模（两种赋权）", "6 / 35", "6 / 35", "已逐城核对两版端点的同组关系。"],
            ["基准同组Jaccard", oldbase.jaccard, BASE.jaccard, "按比例记录。"],
            [
                "首次偏离基准的已测λ",
                pp.loc[pp.changed.gt(0), "step"].min() / 100,
                pm.loc[pm.changed.gt(0), "step"].min() / 100,
                "步长0.01。",
            ],
            [
                "偏离基准的网格点数",
                int(pp.changed.gt(0).sum()),
                int(pm.changed.gt(0).sum()),
                "分母101。",
            ],
            [
                "单点最多改变城市对",
                int(pp.changed.max()),
                int(pm.changed.max()),
                "相对于各自的全期等权基准。",
            ],
            [
                "始终同组城市对",
                int((oldpairs == 101).sum()),
                int((newpairs == 101).sum()),
                "820个无序城市对。",
            ],
            [
                "整条路径上曾变化城市对",
                int(((oldpairs > 0) & (oldpairs < 101)).sum()),
                int(((newpairs > 0) & (newpairs < 101)).sum()),
                "在至少两个权重点上状态不同，跨点去重。",
            ],
            [
                "南京与合肥同组点数",
                int(oldpairs[freq("南京", "合肥")]),
                int(newpairs[freq("南京", "合肥")]),
                "分母101。",
            ],
            [
                "南京与上海同组点数",
                int(oldpairs[freq("南京", "上海")]),
                int(newpairs[freq("南京", "上海")]),
                "分母101。",
            ],
            [
                "南京与无锡同组点数",
                int(oldpairs[freq("南京", "无锡")]),
                int(newpairs[freq("南京", "无锡")]),
                "分母101。",
            ],
        ],
        columns=["比较项目", "前版", "修订版", "解读"],
    )
    allrun = ALL.copy()
    allrun["设定类别"] = allrun.family.map(FAM)
    assert allrun["设定类别"].notna().all()
    allcols = list(metric)
    raw_results = summarize(allrun, ["设定类别"] + allcols)
    mainpath = summarize(
        pm,
        [
            "step",
            "spearman",
            "t_ew",
            "t_en",
            "initial_en",
            "final_en",
            "uncl_en",
            "same_ew",
            "same_en",
            "overlap",
            "union_n",
            "changed",
            "jaccard",
        ],
    )
    mainpath.insert(0, "λ", pm.step.to_numpy() / 100)
    robust_sel = allrun[
        allrun.family.isin(
            ["base", "cr", "trim", "impute", "ah_alternative", "source", "bridge", "chizhou"]
        )
    ]
    robust = summarize(
        robust_sel,
        [
            "设定类别",
            "spec",
            "mask",
            "trim",
            "cr",
            "pearson",
            "spearman",
            "beta_ew",
            "t_ew",
            "beta_en",
            "t_en",
            "final_ew",
            "final_en",
            "uncl_ew",
            "uncl_en",
            "changed",
            "jaccard",
            "base_diff_ew",
            "base_diff_en",
        ],
    )
    memcols = {
        "city_id": "城市编号",
        "city_name": "城市",
        "init_ew": "等权初始组",
        "final_ew": "等权最终组",
        "init_en": "右侧初始组",
        "final_en": "右侧最终组",
    }
    base_mem = BM.drop(columns="run_id").rename(
        columns={**memcols, "init_en": "熵权初始组", "final_en": "熵权最终组"}
    )
    m = M.merge(allrun[["run_id", "设定类别", "spec", "step"]], on="run_id", validate="many_to_one")
    m = m[
        [
            "run_id",
            "设定类别",
            "spec",
            "step",
            "city_id",
            "city_name",
            "init_ew",
            "final_ew",
            "init_en",
            "final_en",
        ]
    ].rename(columns={**memcols, **metric})
    annual = (
        read(Q, "annual")
        .query("run_id==1")[["year", "rho"]]
        .rename(columns={"year": "年份", "rho": "Spearman"})
    )
    trans = (
        read(Q, "transition")
        .replace({"scheme": CN})
        .rename(
            columns={
                "scheme": "指数",
                "club": "俱乐部",
                "year": "年份",
                "n_city": "市数",
                "mean_index": "组平均指数",
                "mean_h": "组平均相对过渡系数",
            }
        )
    )
    within = (
        read(Q, "club_tests")
        .replace({"scheme": CN})
        .rename(
            columns={
                "scheme": "指数",
                "club": "俱乐部",
                "n_city": "市数",
                "beta": "组内斜率",
                "tstat": "组内t",
            }
        )
    )
    loo = read(Q, "leave_one").merge(
        BM[["city_id", "city_name"]], left_on="omitted_id", right_on="city_id"
    )
    loo["小于临界值"] = np.where(loo.tstat < -1.65, "是", "否")
    loo = (
        loo[["scheme", "club", "city_name", "tstat", "小于临界值"]]
        .replace({"scheme": CN})
        .rename(
            columns={
                "scheme": "指数",
                "club": "原俱乐部",
                "city_name": "从固定组剔除的城市",
                "tstat": "其余成员组内t",
            }
        )
    )
    sourcebits = read(P, "four_cells").rename(
        columns={"city_name": "城市", "year": "年份", "previous_value": "前版记录值（万元）"}
    )
    sourcebits.insert(0, "掩码位值", [1, 2, 4, 8])
    sourcebits = sourcebits[["掩码位值", "城市", "年份", "前版记录值（万元）"]]
    cc = read(P, "dimensions_within_year").rename(
        columns={"variable": "维度", **{f"dimension{i+1}": d for i, d in enumerate(DIM)}}
    )
    cc["维度"] = cc["维度"].map({f"dimension{i+1}": d for i, d in enumerate(DIM)})
    checks = json.loads((R / "checks/audit.json").read_text())
    notes = statement(
        [
            (
                "研究单元",
                "使用修订版 shuju.xlsx，2011—2023年长三角41市，平衡面板533条。九项指标、三个等权维度。全部城市对为41×40／2=820。",
            ),
            (
                "全期结论",
                "两种赋权均拒绝整体相对收敛。较小组为上海、南京、苏州、杭州、金华、合肥，另外35市同属另一组。两端的610个同组对完全一致。",
            ),
            (
                "权重路径",
                "λ从0到1，步长0.01。0为维度内等权，1为维度内熵权。23个网格点偏离等权基准，首次偏离为0.29。单点最多改变78个城市对。",
            ),
            (
                "比较对象",
                "全期权重路径和逐维切换均以全期等权为左侧。窗口比较在同一窗口及构建方法下比较左侧等权与右侧熵权。各替代路径都与其自身等权端点比较。",
            ),
            (
                "配对定义",
                "同组需两市同属一个有效俱乐部。Jaccard等于两次划分同组对交集／并集；改变对数为对称差。−1为未分类，未分类市之间不计为同组。",
            ),
            (
                "窗口内重建",
                "从该窗口的原始记录重新处理缺口、估计极差与熵权。固定指数仅缩短收敛检验窗口。两类窗口均终止于2023年，EW／EN分别指等权、熵权。",
            ),
            (
                "基准参数",
                "按Du的默认Mata规则复现二次谱核长期方差。截尾比例0.30，四舍五入后全期舍去4期，回归使用9期。末期排序、CR初值0、递增0.05、上限50、相邻初始组迭代合并。整体及整组临界值−1.65。",
            ),
            (
                "算法复核",
                f"原表另行重构{checks['n_panels']}个指数面板，双实现逐项核对{checks['n_specs']}项成对设定的初始／最终成员及整体t，最大绝对差{checks['max_t_error']:.2g}。另复核年度排名、配对集合及119个基准填补值。设定间共享数据，运行行数不是独立样本量。",
            ),
            (
                "执行环境",
                "本次实际以Python数值复现，两个实现的成员核对一致。另与历史2014—2023年原生Stata基准核对统计量及分组。本表基于Python结果，原生Stata的独立比对由compare_stata.py执行。",
            ),
            (
                "来源对照",
                "原有5格存疑记录中，马鞍山2011年快递量处于本次确认口径待定的两年范围内。四条旧电信记录按16种组合恢复，仅用于敏感性比较，金额见“四项历史电信记录”。",
            ),
            (
                "文件分工",
                "本簿提供分组与指标结果。parcel_imputation.xlsx含安徽16市逐年补值、原始与采用值、遮蔽检验和各类缺口。正文中的表2至表5及图1至图3均取自修订版。",
            ),
            (
                "数值精度",
                "Excel单元格保留计算值，显示位数用于阅读。网格比较为离散设定下的描述，不代表统计概率。",
            ),
        ]
    )
    result = OrderedDict(
        [
            ("导读与核验", notes),
            ("表2 整体与基准分组", bst),
            ("表3 路径分段", seg),
            ("表4 逐维切换", dim),
            ("表5 时间窗口", win),
            ("权重路径对照", fps),
            ("基准41市成员", base_mem),
            ("算法决策追踪", gates),
            ("全期101点", mainpath),
            ("全期年度排名相关", annual),
            ("组均相对轨迹", trans),
            ("基准组内检验", within),
            ("固定组逐城剔除", loo),
            ("附表A1 820个城市对", peer),
            ("附表A2 各市参照关系", city),
            ("指标权重与缺口", weights_tab()),
            ("维度年度去均值相关", cc),
            ("插补参数及记录对照", robust),
            ("四项历史电信记录", sourcebits),
            ("与上一版主要差异", ver),
            ("所有设定结果", raw_results),
            ("所有逐城成员", m),
        ]
    )
    fmt_book(OUT / "empirical_results.xlsx", result)
    supplement = {
        "A1_city_pairs": peer,
        "A2_city_peers": city,
        "A3_parameters": robust[
            robust_sel.family.reset_index(drop=True).isin(["base", "cr", "trim"]).values
        ],
        "A4_records": robust[~robust_sel.family.reset_index(drop=True).isin(["cr", "trim"]).values],
        "A4_paths": fps,
        "A5_leave_one_out": loo,
        "A6_missing": weights_tab(),
        "A6_backtest": read(P, "backtest").replace({"method": METHOD}).rename(columns={
            "method": "方法", "fold": "验证分组", "n": "观测数",
            "mdale": "绝对对数误差中位数", "mdape": "绝对相对误差中位数",
            "wape": "业务量加权绝对误差", "bias": "总量相对偏差"}),
        "A7_decisions": gates,
    }
    fmt_book(OUT / "appendix.xlsx", supplement)


if __name__ == "__main__":
    audit_and_imputation()
    results_book()
