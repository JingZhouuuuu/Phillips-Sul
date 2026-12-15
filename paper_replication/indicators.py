"""From original Excel to designed panels for Stata. Run from any working directory."""

from pathlib import Path
import hashlib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "prepared"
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


def read_book(name, expected):
    path = ROOT / "data" / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != expected:
        raise ValueError(f"{name}: input differs from this research version.")
    required = ["city_id", "city_name", "province", "year"] + list(RAW_COL.values())
    data = pd.read_excel(path, sheet_name="Sheet1", usecols=required)
    data = data.rename(columns={v: k for k, v in RAW_COL.items()})
    data.city_name = data.city_name.str.strip()
    data.province = data.province.str.strip()
    for col in ["year", "city_id", *RAW_COL]:
        data[col] = pd.to_numeric(data[col], errors="raise")
    if data[["city_id", "city_name", "province", "year"]].isna().any().any():
        raise ValueError("Missing key.")
    keys = data[["city_id", "city_name", "province"]].drop_duplicates()
    assert len(keys) == 41 and keys.city_id.is_unique and keys.city_name.is_unique
    d = data.set_index(["city_id", "year"]).sort_index()
    assert d.index.is_unique and len(d) == 41 * 14
    assert set(d.index.get_level_values("year")) == set(range(2011, 2025))
    return d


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
