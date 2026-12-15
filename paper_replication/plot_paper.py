# -*- coding: utf-8 -*-
"""长三角数字经济论文绘图。直接运行本文件，无需运行其他脚本或 Stata。
图2、3使用复现分支中的汇总结果。图1另需本地 shuju.xlsx 或 base_index.csv。
只在本机处理数据，不上传文件，不重新划分俱乐部。
"""
from pathlib import Path
import csv
import hashlib
import os
import sys
import tempfile
import traceback

ROOT = Path(__file__).resolve().parent
BLUE, RED = "#264b64", "#a34f32"
DPI = 350
# 如需指定其他目录，将 None 换为 Path(r"D:\论文图片")
SAVE_TO = None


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


def output_dir():
    # 每次单独保存，避免旧的 PDF 被占用或被误认为本次输出。
    for directory in (SAVE_TO or desktop() / "论文图片", ROOT / "论文图片",
                      Path.home() / "论文图片", Path(tempfile.gettempdir()) / "paper_figures"):
        try:
            directory.mkdir(parents=True, exist_ok=True)
            return Path(tempfile.mkdtemp(prefix="plots_", dir=str(directory)))
        except OSError as exc:
            print(exc)
    raise OSError("无法建立输出文件夹，请修改 SAVE_TO。")


def report(text):
    try:
        print(text, flush=True)
    except UnicodeEncodeError:
        print(text.encode("ascii", "replace").decode("ascii"))
    with (DEST / "plot_log.txt").open("a", encoding="utf-8") as log:
        print(text, file=log)


def setup():
    global np, plt, FormatStrFormatter, PercentFormatter
    os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "paper_mpl"))
    import numpy as np
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FormatStrFormatter, PercentFormatter
    report("Matplotlib " + matplotlib.__version__ + " / NumPy " + np.__version__)
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.labelsize": 9,
        "axes.spines.top": False, "axes.spines.right": False, "axes.linewidth": 0.65,
        "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.frameon": False,
        "figure.facecolor": "white", "pdf.fonttype": 42, "savefig.facecolor": "white"
    })


def save(fig, name):
    for ext in ("png", "pdf"):
        file = DEST / (name + "." + ext)
        fig.savefig(file, bbox_inches="tight", pad_inches=0.08,
                    **({"dpi": DPI} if ext == "png" else {}))
        report("已保存 " + str(file))
    plt.close(fig)


def title(ax, text):
    ax.set_title(text, loc="left", fontsize=10, pad=8, fontweight="medium")


# 公开版本 paper_replication，提交 2e0d052。以下为既有结果的紧凑表示。
# 每个网格点在 13 年、41 市上的秩差平方和。原始排名无并列。
RANK_D2 = [
    0,8,8,10,12,12,14,14,18,30,34,36,38,38,44,48,52,54,60,70,
    74,78,80,84,84,84,86,94,98,98,102,106,118,118,118,118,126,128,130,132,
    136,144,144,154,166,168,174,174,178,182,186,186,188,196,200,216,228,240,250,252,
    260,274,282,284,284,296,298,310,318,320,330,330,356,374,378,378,378,382,386,392,
    392,402,402,410,412,430,440,444,458,470,470,478,490,506,510,518,524,532,532,546,556
]


def path_data():
    x = np.arange(101) / 100
    rho = 1 - 6 * np.array(RANK_D2) / (13 * 41 * (41**2 - 1))
    # 同组城市对集合的交集除以并集。切片右端不包含。
    j = np.ones(101)
    j[29:33] = 602 / 680
    j[33:44] = 605 / 645
    j[44:52] = 576 / 616
    if len(rho) != 101 or (j < 1).sum() != 23:
        raise ValueError("请检查是否复制了完整的权重路径数据。")
    return x, rho, j


