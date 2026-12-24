# -*- coding: utf-8 -*-
"""Build the Chinese course-project report from the provided template.

python3 build_report.py <template.docx> <out.docx> <workdir with clones + cppcheck + ga outputs> <figdir>
"""
import copy
import os
import re
import sys

import docx
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from docx.text.paragraph import Paragraph

sys.path.insert(0, os.path.dirname(__file__))
from case_data import CASES, REPOS          # noqa: E402
from report_text import S                    # noqa: E402
import make_reading_reports as mr            # noqa: E402

tpl, out, work, figdir = sys.argv[1:5]
os.makedirs(figdir, exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Noto Serif CJK SC", "Noto Sans CJK SC", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

IGNORE_CPPCHECK = {
    "unusedFunction", "missingInclude", "variableScope", "constParameterPointer",
    "constVariablePointer", "constParameter", "constVariable", "unreadVariable",
}


def cppcheck_near(proj, path, line, w=3):
    hits = []
    fn = os.path.basename(path)
    for l in open(f"{work}/{proj}.cppcheck.txt", encoding="utf-8", errors="ignore"):
        m = re.match(r"(.+?):(\d+):(\w+):(\w+):(.*)", l.strip())
        if not m or os.path.basename(m.group(1)) != fn or m.group(4) in IGNORE_CPPCHECK:
            continue
        if abs(int(m.group(2)) - line) <= w:
            hits.append(f"{m.group(4)}@{m.group(2)}")
    return hits


def gcc_analyzer_near(proj, path, line, w=3):
    hits = []
    fn = os.path.basename(path)
    ga_file = f"{work}/ga/{proj}.txt"
    if not os.path.exists(ga_file):
        return hits
    for l in open(ga_file, encoding="utf-8", errors="ignore"):
        m = re.match(r"(.+?):(\d+):\d+:\s+warning:.*?\[(CWE-\d+|-[^\]]+)\]", l.strip())
        if not m or os.path.basename(m.group(1)) != fn:
            continue
        if abs(int(m.group(2)) - line) <= w:
            hits.append(f"{m.group(3)}@{m.group(2)}")
    return hits


def count_lines(fp, pat=None):
    if not os.path.exists(fp):
        return 0
    lines = open(fp, encoding="utf-8", errors="ignore").read().splitlines()
    return sum(1 for l in lines if (re.search(pat, l) if pat else l.strip()))


def code_line(proj, path, line):
    try:
        return open(f"{work}/{proj}/{path}", encoding="utf-8", errors="ignore").read().splitlines()[line - 1].strip()
    except Exception:
        return ""


rows = []
for cid, (proj, fn, line, path, res, why) in sorted(CASES.items()):
    url, h, _ = REPOS[proj]
    rows.append(dict(
        id=cid, proj=proj, fn=fn, line=line, path=path, res=res, why=why,
        url=f"{url}/blob/{h}/{path}#L{line}",
        cpp=cppcheck_near(proj, path, line),
        ga=gcc_analyzer_near(proj, path, line),
        code=code_line(proj, path, line),
    ))

# ---------- figures ----------
# Fig 3-1: results by project
cnt = {}
for r in rows:
    k = "确认" if r["res"].startswith("1") else ("证据不足" if r["res"] == "N/A" else "误报")
    cnt.setdefault(r["proj"], {"确认": 0, "误报": 0, "证据不足": 0})[k] += 1
fig, ax = plt.subplots(figsize=(6.2, 3.2))
projs = ["virtual_oss", "cpdup", "ctm"]
bottom = [0] * len(projs)
for k, c in (("确认", "#c0392b"), ("误报", "#7f8c8d"), ("证据不足", "#f39c12")):
    vals = [cnt[p][k] for p in projs]
    bars = ax.bar(projs, vals, bottom=bottom, label=k, color=c, width=0.52)
    for b, v, bot in zip(bars, vals, bottom):
        if v > 0:
            ax.text(b.get_x() + b.get_width() / 2, bot + v / 2, str(v),
                    ha="center", va="center", color="white", fontsize=9, fontweight="bold")
    bottom = [b + v for b, v in zip(bottom, vals)]
ax.set_ylabel("案例数量")
ax.set_title("各项目核验结果分布（共 24 条候选）", fontsize=10)
ax.set_ylim(0, 14)
ax.grid(axis="y", linestyle="--", alpha=0.4)
ax.set_axisbelow(True)
ax.legend(frameon=False, ncol=3, loc="upper right")
fig.tight_layout()
fig.savefig(f"{figdir}/fig_results.png", dpi=200)
plt.close(fig)

# Fig 3-2: tool warning counts
cpp_counts = [count_lines(f"{work}/{p}.cppcheck.txt") for p in projs]
ga_counts = [count_lines(f"{work}/ga/{p}.txt", r"warning:") for p in projs]
fig, ax = plt.subplots(figsize=(6.2, 3.0))
x = range(len(projs))
w = 0.34
b1 = ax.bar([i - w / 2 for i in x], cpp_counts, w, label="Cppcheck 2.13.0", color="#34495e")
b2 = ax.bar([i + w / 2 for i in x], ga_counts, w, label="GCC 13.3.0 -fanalyzer", color="#2980b9")
for bars in (b1, b2):
    for b in bars:
        h = int(b.get_height())
        ax.text(b.get_x() + b.get_width() / 2, h + 1.5, str(h), ha="center", va="bottom", fontsize=8)
ax.set_xticks(list(x))
ax.set_xticklabels(["virtual_oss\n(virtual_format.c*)", "cpdup\n(5 files)", "ctm + ctm_rmail\n(7 files)"])
ax.set_ylabel("原始告警条数")
ax.set_title("两款静态分析工具在各项目上的原始告警数对比", fontsize=10)
ax.set_ylim(0, max(cpp_counts) + 18)
ax.grid(axis="y", linestyle="--", alpha=0.4)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="upper right")
fig.tight_layout()
fig.savefig(f"{figdir}/fig_tools.png", dpi=200)
plt.close(fig)

