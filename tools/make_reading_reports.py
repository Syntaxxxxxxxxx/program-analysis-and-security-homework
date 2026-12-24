#!/usr/bin/env python3
"""Fill the paper-reading-report template (附件2) for two papers.

Usage: python3 make_reading_reports.py <template.docx> <outdir>
Student name / ID are intentionally left blank.
"""
import copy
import sys
import docx
from docx.table import Table
from docx.text.paragraph import Paragraph

R1 = dict(
    file="Reading_Report_1_CallGraphPruning",
    title_row=("Is Call Graph Pruning Really Effective? An Empirical Re-evaluation",
               "Mohammad Rafieian, Vlad Birsan, Kunal Katiyar, Dylan Zhong, Shiyi Wei",
               "ICSE 2026", "11 (Interprocedural Analysis)"),
    link="DOI: 10.1145/3744916.3773247  |  Preprint: https://mohpydev.github.io/papers/call-graph-pruning-preprint.pdf",
    abstract=("Quotation (published abstract, ICSE '26 preprint): \"Recently proposed call graph pruning techniques, which use "
              "machine learning to predict and reduce false positives in static call graphs, have reported impressive results and "
              "demonstrated practicality for downstream analyses. However, as we research the methodology of how datasets are created "
              "and how evaluation is conducted in these research projects, we identify many risk factors that may make the reported "
              "results incomplete or even invalid. [...] We first construct a new dataset of real-world programs, applying three "
              "complementary labeling approaches, resulting in 41,952 labels. [...] Our results show that pruning is not as effective "
              "as reported in prior work, improving precision at the cost of significant coverage loss.\""),
    problem=("Developers of static analyses (e.g. vulnerability-reachability or taint tools) suffer from false edges in over-approximate "
             "call graphs, and ML-based pruners (cgPruner, AutoPruner, CodeT5+ variants) were reported to remove them cheaply. The "
             "reported gains are doubtful because every prior dataset treats \"edge absent from the dynamic call graph\" as a false "
             "edge, although dynamic graphs under-approximate: in the paper's own check 313 of 348 sampled \"false\" NJR1 edges were "
             "actually true. If this is wrong, practitioners would adopt a pruner that silently drops real calls."),
    inputs=("The study takes static call graphs from WALA, Doop and OPAL (7 configurations) for 4 real Java programs (Axion, Batik, Jasml, "
            "Xerces) plus labeled edges (dynamic, analysis-option partial order, and manual labels)."),
    outputs=("It measures precision and coverage (recall of true edges) of original versus pruned call graphs and the precision/recall/F1 of "
             "five edge classifiers, showing whether pruning improves quality without losing true edges."),
    accepted=("Killer contribution: shows that the field's ground truth is flawed, then rebuilds a validated 41,952-label dataset "
              "(dynamic + partial-order + manual) and shows pruning mostly trades coverage for precision. Useful correction of "
              "practice, high impact on reproducibility, simple elegant labeling idea."),
    summary=("Machine-learning call-graph pruners classify each static call edge as true or false and delete low-confidence edges. "
             "Rafieian et al. argue that earlier evaluations are unreliable because unobserved edges were labeled false. They relabel "
             "NJR1 (65% true, 1.1% false, 33.9% unknown after manual sampling), build a new dataset with three complementary labelling "
             "methods, and re-run cgPruner, AutoPruner and CodeT5+-style models across WALA, Doop and OPAL configurations. Pruning "
             "raises precision by at most a few points but loses a significant share of true edges, and models trained across tools "
             "and configurations are as good as configuration-specific ones."),
    pattern=[
        "Prior work reports large precision gains (e.g. +40%) from ML pruning, so downstream analyses could rely on it. Motivation: call-graph false positives are costly.",
        "**All datasets use dynamic call graphs as ground truth, so unseen edges count as false. Manual check: 313/348 sampled \"false\" edges were true. Convincing because it is a direct, sampled (95% confidence) audit of the premise.**",
        "No dataset has validated false edges at scale; labeling a call graph by hand is expensive; reflection and complex invocations were disabled/absent in NJR1.",
        "**Three labelers: fuzzing-improved dynamic CGs (31,397 true), precision partial orders between analysis options (9,807 false), manual labels (485 true/263 false, kappa reported). Re-train 5 models, 7 configurations, 120 models, program-wise splits.**",
        "Threats: single-labeler bias is mitigated by 3 labelers with expert; only 4 programs and Java; holdout (manual) set differs from auto set (RF precision 60% vs 82% on OC1).",
    ],
    related="Utture et al., cgPruner (ICSE 2022); Le-Cong et al., AutoPruner (ESEC/FSE 2022); Mir et al., ML-based CG pruning (NYXCorpus, 2024); Mordahl et al. (partial orders of analysis options).",
    eval_design=("Subjects: four XCorpus programs (Axion 24k, Batik 179k, Jasml 5.6k, Xerces 192k LoC); three call-graph frameworks and 7 "
                 "configurations (WC1-3, DC1-3, OC1), 88/81/10 candidate configurations were generated, 3-hour timeout. Baselines are the "
                 "three published pruners (RF, fine-tuned CodeBERT, fine-tuned CodeT5+) plus two lightweight variants (Bert-NN, T5-NN). "
                 "Control: identical program-wise leave-one-out splits, oversampling ratio 1 (best of ratios 0.1-1.0), default thresholds "
                 "(0.5; RF 0.45) copied from the original papers, same tool configurations as for labeling."),
    results=[
        ("Updated NJR1 labels (ValidNJR1 vs AssumeNJR1)", "Original CG precision 0.54 (assumed labels) vs 0.97 (validated labels)",
         "With assumed labels cgPruner/AutoPruner gain >10 points precision but lose ~8-10 points coverage (0.71 to 0.61/0.63); with validated labels precision changes 0.97 to 0.96/0.98 and coverage stays 0.71",
         "Sec. 2.2.2, Table 1"),
        ("RQ1: pruning on new dataset", "Original call graph of each configuration",
         "Best precision gain 9 points (Bert, WC1, validation) with 12-point coverage loss; holdout precision generally lower than validation",
         "Sec. 5.1, Table 3-4"),
    ],
    llm=("The pruners use pre-trained code language models: CodeBERT and CodeT5+ (fine-tuned as in the original papers, plus frozen "
         "variants Bert-NN/T5-NN) as feature extractors for caller/callee source code; they are not generative LLMs. The study can separate "
         "model effect from structure features because RF (structure only) is compared with LM-based variants. One concern is leakage/"
         "variation: only 4 programs, 3-4-fold program-wise splits, no repeated-seed variance reported in the parts I read, and "
         "fine-tuning cost forced limited balancing experiments for Bert/T5."),
    r91=("Program Analysis and Security course project (this semester): verifying 24 LLM-reported vulnerability candidates in cpdup, ctm and "
         "virtual_oss with Cppcheck (and a GCC-analyzer attempt).",
         "The project has the same structure as the paper: an automatic producer (LLM, confidence 8-10) emits candidates and I used a second, "
         "partly manual oracle to relabel them. As in the paper, an \"absent\" signal (no Cppcheck warning, edge not in dynamic CG) is not "
         "evidence of falsehood, so I labeled each case by reading the code and recorded the tool result separately.",
         "PROPOSAL (not yet done): sample 50 of the 300 candidates, have two people label them independently, and check whether LLM "
         "confidence 10 vs 8 predicts real vulnerabilities. Prediction: confidence is not significantly associated with true labels (Cohen's kappa between labelers should be reported)."),
    r92=("I learned that a benchmark's labeling rule can matter more than the model: the 313/348 mislabeled-edge audit and the contrast between "
         "AssumeNJR1 (+10 points precision) and ValidNJR1 (no gain) is the evidence that changed my view. Pruning looks good only because the "
         "original call graph appeared to have 46% false edges when it really had few. Next research question: can partial-order labeling "
         "(precise vs less-precise configuration) be combined with an LLM judge to label false edges at scale, and how often does the "
         "judge agree with human labelers on the hard 'unknown' third of edges?"),
    r93=("I used an AI assistant (Antigravity/Gemini-based coding agent) to find the paper text, draft this report from the abstract and "
         "the preprint, and propose the link to my project. I checked one AI suggestion against the paper: the draft claimed that pruning "
         "\"reduces coverage by about 25%\"; the 25% figure comes from the earlier 2024 NYXCorpus study, whereas this paper reports 9-point "
         "precision gain for 12-point coverage loss in its best case, so I corrected it. I kept the partial-order description, which I "
         "verified in Section 3.2.2. Student must re-verify all numbers before submission."),
)