def figure2():
    x, rho, j = path_data()
    fig, (a, b) = plt.subplots(2, 1, figsize=(6.7, 4.5),
                               constrained_layout=True, sharex=True)
    a.plot(x, rho, ".", color=BLUE, ms=3.7)
    a.yaxis.set_major_formatter(FormatStrFormatter("%.3f"))
    a.set_ylabel("Mean annual Spearman")
    title(a, "(a)  Agreement in city rankings")
    b.plot(x, j * 100, ".", color=RED, ms=4.2)
    b.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    b.set(ylabel="Co-club Jaccard", xlabel="Weight-path parameter λ  (0 = equal, 1 = entropy)",
          ylim=(85, 101.7), yticks=[85, 90, 95, 100], xticks=np.linspace(0, 1, 11))
    title(b, "(b)  Agreement in co-club relationships")
    for ax in (a, b):
        ax.grid(axis="y", lw=0.45, color="#ddd")
        ax.set_axisbelow(True)
        ax.set_xlim(-0.015, 1.015)
    save(fig, "figure2")


def figure2_horizontal():
    x, rho, j = path_data()
    fig, (a, b) = plt.subplots(1, 2, figsize=(8, 2.85), sharex=True)
    fig.subplots_adjust(left=0.085, right=0.99, bottom=0.25, top=0.88, wspace=0.34)
    for ax, y, color, heading, ylabel in [
        (a, rho, "#234f6c", "(a)  Agreement in city rankings", "Mean annual Spearman correlation"),
        (b, j, "#a94728", "(b)  Agreement in co-club relationships", "City-pair Jaccard similarity")
    ]:
        ax.scatter(x, y, s=6, color=color, linewidth=0, zorder=3)
        ax.set(xlim=(-0.025, 1.025), xticks=np.arange(0, 1.01, 0.2))
        ax.set_ylabel(ylabel, fontsize=8)
        ax.set_title(heading, loc="left", fontsize=9, pad=8)
        ax.tick_params(length=3, width=0.6)
        ax.grid(axis="y", color="#ddd", linewidth=0.55)
    a.set(ylim=(0.9961, 1.00024), yticks=np.arange(0.997, 1.0001, 0.001))
    a.yaxis.set_major_formatter(FormatStrFormatter("%.3f"))
    b.set(ylim=(0.85, 1.009), yticks=[0.85, 0.9, 0.95, 1])
    b.yaxis.set_major_formatter(PercentFormatter(1, 0))
    label = "Weight-path parameter λ  (0 = equal weighting, 1 = entropy weighting)"
    if hasattr(fig, "supxlabel"):
        fig.supxlabel(label, y=0.06, fontsize=8)
    else:
        fig.text(0.5, 0.06, label, ha="center", fontsize=8)
    save(fig, "figure2_horizontal")


# 从 summary.csv 的 overlap、union_n 读取后保留的原始计数。
FIXED = [(610,610), (346,593), (282,572), (178,371), (205,278)]
REBUILT = [(576,616), (605,645), (571,611), (508,586), (207,461)]


def figure3():
    fig, ax = plt.subplots(figsize=(6.7, 3.15), constrained_layout=True)
    ax.scatter([2011], [100], c="black", s=23, marker="s", label="Full-period baseline", zorder=3)
    for data, desc, color, marker, offset in [
        (FIXED, "Full-period indices held fixed", BLUE, "o", -0.07),
        (REBUILT, "Indices rebuilt in each window", RED, "^", 0.07)
    ]:
        ax.scatter(np.arange(2012, 2017) + offset, [100 * (u/v) for u,v in data],
                   color=color, marker=marker, s=33, label=desc, zorder=3)
    ax.set(xlabel="First year of window (last year = 2023)",
           ylabel="EW–EN co-club Jaccard", xticks=range(2011, 2017),
           yticks=[0, 20, 40, 60, 80, 100], xlim=(2010.7, 2016.3), ylim=(-1, 105))
    ax.yaxis.set_major_formatter(PercentFormatter(100, decimals=0))
    ax.grid(axis="y", lw=0.45, color="#ddd")
    ax.set_axisbelow(True)
    ax.legend(loc="lower left", fontsize=8)
    save(fig, "figure3")


