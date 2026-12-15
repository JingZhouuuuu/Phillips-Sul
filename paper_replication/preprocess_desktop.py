# -*- coding: utf-8 -*-
"""直接运行。默认读取 Windows 桌面 shuju.xlsx，生成论文基准版数据和逐条插补记录。
仅在本机写入新目录，不修改输入，不上传数据，不需要历史版本、Stata 或绘图脚本。
依赖安装命令 python -m pip install numpy pandas openpyxl
"""
import os
import sys
import hashlib
import tempfile
import traceback
from pathlib import Path
from datetime import datetime

# 文件若不在桌面，可把 None 改成自己的完整路径，例如 Path(r"D:\shuju.xlsx")
INPUT = None
METHODS = ["full", "near3", "flat"]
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


def desktop():
    if os.name == "nt":
        import winreg
        key = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as reg:
                return Path(os.path.expandvars(winreg.QueryValueEx(reg, "Desktop")[0]))
        except OSError:
            pass
    return Path.home() / "Desktop"



def choose_source():
    if INPUT is not None:
        return Path(INPUT).expanduser().resolve()
    original = desktop() / "shuju.xlsx"
    if original.is_file():
        return original
    try:
        from tkinter import Tk, filedialog
        window = Tk()
        window.withdraw()
        try:
            window.attributes("-topmost", True)
            name = filedialog.askopenfilename(
                parent=window, title="请选择最终版 shuju.xlsx",
                initialdir=str(desktop()), filetypes=[("Excel", "*.xlsx")])
        finally:
            window.destroy()
        if name:
            return Path(name)
    except Exception as e:
        print(e)
    raise FileNotFoundError(f"未选中工作簿。请将文件放到 {original} 或修改 INPUT。")


def note(msg):
    with (P / "run_log.txt").open("a", encoding="utf-8") as f:
        print(msg, file=f)
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        print(str(msg).encode("ascii", "replace").decode("ascii"))


def load(path):
    if not path.is_file():
        raise FileNotFoundError(path)
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    note(f"原表 {path}\nSHA256 {sha}")
    if sha != "b7f891e7954ae0505411f9571d1ead8f3dc89f9da117bf2764610186ce725c3e":
        note("文件与论文归档的字节不同，将单独核对处理后的指数。")
    required = ["city_id","city_name","year","province", *RAW_COL.values()]
    with pd.ExcelFile(path, engine="openpyxl") as book:
        sheet = "Sheet1" if "Sheet1" in book.sheet_names else book.sheet_names[0]
        # 仅载入目标字段，排除与本研究无关的列。
        data = pd.read_excel(book, sheet_name=sheet, usecols=lambda c: str(c).strip() in required)
    note("工作表 " + sheet)
    data.columns = [str(c).strip() for c in data.columns]
    missing = sorted(set(required) - set(data))
    if missing:
        raise ValueError("缺少列 " + ", ".join(missing))
    data = data.dropna(how="all").rename(columns={v:k for k,v in RAW_COL.items()})
    for col in ("year", "city_id"):
        v = pd.to_numeric(data[col], errors="raise")
        if v.isna().any() or (v % 1 != 0).any():
            raise ValueError("城市编号和年份必须是有效整数。")
        data[col] = v.astype(int)
    # 2024 年仅纳入原始缺失概况。所有填补、标准化及赋权均限定在 2011—2023 年。
    recent = data[data.year.between(2011,2024)]
    miss = recent[list(RAW_COL)].isna().groupby(recent.year).sum().reset_index()
    tail = recent[recent.year == 2024]
    if len(tail):
        note(f"2024 年仅供核查，三项金融字段缺失数 {tail[FIN].isna().sum().to_dict()}")
    data = data[data.year.between(2011,2023)].copy()
    for col in ("city_name","province"):
        if data[col].isna().any():
            raise ValueError("存在缺失的城市名或省份。")
        data[col] = data[col].astype(str).str.strip()
        if data[col].eq("").any():
            raise ValueError("空名称 " + col)
    data["province"] = data["province"].replace({"安徽省":"安徽","江苏省":"江苏","浙江省":"浙江","上海市":"上海"})
    keys = data[["city_id","city_name","province"]].drop_duplicates()
    if (len(keys) != 41 or not keys.city_name.is_unique or set(keys.city_id) != set(range(1,42))
            or keys.province.value_counts().to_dict() != {"安徽":16,"江苏":13,"浙江":11,"上海":1}):
        raise ValueError("请核对41市编号、名称和省份。未自动重排编号。")
    if data.duplicated(["city_id","year"]).any() or len(data) != 533:
        raise ValueError("2011—2023 年应有 533 个唯一的城市年份组合，请检查缺行或重复。")
    for col in RAW_COL:
        vals = pd.to_numeric(data[col], errors="coerce").astype(float)
        bad = (data[col].notna() & vals.isna()) | (vals < 0) | np.isinf(vals)
        if bad.any():
            raise ValueError(f"请核对 {RAW_COL[col]} 的非数值或异常值 {data.loc[bad,['city_name','year']].head().values.tolist()}")
        if col not in IMPUTE and vals.isna().any():
            raise ValueError("该指标未设插补规则，请核实缺口 " + RAW_COL[col])
        data[col] = vals
    if (data[["pop","budget"]] <= 0).any().any() or (data.science > data.budget).any():
        raise ValueError("人口或财政支出分母无效，或科技支出超过公共财政支出。")
    return data.set_index(["city_id","year"]).sort_index(), miss


