# -*- coding: utf-8 -*-
"""Build the Chinese course-project report from the provided template.

python3 build_report.py <template.docx> <out.docx> <workdir with clones + cppcheck outputs> <figdir>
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
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from docx.text.paragraph import Paragraph

sys.path.insert(0, os.path.dirname(__file__))
from case_data import CASES, REPOS          # noqa: E402
from report_text import S                    # noqa: E402
import make_reading_reports as mr            # noqa: E402

tpl, out, work, figdir = sys.argv[1:5]
os.makedirs(figdir, exist_ok=True)
plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC", "Noto Serif CJK SC"]
plt.rcParams["axes.unicode_minus"] = False


def cppcheck_near(proj, path, line, w=3):
    hits = []
    fn = os.path.basename(path)
    for l in open(f"{work}/{proj}.cppcheck.txt", encoding="utf-8", errors="ignore"):
        m = re.match(r"(.+?):(\d+):(\w+):(\w+):(.*)", l.strip())
        if not m or os.path.basename(m.group(1)) != fn:
            continue
        if m.group(4) in ("unusedFunction", "missingInclude", "variableScope", "constParameterPointer",
                          "constVariablePointer", "constParameter", "constVariable", "unreadVariable"):
            continue
        if abs(int(m.group(2)) - line) <= w:
            hits.append(f"{m.group(4)}@{m.group(2)}")
    return hits


def code_line(proj, path, line):
    try:
        return open(f"{work}/{proj}/{path}", encoding="utf-8", errors="ignore").read().splitlines()[line - 1].strip()
    except Exception:
        return ""


rows = []
for cid, (proj, fn, line, path, res, why) in sorted(CASES.items()):
    url, h, _ = REPOS[proj]
    hits = cppcheck_near(proj, path, line)
    rows.append(dict(id=cid, proj=proj, fn=fn, line=line, path=path, res=res, why=why,
                     url=f"{url}/blob/{h}/{path}#L{line}", hits=hits,
                     code=code_line(proj, path, line)))
for r in rows:
    print(r["id"], r["res"], r["hits"], "|", r["code"][:70])

# ---------- figures ----------
cnt = {}
for r in rows:
    k = "确认" if r["res"].startswith("1") else ("证据不足" if r["res"] == "N/A" else "误报")
    cnt.setdefault(r["proj"], {"确认": 0, "误报": 0, "证据不足": 0})[k] += 1
fig, ax = plt.subplots(figsize=(6, 3.2))
projs = list(cnt)
bottom = [0] * len(projs)
for k, c in (("确认", "#c0392b"), ("误报", "#7f8c8d"), ("证据不足", "#f1c40f")):
    vals = [cnt[p][k] for p in projs]
    ax.bar(projs, vals, bottom=bottom, label=k, color=c)
    bottom = [b + v for b, v in zip(bottom, vals)]
ax.set_ylabel("案例数")
ax.legend()
fig.tight_layout()
fig.savefig(f"{figdir}/fig_results.png", dpi=200)
plt.close(fig)

fig, ax = plt.subplots(figsize=(7, 2.6))
ax.axis("off")
steps = ["创建文件名\n'x;touch marker;.gz'", "ctm 判断后缀 .gz\n拼接 gunzip < 文件名", "popen 交给 /bin/sh -c",
         "shell 把 ; 当作分隔符\n执行 touch marker"]
for i, s in enumerate(steps):
    ax.text(0.02 + i * 0.25, 0.55, s, ha="left", va="center", fontsize=8,
            bbox=dict(boxstyle="round", fc="#ecf0f1"))
    if i < 3:
        ax.annotate("", xy=(0.02 + (i + 1) * 0.25 - 0.01, 0.55), xytext=(0.02 + i * 0.25 + 0.2, 0.55),
                    arrowprops=dict(arrowstyle="->"))
ax.text(0.02, 0.12, "对照：ok.gz → 无 marker；实验：特殊文件名 → 生成 marker（大小 0 字节）", fontsize=8)
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
fig.tight_layout()
fig.savefig(f"{figdir}/fig_poc.png", dpi=200)
plt.close(fig)

# ---------- document ----------
doc = docx.Document(tpl)
body = doc.element.body
els = list(body.iterchildren())


def is_heading(el):
    return el.tag.endswith("}p") and Paragraph(el, doc).style.name.startswith("Heading")


def find_heading(text):
    for el in body.iterchildren():
        if is_heading(el) and Paragraph(el, doc).text.strip() == text:
            return el
    raise KeyError(text)


def clear_after(h):
    """delete everything after heading h up to the next heading (keeps tables list)."""
    kept_tables = []
    el = h.getnext()
    while el is not None and not is_heading(el) and not el.tag.endswith("}sectPr"):
        nxt = el.getnext()
        if el.tag.endswith("}tbl"):
            kept_tables.append(el)
        body.remove(el)
        el = nxt
    return kept_tables


def new_par(text, style="Normal Indent", align=None, bold=False, size=None):
    p = doc.add_paragraph(style=style)
    run = p.add_run(text)
    run.bold = bold
    if size:
        run.font.size = Pt(size)
    if align:
        p.alignment = align
    return p


def make_table(header, data, widths=None, font=8):
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    for c, h in zip(t.rows[0].cells, header):
        c.text = ""
        r = c.paragraphs[0].add_run(h)
        r.bold = True
        r.font.size = Pt(font)
    for row in data:
        cells = t.add_row().cells
        for c, v in zip(cells, row):
            c.text = ""
            r = c.paragraphs[0].add_run(str(v))
            r.font.size = Pt(font)
    if widths:
        t.autofit = False
        for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), widths):
            gc.set(qn("w:w"), str(int(w * 567)))
        for row in t.rows:
            for c, w in zip(row.cells, widths):
                c.width = Cm(w)
    return t


tables = {}
tables["versions"] = ("表 2-1 所选项目、案例数与版本",
    make_table(["项目", "案例数（占24）", "工作簿 ID", "仓库", "snapshot_hash", "日期"],
        [["virtual_oss", "7（29.2%）", "1–7", REPOS["virtual_oss"][0], REPOS["virtual_oss"][1], REPOS["virtual_oss"][2]],
         ["cpdup", "12（50.0%）", "288–299", REPOS["cpdup"][0], REPOS["cpdup"][1], REPOS["cpdup"][2]],
         ["ctm", "5（20.8%）", "283–287", REPOS["ctm"][0], REPOS["ctm"][1], REPOS["ctm"][2]]],
        widths=[2, 2, 1.8, 3.5, 5, 1.8], font=7))
tables["evidence"] = ("表 3-2 各案例的位置、工具检出与判断依据",
    make_table(["ID", "项目/函数@文件:行", "该行内容摘录", "Cppcheck(±3行)", "判断依据"],
        [[r["id"], f'{r["proj"]}/{r["fn"]}@{os.path.basename(r["path"])}:{r["line"]}', r["code"][:48],
          ", ".join(r["hits"]) if r["hits"] else "无", r["why"]] for r in rows],
        widths=[1, 3, 3, 1.8, 8.5], font=7))

# results table: reuse the template's own 3-column table, add rows
res_tbl = None
for t in doc.tables:
    if [c.text for c in t.rows[0].cells] == ["Instance ID", "Commit URL", "Checking Result"]:
        res_tbl = t
tmpl_row = copy.deepcopy(res_tbl.rows[-1]._tr)
while len(res_tbl.rows) - 1 < len(rows):
    res_tbl._tbl.append(copy.deepcopy(tmpl_row))
for row, r in zip(res_tbl.rows[1:], rows):
    for c, v in zip(row.cells, [str(r["id"]), r["url"], r["res"].replace("0", "0 (False Positive)") if r["res"] == "0" else r["res"]]):
        c.text = ""
        run = c.paragraphs[0].add_run(v)
        run.font.size = Pt(7)
tables["results"] = ("表 3-1 核验结果（Instance ID / Commit URL / Checking Result）", res_tbl)


def emit(h_text, blocks, keep_template_tables=False):
    h = find_heading(h_text)
    clear_after(h)
    cur = h
    for b in blocks:
        kind = b[0]
        if kind == "p":
            el = new_par(b[1])._p
        elif kind == "h3":
            el = new_par(b[1], style="Heading 3")._p
        elif kind == "fig":
            p = doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run().add_picture(f"{figdir}/{b[1]}", width=Cm(12))
            cap = new_par(b[2], style="Normal", align=WD_ALIGN_PARAGRAPH.CENTER, size=10)
            cur.addnext(p._p)
            p._p.addnext(cap._p)
            cur = cap._p
            continue
        elif kind == "tbl":
            cap, t = tables[b[1]]
            capp = new_par(cap, style="Normal", align=WD_ALIGN_PARAGRAPH.CENTER, bold=True, size=10)
            cur.addnext(capp._p)
            capp._p.addnext(t._tbl)
            sp = new_par("", style="Normal")
            t._tbl.addnext(sp._p)
            cur = sp._p
            continue
        cur.addnext(el)
        cur = el


# 1.3 environment: keep the heading, replace its prompt paragraphs
emit("设计环境", S["设计环境"])
for key in ["静态分析工具选择", "案例选择与项目版本", "代表性案例的分析过程", "静态分析结果与案例核验",
            "遇到的问题与解决方案", "案例选择与智能体生成过程", "验证结果与分析",
            "开源软件漏洞类型理解", "静态分析/大模型/智能体工具使用感想", "整体实验不足与改进之处", "意见和建议"]:
    emit(key, S[key])


def reading_blocks(d):
    t, a, v, pid = d["title_row"]
    B = [("p", f"Title: {t}"), ("p", f"Authors: {a}"), ("p", f"Venue: {v}    Paper ID: {pid}"),
         ("p", "DOI or stable link: " + d["link"]),
         ("h3", "1. Abstract"), ("p", d["abstract"]),
         ("h3", "2. Key Problem"), ("p", d["problem"]),
         ("h3", "3. Inputs"), ("p", d["inputs"]),
         ("h3", "4. Outputs"), ("p", d["outputs"]),
         ("h3", "5. Why the paper is accepted?"), ("p", d["accepted"]),
         ("h3", "6. Summary"), ("p", d["summary"]),
         ("h3", "7. Research Pattern")]
    names = ["Problem and motivation", "Observation and insight", "Research challenge",
             "Method and validation", "Discussion and validity"]
    for n, x in zip(names, d["pattern"]):
        B.append(("p", f"{n}: " + x.replace("**", "")))
    B.append(("p", "Related paper: " + d["related"]))
    B += [("h3", "8. Evaluation"), ("p", d["eval_design"])]
    for res in d["results"]:
        B.append(("p", f"Claim: {res[0]} | Baseline: {res[1]} | Result: {res[2]} | Source: {res[3]}"))
    B += [("p", "LLM: " + d["llm"]), ("h3", "9. Reflection"),
          ("p", "9.1 Course and task: " + d["r91"][0]),
          ("p", "Technical connection: " + d["r91"][1]),
          ("p", "What you would change: " + d["r91"][2]),
          ("p", "9.2 " + d["r92"]), ("p", "9.3 " + d["r93"])]
    return B


emit("论文阅读报告#1", reading_blocks(mr.R1))
emit("论文阅读报告#2", reading_blocks(mr.R2))
doc.save(out)
print("saved", out)