def from_excel(file):
    # 与论文基准的九指标顺序和维度总权重一致，不估计俱乐部。
    from openpyxl import load_workbook
    fields = ["internet_users", "mobile_users", "电信业务收入（万元）",
              "普惠金融覆盖范围指数", "普惠金融使用深度指数", "普惠金融数字化水平",
              "快递业务量（万件）", "R&D经费内部支出", "科学技术支出（万元）",
              "普通高等学校在校学生数", "当年申请的关键数字技术发明数量",
              "公共财政支出（万元）", "pop"]
    book = load_workbook(file, data_only=True, read_only=True)
    records = {}
    province_by_id = {}
    try:
        rows = book["Sheet1"].values
        header = [str(c).strip() for c in next(rows)]
        pos = [header.index(c) for c in ["city_id", "year", "province"] + fields]
        for row in rows:
            city, year, province, *values = [row[i] for i in pos]
            if year is None or not 2011 <= int(year) <= 2023:
                continue
            key = (int(city), int(year))
            if key in records:
                raise ValueError("存在重复的城市年份记录。")
            if str(province).strip() == "安徽" and int(year) <= 2012:
                values[6] = None
            province_by_id[key[0]] = str(province).strip()
            records[key] = [None if isinstance(v,str) and not v.strip() else v for v in values]
    finally:
        book.close()
    keys = [(c, y) for c in range(1,42) for y in range(2011,2024)]
    if set(records) != set(keys):
        raise ValueError("请核对2011至2023年的41市记录。")
    arr = np.array([records[k] for k in keys], dtype=float).reshape(41,13,13)
    for city_id, block in enumerate(arr, 1):
        for col in (2,6,7):
            v = block[:,col]
            def rates(t):
                return (v[t[1:]] / v[t[:-1]]) ** (1.0 / np.diff(t))
            t = np.flatnonzero(np.isfinite(v))
            if len(t) == 13:
                continue
            if len(t) < 2 or np.min(v[t]) <= 0:
                raise ValueError("插补所需的有效观测不足或不为正。")
            # 只有安徽快递量在前两年采用近三段法。
            if col == 6 and province_by_id[city_id] == "安徽" and t[0] >= 2:
                v[:2] = v[t[0]] / np.median(rates(t)[:3]) ** (t[0] - np.arange(2))
                t = np.flatnonzero(np.isfinite(v))
            if len(t) == 13:
                continue
            g = np.median(rates(t))
            for year in np.flatnonzero(~np.isfinite(v)):
                if year < t[0] or year > t[-1]:
                    a = t[0] if year < t[0] else t[-1]
                    v[year] = v[a] * g ** (year - a)
                else:
                    v[year] = np.interp(year, t, v[t])
    raw = arr.reshape(533,13)
    if not np.isfinite(raw).all() or np.any(raw[:,11:] <= 0):
        raise ValueError("存在未处理的缺失或无效分母。")
    x = raw[:,[0,1,2,3,6,7,8,9,10]] / raw[:,12,None]
    x[:,3] = raw[:,3:6].mean(axis=1)
    x[:,6] = raw[:,8] / raw[:,11]
    z = (x - x.min(axis=0)) / np.ptp(x,axis=0)
    p = z / z.sum(axis=0)
    d = 1 + (p * np.log(np.where(p > 0,p,1))).sum(axis=0) / np.log(len(z))
    w = np.zeros((9,2))
    for group in (slice(0,3),slice(3,5),slice(5,9)):
        w[group,0] = 1 / (3 * len(d[group]))
        w[group,1] = d[group] / (3 * d[group].sum())
    return [(c,y,a,b) for (c,y),(a,b) in zip(keys,z @ w)]