# 三种回推方法的遮蔽检验，每种方法涉及96个观测。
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
        out = pd.DataFrame([dict(method=k, **agg(g).to_dict()) for k,g in subset.groupby("method")])
        out["n"] = out["n"].astype(int)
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



# 同一城市、同一指标的内部缺失用线性插值，端点用年化增长因子中位数。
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
    if not (spread > 0).all():
        raise ValueError("指标极差为零，无法标准化。")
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
    return ix, weights, z, v, audit, pd.DataFrame(dims), d

def process():
    global np, pd
    import numpy as np
    import pandas as pd
    import openpyxl
    if not __debug__:
        raise ValueError("请关闭 Python 的 -O 优化模式，以保留全部核验。")
    note(f"numpy {np.__version__} pandas {pd.__version__} openpyxl {openpyxl.__version__}")
    raw, miss = load(choose_source())
    ah = raw[raw.province == "安徽"]
    if ah.loc[ah.index.get_level_values(1).isin([2013,2014,2015,2016,2017,2018]),"parcel"].isna().any():
        raise ValueError("安徽2013—2018年快递量存在新增缺口，无法执行原遮蔽检验。")
    dump("source_selected", raw.reset_index())
    dump("source_missing_by_year", miss)
    note("原始缺口 " + str(raw[IMPUTE].isna().sum().to_dict()))
    best = validate(ah)
    note("遮蔽检验绝对对数误差中位数最小的方法 " + best)
    if best != "near3":
        note("警告：遮蔽检验的结果与原版不同，仍固定论文基准 near3。")
    # 保留原口径。安徽2011—2012全部按近三段年化增长因子的中位数回推。
    data, early = front_fill(raw, "near3", False)
    ix,w,z,v,other,dim,clean = construct(data)
    other = other.assign(method=np.where(other.position == "internal","linear","growth"),
                         source_value=np.nan, anchor_value=np.nan)
    imp = pd.concat([early, other], ignore_index=True)
    if imp.duplicated(["city_id","year","indicator"]).any():
        raise ValueError("重复插补。")
    assert len(early) == 32
    assert len(imp) == int(raw[IMPUTE].isna().sum().sum()) + int(early.source_value.notna().sum())
    for row in imp.itertuples():
        assert clean.at[(row.city_id,row.year),row.indicator] == row.filled_value
    assert len(ix)==533 and np.isfinite(ix.to_numpy()).all()
    assert ((z>=0)&(z<=1)).all().all()
    index = ix.join(raw[["city_name","province"]]).reset_index()
    frames = {"cleaned":clean.reset_index(), "imputations":imp,
              "raw_ratios":v.reset_index(),"scores":z.reset_index(),
              "weights":w,"dimensions":dim.reset_index(),"base_index":index}
    for key,frame in frames.items():
        dump(key,frame)
    index.to_stata(P/"base_index.dta", write_index=False, version=118)
    pd.testing.assert_frame_equal(pd.read_stata(P/"base_index.dta"),index,check_dtype=False,check_exact=True)
    signature = "".join(f"{r.city_id},{r.year},{r.ew:.10f},{r.en:.10f}\n" for r in index.itertuples())
    matched = hashlib.sha256(signature.encode()).hexdigest() == "cdb9802cd8a3001bf09763bb81ac299c8d3d70492ee4f29a6f9912fec9d21217"
    result = "533条指数与论文基准一致（逐项核对至小数点后10位）" if matched else "注意：指数与原论文基准不同，不能直接沿用原分类。"
    note(f"城市数 41，年份 2011—2023，记录数 {len(index)}，实际填补 {len(imp)} 格")
    note(result)
    report = pd.DataFrame({"项目":["估计样本","缺失与处理","口径待确认的原记录数","安徽快递回推","基准核验","指标单位","维度得分","软件范围"],
        "说明":["2011—2023年，41市",f"原始缺失 {raw[IMPUTE].isna().sum().sum()} 格，实际填补 {len(imp)} 格",
        str(early.source_value.notna().sum()),"近三段法 near3。2011、2012 年一并回推，原记录见插补明细 source_value。",result,
        "比值表沿用工作簿原单位相除。各列独立极差标准化。","维度得分是维度内各标准化指标的算术平均值。","仅含基准处理，不包含敏感性实验和俱乐部识别。"]})
    book = P/"preprocessing.xlsx"
    with pd.ExcelWriter(book, engine="openpyxl") as writer:
        for title,frame in [("说明",report),("综合指数",index),("指标权重",w),("插补明细",imp),
                            ("逐年缺失",miss),("插补后原始字段",clean.reset_index()),("九项指标比值",v.reset_index()),
                            ("标准化指标",z.reset_index()),("维度均值",dim.reset_index()),
                            ("遮蔽检验",pd.read_csv(P/"backtest.csv")),("变量字典",pd.DataFrame(list(RAW_COL.items()),columns=["变量","原表列名"]))]:
            frame.to_excel(writer,sheet_name=title,index=False)
            ws=writer.sheets[title]
            ws.freeze_panes="B2"
            ws.auto_filter.ref=ws.dimensions
            for cell in ws[1]:
                cell.font=openpyxl.styles.Font(color="FFFFFF",bold=True)
                cell.fill=openpyxl.styles.PatternFill("solid",fgColor="244D6D")
                ws.column_dimensions[cell.column_letter].width=max(20,len(str(cell.value))+4)
            if title=="说明":
                ws.column_dimensions["A"].width=29
                ws.column_dimensions["B"].width=100
            elif title in ("指标权重","变量字典"):
                ws.column_dimensions["E" if title=="指标权重" else "B"].width=38
    if len(pd.read_excel(book,sheet_name="综合指数",engine="openpyxl")) != 533:
        raise ValueError("导出工作簿核验失败。")
    (P/"SUCCESS.txt").write_text(result, encoding="utf-8")
    note("处理完成，先打开 " + str(book))


def main():
    global P
    target = desktop() / "论文数据处理"
    target.mkdir(parents=True,exist_ok=True)
    P = Path(tempfile.mkdtemp(prefix=datetime.now().strftime("%Y%m%d_%H%M%S_"),dir=str(target)))
    note(f"保存位置 {P}\nPython {sys.version}\n解释器 {sys.executable}")
    try:
        process()
    except Exception:
        note(traceback.format_exc())
        note(f'如缺少库，请在 Windows CMD 输入 "{sys.executable}" -m pip install numpy pandas openpyxl')
        raise
    finally:
        if os.name == "nt":
            try:
                os.startfile(str(P))
            except OSError:
                print(P)


if __name__ == "__main__":
    main()