# Fig 4-1: ID 286 PoC flow
fig, ax = plt.subplots(figsize=(7.2, 2.5))
ax.axis("off")
steps = [
    "输入文件名\n'x;touch marker;.gz'",
    "ctm Proc() 检查后缀\n拼接 'gunzip < 文件名'",
    "popen(p, \"r\")\n交由 /bin/sh -c 执行",
    "分号触发第二条命令\n生成空文件 marker",
]
colors = ["#eaf2f8", "#ebf5fb", "#fef9e7", "#fdedec"]
for i, (s, fc) in enumerate(zip(steps, colors)):
    ax.text(0.01 + i * 0.25, 0.58, s, ha="left", va="center", fontsize=8.5,
            bbox=dict(boxstyle="round,pad=0.45", fc=fc, ec="#5d6d7e"))
    if i < 3:
        ax.annotate("", xy=(0.01 + (i + 1) * 0.25 - 0.012, 0.58),
                    xytext=(0.01 + i * 0.25 + 0.205, 0.58),
                    arrowprops=dict(arrowstyle="->", lw=1.3, color="#2c3e50"))
ax.text(0.5, 0.14, "对照组：ok.gz  →  未生成 marker（正常返回截断补丁错误）    |    "
        "实验组：'x;touch marker;.gz'  →  成功生成 marker（0 字节）",
        ha="center", va="center", fontsize=8.2,
        bbox=dict(boxstyle="round,pad=0.3", fc="#f4f6f7", ec="#aeb6bf"))
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
fig.tight_layout()
fig.savefig(f"{figdir}/fig_poc.png", dpi=200)
plt.close(fig)

# ---------- document helpers ----------
doc = docx.Document(tpl)
body = doc.element.body