def load_panel(file):
    if file.suffix.lower() == ".xlsx":
        rows = from_excel(file)
    else:
        with file.open(encoding="utf-8-sig",newline="") as f:
            rows = sorted((int(r["city_id"]),int(r["year"]),float(r["ew"]),float(r["en"]))
                          for r in csv.DictReader(f))
    # 仅比对最终指数及标识。允许 Excel 格式、行顺序和文件元数据不同。
    signature = "".join(f"{i},{y},{a:.10f},{b:.10f}\n" for i,y,a,b in rows)
    if hashlib.sha256(signature.encode()).hexdigest() != "cdb9802cd8a3001bf09763bb81ac299c8d3d70492ee4f29a6f9912fec9d21217":
        raise ValueError("指数与论文基准不匹配，不能套用原文的分组结果。请使用最终版数据。")
    return np.array([r[2:] for r in rows])


def figure1():
    files = [ROOT / "shuju.xlsx", ROOT / "base_index.csv",
             ROOT / "prepared/base_index.csv", ROOT / "data/shuju.xlsx"]
    for file in files:
        if not file.is_file():
            continue
        try:
            index = load_panel(file)
            report("图1数据已核对 " + str(file))
            break
        except Exception:
            report("无法使用 " + str(file) + "\n" + traceback.format_exc())
    else:
        report("图1已跳过。请将最终版 shuju.xlsx 或 base_index.csv 放在脚本旁。Excel 需要 openpyxl。")
        return
    ew,en = index.T
    # 已核对的论文基准分组交叉表，取自 run_id=1 的 membership.csv。
    counts = np.array([[6,0],[0,35]])
    fig, (a, b) = plt.subplots(1, 2, figsize=(7.2, 3.05), constrained_layout=True,
                               gridspec_kw={"width_ratios": [1, 1.18]})
    a.scatter(ew, en, s=6, alpha=0.38, color=BLUE, linewidths=0, rasterized=True)
    hi = 1.03 * index.max()
    a.plot([0, hi], [0, hi], color="#606365", lw=0.7, ls="--")
    a.set(xlabel="Equal-weight index", ylabel="Entropy-weight index",
          xlim=(0, hi), ylim=(0, hi), aspect="equal")
    a.text(0.045, 0.95, f"Pooled Pearson = {np.corrcoef(ew,en)[0,1]:.4f}\n"
           f"Mean annual Spearman = {path_data()[1][-1]:.4f}",
           transform=a.transAxes, va="top", fontsize=7.6)
    title(a, "(a)  Index agreement")
    b.imshow(counts, cmap="Blues", vmin=0, vmax=counts.max(), interpolation="nearest")
    for (row, col), n in np.ndenumerate(counts):
        b.text(col, row, str(n), ha="center", va="center", fontsize=14,
               color="white" if n > counts.max() * 0.55 else BLUE)
    b.set(xticks=[0,1], yticks=[0,1], xticklabels=["EN 1","EN 2"], yticklabels=["EW 1","EW 2"],
          xlabel="Entropy-weight clubs", ylabel="Equal-weight clubs")
    b.set_xticks([0.5], minor=True)
    b.set_yticks([0.5], minor=True)
    b.grid(which="minor", color="white", linewidth=1.5)
    b.tick_params(which="both", length=0)
    title(b, "(b)  Final club membership (cities)")
    save(fig, "figure1")


def main():
    global DEST
    DEST = output_dir()
    report("图片目录 " + str(DEST))
    report("Python " + sys.version + "\n解释器 " + sys.executable)
    if os.name == "nt":
        report('如缺少依赖，请在 Windows CMD 执行 "' + sys.executable + '" -m pip install matplotlib numpy openpyxl')
    try:
        setup()
        for draw in (figure2,figure2_horizontal,figure3,figure1):
            try:
                draw()
            except Exception:
                report(draw.__name__ + " 绘图失败\n" + traceback.format_exc())
            finally:
                plt.close("all")
    except Exception:
        report(traceback.format_exc())
    finally:
        report("本次 PNG 和 PDF 共生成 %d 个文件。" % sum(f.suffix in (".png",".pdf") for f in DEST.iterdir()))
        if os.name == "nt":
            try:
                os.startfile(str(DEST))
            except OSError:
                print("请手动打开",DEST)


if __name__ == "__main__":
    main()