R2 = dict(
    file="Reading_Report_2_ReFine_IFDS",
    title_row=("Restart and Refine: Scalable IFDS Taint Analysis across Memory Budgets",
               "Yujiang Gui, Yonggang Tao, Jingling Xue", "PLDI 2026", "06 (Program Slicing and Taint Analysis)"),
    link="DOI: 10.1145/3808326  |  https://pldi26.sigplan.org/details/pldi-2026-papers/83/Restart-and-Refine-Scalable-IFDS-Taint-Analysis-across-Memory-Budgets",
    abstract=("Quotation (PLDI 2026 program page): \"Existing improvements target scalability or precision under abundant memory but remain "
              "fragile under constrained resources. We present ReFine, an iterative restart-and-refinement framework that enables scalable "
              "IFDS taint analysis across diverse memory budgets. When memory is exhausted, ReFine reuses partial results from terminated "
              "runs as sound under-approximations to guide subsequent iterations. [...] Evaluated on 31 real-world Android apps [...] "
              "analyzing 5.0x more apps under 16 GB and 2.4x more under 800 GB, with up to 52.5x speedup.\""),
    problem=("Security analysts running IFDS-based taint analysis on large Android apps hit out-of-memory failures: existing IFDS solvers "
             "either need hundreds of GB or lose precision to scale, and a run that dies yields nothing. The failure matters because the "
             "analysis cannot report any leak at all on those apps. (Concrete example inputs: the 31 Android apps in the evaluation; "
             "per-app details were not available to me.)"),
    inputs=("The method receives an app's program (Android bytecode/IR), taint sources and sinks, and a memory budget, and assumes a "
            "standard IFDS taint solver that can be run repeatedly."),
    outputs=("It returns the set of taint flows (source-to-sink paths) computed to a fixpoint despite memory limits, meaning a sound result "
             "that would otherwise be unobtainable under the given budget."),
    accepted=("Turns a failed, out-of-memory run into useful work: partial results become sound under-approximations, and monotonicity "
              "under field extension lets long access paths be summarized by prefixes. Formal fixpoint proofs plus big practical gains "
              "(5.0x more apps at 16 GB, up to 52.5x speedup)."),
    summary=("ReFine wraps an existing IFDS taint analysis in a loop: run until memory is exhausted, keep the partial facts as a "
             "sound lower bound, abstract the facts (long access paths replaced by their prefixes, justified because taint propagation "
             "is monotonic under field extension), and restart the analysis guided by this abstraction, refining until the exact fixpoint "
             "is reached. The process is formalized as a fixpoint computation over product semilattices, with proofs of soundness, "
             "correctness and termination, and it gives different budgets a smooth trade-off between speed and memory."),
    pattern=[
        "IFDS taint analysis is the workhorse of Android security tools but is memory-hungry; failures under limited memory are common.",
        "**Insight: taint propagation is monotonic under field extension, so a longer access path can be safely summarized by a prefix, and partial results of a terminated run remain sound under-approximations. Convincing because it makes the wasted work reusable.**",
        "How to restart at a partial-analysis point without losing soundness or precision, and while guaranteeing termination.",
        "**Iterative restart-and-refine algorithm formalized over product semilattices with soundness, correctness and termination proofs; evaluated on 31 Android apps against a state-of-the-art IFDS taint analysis.**",
        "Not verified from the full text: threats to validity, applicability beyond Android/taint, and overhead of repeated restarts (to be checked in the paper).",
    ],
    related="Prior scalable IFDS work (disk-assisted IFDS, e.g. DiskDroid; sparse IFDS/SparseDroid; FlowDroid) -- exact baseline is stated in the full paper, which I could not access.",
    eval_design=("From the abstract: 31 real-world Android apps, compared with a state-of-the-art IFDS taint analysis that ReFine wraps, under "
                 "memory budgets of 16 GB and 800 GB. Choice of baseline and controls (same solver inside the framework) follow from "
                 "'wraps it'; sample size 31 is small, and I could not verify timeouts, app selection or sources/sinks configuration "
                 "because only the abstract and program page were available."),
    results=[
        ("Number of apps analyzed within the memory budget", "State-of-the-art IFDS taint analysis, same apps (n = 31)",
         "5.0x more apps at 16 GB, 2.4x more at 800 GB", "Abstract (PLDI program page)"),
        ("Running time", "Same baseline analysis", "up to 52.5x speedup (a maximum, not an average)", "Abstract (PLDI program page)"),
    ],
    llm="Not applicable: the paper does not use a large language model (it is a formal static-analysis technique).",
    r91=("Program Analysis and Security course project: Cppcheck/GCC-analyzer runs on cpdup, ctm and virtual_oss, where the "
         "GCC analyzer could not be run on cpdup/virtual_oss because of BSD-specific headers, so some analyses simply failed.",
         "Relation: ReFine reuses sound partial results of a failed run. My failed analysis runs produced no reusable result, but "
         "Cppcheck's per-file results are an example of partial results that could be abstracted and reused.",
         "PROPOSAL (not yet done): run a taint-style rule (e.g. Semgrep taint mode or CodeQL) on ctm with 1 GB / 4 GB memory limits "
         "and check whether truncated runs report a subset of the full run's findings (prediction: findings(truncated) is a subset of findings(full))."),
    r92=("I learned that failure under resource limits can be turned into progress if partial results are sound under-approximations and the "
         "abstraction is justified by a monotonicity property. The evidence that most influenced me is the 5.0x more apps analyzed at 16 GB. "
         "Caveat: I only had the abstract, not the full paper. Research question: does the same prefix-summarization idea work for "
         "heap-heavy C code (field-sensitive taint over structs) and how does its precision loss compare with sparse analyses?"),
    r93=("I used an AI assistant (Antigravity/Gemini-based coding agent) to locate the abstract and draft the report. Because the full text was not "
         "accessible, I checked an AI-drafted claim about the baseline against the abstract and removed it: the AI had named a specific "
         "baseline tool that the abstract does not name. I kept only numbers appearing in the abstract. The student must read the full paper "
         "and fix Sections 2, 7, 8 before submission."),
)