def set_cell_shading(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    for old in tcPr.findall(qn("w:shd")):
        tcPr.remove(old)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    tcPr.append(shd)


def set_para_shading(p, fill):
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pPr.append(shd)


def set_para_border(p, color="BDC3C7"):
    pPr = p._p.get_or_add_pPr()
    pbdr = OxmlElement("w:pBdr")
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "4")
        el.set(qn("w:color"), color)
        pbdr.append(el)
    pPr.append(pbdr)


def is_heading(el):
    return el.tag.endswith("}p") and Paragraph(el, doc).style.name.startswith("Heading")


def find_heading(text):
    for el in body.iterchildren():
        if is_heading(el) and Paragraph(el, doc).text.strip() == text:
            return el
    raise KeyError(text)


def clear_after(h):
    el = h.getnext()
    while el is not None and not is_heading(el) and not el.tag.endswith("}sectPr"):
        nxt = el.getnext()
        body.remove(el)
        el = nxt


def new_par(text, style="Normal Indent", align=None, bold=False, size=None, color=None):
    p = doc.add_paragraph(style=style)
    parts = text.split("**")
    for idx, part in enumerate(parts):
        if not part:
            continue
        run = p.add_run(part)
        run.bold = bold or (idx % 2 == 1)
        if size:
            run.font.size = Pt(size)
        if color:
            run.font.color.rgb = RGBColor(*color)
    if align is not None:
        p.alignment = align
    return p


def new_code_block(text):
    p = doc.add_paragraph(style="Normal")
    p.paragraph_format.left_indent = Cm(0.4)
    p.paragraph_format.right_indent = Cm(0.4)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.08
    r = p.add_run(text)
    r.font.name = "DejaVu Sans Mono"
    r.font.size = Pt(7.5)
    set_para_shading(p, "F4F6F7")
    set_para_border(p, "CCD1D1")
    return p


def make_table(header, data, widths=None, font=7.5, header_fill="EAECEE"):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    for c, h in zip(t.rows[0].cells, header):
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(font)
        set_cell_shading(c, header_fill)
    for row in data:
        cells = t.add_row().cells
        for c, v in zip(cells, row):
            c.text = ""
            p = c.paragraphs[0]
            parts = str(v).split("**")
            for idx, part in enumerate(parts):
                if not part:
                    continue
                r = p.add_run(part)
                r.bold = (idx % 2 == 1)
                r.font.size = Pt(font)
    if widths:
        t.autofit = False
        tblGrid = t._tbl.tblGrid
        if tblGrid is not None:
            for gc, w_ in zip(tblGrid.findall(qn("w:gridCol")), widths):
                gc.set(qn("w:w"), str(int(w_ * 567)))
        for row in t.rows:
            for c, w_ in zip(row.cells, widths):
                c.width = Cm(w_)
    return t


# ---------- build main tables ----------
tables = {}
tables["versions"] = (
    "表 2-1 所选项目、案例数与固定快照版本",
    make_table(
        ["项目", "案例数（占比）", "工作簿 ID", "仓库地址", "snapshot_hash", "快照日期"],
        [
            ["virtual_oss", "7（29.2%）", "1–7", REPOS["virtual_oss"][0], REPOS["virtual_oss"][1], REPOS["virtual_oss"][2]],
            ["cpdup", "12（50.0%）", "288–299", REPOS["cpdup"][0], REPOS["cpdup"][1], REPOS["cpdup"][2]],
            ["ctm", "5（20.8%）", "283–287", REPOS["ctm"][0], REPOS["ctm"][1], REPOS["ctm"][2]],
        ],
        widths=[2.0, 2.0, 1.7, 3.6, 4.9, 1.8],
        font=6.8,
    ),
)

tables["evidence"] = (
    "表 3-2 各案例位置、工具检出情况与人工判断依据",
    make_table(
        ["ID", "项目/函数@文件:行", "目标行摘录", "Cppcheck\n(±3行)", "GCC -fanalyzer\n(±3行)", "判断依据"],
        [
            [
                r["id"],
                f'{r["proj"]}/{r["fn"]}@{os.path.basename(r["path"])}:{r["line"]}',
                r["code"][:40],
                ", ".join(r["cpp"]) if r["cpp"] else "无",
                ", ".join(r["ga"]) if r["ga"] else "无",
                r["why"],
            ]
            for r in rows
        ],
        widths=[0.8, 2.7, 2.3, 1.5, 1.6, 7.1],
        font=6.5,
    ),
)

tables["tools"] = (
    "表 3-3 静态分析工具告警统计与确认漏洞命中对比",
    make_table(
        ["项目", "Cppcheck 2.13.0\n原始告警数", "GCC 13.3.0 -fanalyzer\n告警数", "人工确认\n漏洞数", "命中确认漏洞情况"],
        [
            ["virtual_oss", str(cpp_counts[0]), f"{ga_counts[0]}（仅 virtual_format.c*）", "0", "—"],
            ["cpdup", str(cpp_counts[1]), str(ga_counts[1]), "1（ID 295）", "GCC 命中 ID 295（CWE-690）；Cppcheck 未命中"],
            ["ctm + ctm_rmail", str(cpp_counts[2]), str(ga_counts[2]), "2（ID 286, 287）", "两者均未直接命中目标行；GCC 命中同文件 207 行溢出"],
        ],
        widths=[2.4, 2.6, 3.0, 2.2, 5.8],
        font=7.2,
    ),
)

tables["pocs"] = (
    "表 4-1 三个确认案例的受控动态验证结果汇总",
    make_table(
        ["ID / CWE", "漏洞位置", "验证方法", "对照组结果", "实验组结果", "结论"],
        [
            ["286\nCWE-78", "ctm/ctm.c:214\nProc()", "传入含 ;touch marker; 的 .gz 文件名", "ok.gz：无 marker", "生成 0 字节 marker", "成功复现"],
            ["287\nCWE-120", "ctm_rmail.c:134\nmk_delta_name", "ASan 编译，-d 传入 4205 字节路径", "短路径：exit=0", "ASan stack-buffer-overflow\nWRITE 4216B, exit=141", "成功复现"],
            ["295\nCWE-690/476", "src/hcproto.c:775\nrc_open()", "HC 协议脚本 + LD_PRELOAD 使 malloc(4) 返回 NULL", "正常 malloc：err=0\nexit=0", "SIGSEGV（signal 11）\nexit=-11", "成功复现"],
        ],
        widths=[1.8, 2.6, 3.5, 2.5, 3.6, 1.6],
        font=7.0,
    ),
)

# Reuse template's 3-column checking results table
res_tbl = None
for t in doc.tables:
    if [c.text for c in t.rows[0].cells] == ["Instance ID", "Commit URL", "Checking Result"]:
        res_tbl = t
tmpl_row = copy.deepcopy(res_tbl.rows[-1]._tr)
while len(res_tbl.rows) - 1 < len(rows):
    res_tbl._tbl.append(copy.deepcopy(tmpl_row))
for row, r in zip(res_tbl.rows[1:], rows):
    label = "0 (False Positive)" if r["res"] == "0" else r["res"]
    for c, v in zip(row.cells, [str(r["id"]), r["url"], label]):
        c.text = ""
        run = c.paragraphs[0].add_run(v)
        run.font.size = Pt(6.8)
tables["results"] = ("表 3-1 核验结果（Instance ID / Commit URL / Checking Result）", res_tbl)


def emit(h_text, blocks):
    h = find_heading(h_text)
    clear_after(h)
    cur = h
    for b in blocks:
        kind = b[0]
        if kind == "p":
            el = new_par(b[1])._p
        elif kind == "h3":
            el = new_par(b[1], style="Heading 3")._p
        elif kind == "code":
            el = new_code_block(b[1])._p
        elif kind == "fig":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(f"{figdir}/{b[1]}", width=Cm(13.2))
            cap = new_par(b[2], style="Normal", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=9)
            cur.addnext(p._p)
            p._p.addnext(cap._p)
            cur = cap._p
            continue
        elif kind == "tbl":
            cap, t = tables[b[1]]
            capp = new_par(cap, style="Normal", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=9.5)
            cur.addnext(capp._p)
            capp._p.addnext(t._tbl)
            sp = new_par("", style="Normal", size=4)
            t._tbl.addnext(sp._p)
            cur = sp._p
            continue
        cur.addnext(el)
        cur = el