def para_after(ref_el, doc, style, text):
    new = copy.deepcopy(ref_el)
    ref_el.addnext(new)
    p = Paragraph(new, doc)
    for r in list(p.runs)[1:]:
        r._r.getparent().remove(r._r)
    if p.runs:
        p.runs[0].text = text
    else:
        p.add_run(text)
    return p


def clear_para(p):
    """Remove runs and content-control placeholders (w:sdt), keep w:pPr."""
    for child in list(p._p):
        if not child.tag.endswith('}pPr'):
            p._p.remove(child)


def set_text(p, text):
    clear_para(p)
    p.add_run(text)


def set_cell(cell, text):
    p = cell.paragraphs[0]
    # support **bold** whole-cell
    bold = text.startswith("**")
    text = text.strip("*")
    clear_para(p)
    run = p.add_run(text)
    run.bold = bold


def build(template, out, d):
    doc = docx.Document(template)
    els = list(doc.element.body.iterchildren())

    def P(i):
        return Paragraph(els[i], doc)

    def T(i):
        return Table(els[i], doc)

    t0 = T(2)
    t, a, v, pid = d["title_row"]
    set_cell(t0.rows[0].cells[1], "")
    set_cell(t0.rows[0].cells[3], "2026-12-24")
    set_cell(t0.rows[1].cells[1], t)
    set_cell(t0.rows[2].cells[1], a)
    set_cell(t0.rows[3].cells[1], v)
    set_cell(t0.rows[3].cells[3], pid)
    set_text(P(3), "DOI or stable link: " + d["link"])
    set_text(P(6), d["abstract"])
    set_text(P(9), d["problem"])
    set_text(P(12), d["inputs"])
    set_text(P(15), d["outputs"])
    set_text(P(18), d["accepted"])
    set_text(P(21), d["summary"])
    t1 = T(24)
    for row, txt in zip(t1.rows[1:], d["pattern"]):
        set_cell(row.cells[1], txt)
    set_text(P(25), "Related paper, if available: " + d["related"])
    set_text(P(28), d["eval_design"])
    t2 = T(30)
    for row, vals in zip(t2.rows[1:], d["results"]):
        for c, v_ in zip(row.cells, vals):
            set_cell(c, v_)
    set_text(P(34), d["llm"])
    t3 = T(39)
    for row, txt in zip(t3.rows, d["r91"]):
        set_cell(row.cells[1], txt)
    set_text(P(43), d["r92"])
    set_text(P(46), d["r93"])
    # remove the trailing empty Response paragraphs and the embedded
    # instruction paragraph that was found in the template (not followed)
    for i in range(47, 59):
        els[i].getparent().remove(els[i])
    doc.save(out)


if __name__ == "__main__":
    tpl, outdir = sys.argv[1], sys.argv[2]
    for d in (R1, R2):
        build(tpl, f"{outdir}/{d['file']}.docx", d)
        print("wrote", d["file"])