for key in [
    "设计环境", "静态分析工具选择", "案例选择与项目版本", "代表性案例的分析过程",
    "静态分析结果与案例核验", "遇到的问题与解决方案", "案例选择与智能体生成过程",
    "验证结果与分析", "开源软件漏洞类型理解", "静态分析/大模型/智能体工具使用感想",
    "整体实验不足与改进之处", "意见和建议",
]:
    emit(key, S[key])


def emit_reading_report(h_text, d):
    """Render an attached English reading report cleanly with structured tables."""
    h = find_heading(h_text)
    clear_after(h)
    cur = h
    t, a, v, pid = d["title_row"]

    meta_tbl = make_table(
        ["Field", "Value"],
        [
            ["Title", t],
            ["Authors", a],
            ["Venue / Date", f"{v}  |  2026-12-24"],
            ["Paper ID / Category", pid],
            ["DOI / Link", d["link"]],
        ],
        widths=[3.8, 12.2],
        font=7.8,
    )
    pattern_names = [
        "Problem and motivation", "Observation and insight",
        "Research challenge", "Method and validation", "Discussion and validity",
    ]
    pat_tbl = make_table(
        ["Part of the argument", "Analysis and supporting evidence"],
        [[n, x] for n, x in zip(pattern_names, d["pattern"])],
        widths=[3.8, 12.2],
        font=7.5,
    )
    eval_tbl = make_table(
        ["Claim or metric", "Baseline or control", "Result and difference", "Source in paper"],
        [list(r) for r in d["results"]],
        widths=[3.4, 3.6, 6.6, 2.4],
        font=7.3,
    )
    r91_tbl = make_table(
        ["Item", "Detail"],
        [
            ["Course and task", d["r91"][0]],
            ["Technical connection", d["r91"][1]],
            ["What you would change", d["r91"][2]],
        ],
        widths=[3.8, 12.2],
        font=7.5,
    )

    items = [
        ("tbl_raw", meta_tbl),
        ("h3", "1. Abstract"), ("p", d["abstract"]),
        ("h3", "2. Key Problem"), ("p", d["problem"]),
        ("h3", "3. Inputs"), ("p", d["inputs"]),
        ("h3", "4. Outputs"), ("p", d["outputs"]),
        ("h3", "5. Why the paper is accepted?"), ("p", d["accepted"]),
        ("h3", "6. Summary"), ("p", d["summary"]),
        ("h3", "7. Research Pattern"), ("tbl_raw", pat_tbl),
        ("p", f"**Related paper:** {d['related']}"),
        ("h3", "8. Evaluation"), ("p", d["eval_design"]), ("tbl_raw", eval_tbl),
        ("p", f"**If the paper uses an LLM:** {d['llm']}"),
        ("h3", "9. Reflection"),
        ("p", "**9.1 Connect the paper to your prior coursework**"), ("tbl_raw", r91_tbl),
        ("p", f"**9.2 Your own understanding:** {d['r92']}"),
        ("p", f"**9.3 Disclose and verify any AI assistance:** {d['r93']}"),
    ]
    for kind, payload in items:
        if kind == "p":
            el = new_par(payload, style="Normal", size=8.8)._p
            el_obj = Paragraph(el, doc)
            el_obj.paragraph_format.space_after = Pt(3)
        elif kind == "h3":
            el = new_par(payload, style="Heading 3", size=10.5)._p
        elif kind == "tbl_raw":
            cur.addnext(payload._tbl)
            sp = new_par("", style="Normal", size=3)
            payload._tbl.addnext(sp._p)
            cur = sp._p
            continue
        cur.addnext(el)
        cur = el


emit_reading_report("论文阅读报告#1", mr.R1)
emit_reading_report("论文阅读报告#2", mr.R2)

doc.save(out)
print("saved", out)
