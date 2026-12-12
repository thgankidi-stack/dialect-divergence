"""LaTeX tables and number macros for the paper, generated from run outputs only.
Usage: python -m ddiv.tables <day1_run_dir> <versions_dir> <out_dir>
Every number the paper reports about the results is a macro defined in numbers.tex.
"""
import json
import os
import sys
from collections import Counter, defaultdict

from . import generator as G
from . import labels as L

SILENT = {"silent_value", "silent_rows", "masked_error"}
LOUD = {"target_error", "translate_error"}
NAMES = {"pg_roundtrip": "PostgreSQL round trip", "pg_roundtrip+schema": "PostgreSQL round trip + schema",
         "duckdb": "DuckDB", "duckdb+schema": "DuckDB + schema", "sqlite": "SQLite",
         "sqlite+schema": "SQLite + schema", "datafusion": "DataFusion (untranslated)"}
MACRO = {"pg_roundtrip": "Rt", "pg_roundtrip+schema": "RtS", "duckdb": "Duck", "duckdb+schema": "DuckS",
         "sqlite": "Lite", "sqlite+schema": "LiteS", "datafusion": "Fusion"}
FAM = ["arithmetic", "rounding", "cast", "string", "null", "boolean", "temporal", "aggregate", "grouping",
       "ordering", "setop", "window", "error", "literal"]


_ESC = {"\\": r"\textbackslash{}", "_": r"\_", "%": r"\%", "&": r"\&", "#": r"\#", "^": r"\^{}",
        "{": r"\{", "}": r"\}", "~": r"\~{}", "$": r"\$"}


def esc(s):
    return "".join(_ESC.get(ch, ch) for ch in str(s))


def pyval(s):
    """Python repr of a result value -> readable text."""
    import re
    s = str(s)
    m = re.match(r"datetime\.datetime\((\d+), (\d+), (\d+)(?:, (\d+))?(?:, (\d+))?(?:, (\d+))?(?:, (\d+))?(, tzinfo=.*)?\)", s)
    if m:
        y, mo, d, h, mi, se, us, tz = m.groups()
        out = f"{int(y):04d}-{int(mo):02d}-{int(d):02d} {int(h or 0):02d}:{int(mi or 0):02d}:{int(se or 0):02d}"
        return out + (" UTC" if tz else "")
    m = re.match(r"datetime\.date\((\d+), (\d+), (\d+)\)", s)
    if m:
        return "{:04d}-{:02d}-{:02d}".format(*map(int, m.groups()))
    m = re.match(r"Decimal\('([^']*)'\)", s)
    if m:
        return m.group(1)
    return s


def pct(a, b):
    return f"{100 * a / b:.1f}"


def main(run_dir, vdir, out):
    os.makedirs(out, exist_ok=True)
    rows = [json.loads(l) for l in open(os.path.join(run_dir, "results.jsonl"), encoding="utf-8")]
    summ = json.load(open(os.path.join(run_dir, "summary.json")))
    env = json.load(open(os.path.join(run_dir, "environment.json")))
    vers = json.load(open(os.path.join(vdir, "versions_summary.json")))
    queries = [json.loads(l) for l in open(os.path.join(run_dir, "queries.jsonl"), encoding="utf-8")]
    targets = list(NAMES)
    m = {}  # macro name -> value

    nq = len(queries)
    m["NQueries"] = nq
    m["NTemplates"] = len(G.ROWWISE) + len(G.TABLE) + len(G.LITERAL)
    m["NFamilies"] = len({q["family"] for q in queries})
    m["NRows"] = 9
    m["NRowwise"] = sum(q["shape"] == "rowwise" for q in queries)
    m["NTable"] = sum(q["shape"] == "table" for q in queries)
    m["NLiteral"] = sum(q["shape"] == "literal" for q in queries)
    m["RefErrors"] = summ["outcomes"]["pg_roundtrip"]["agree_error"]
    m["RunSeconds"] = env["seconds"]
    for t in targets:
        o = summ["outcomes"][t]
        k = MACRO[t]
        m[f"Silent{k}"] = o["silent"]
        m[f"SilentPct{k}"] = pct(o["silent"], o["total"])
        m[f"Loud{k}"] = o["loud"]
        m[f"Masked{k}"] = o["masked_error"]
        m[f"TypeOnly{k}"] = o["type_only"]
        m[f"Agree{k}"] = o["agree"]
        if t in summ["warnings"]:
            w = summ["warnings"][t]
            m[f"Warned{k}"] = w["warned"]
            m[f"SilentWarned{k}"] = w["silent_warned"]
        for c in L.CAUSES:
            m[f"Cause{k}{c.title().replace('_', '')}"] = summ["silent_by_cause"][c][t]
    # distinct features with any silent divergence, per target and overall
    feats = defaultdict(set)
    for r in rows:
        if r["outcome"] in SILENT:
            feats[r["target"]].add((r["family"], r["feature"]))
    m["DistinctFeaturesAll"] = len(set().union(*[feats[t] for t in targets if not t.startswith("pg")]))
    for t in targets:
        m[f"SilentTpl{MACRO[t]}"] = len(feats[t])  # templates behind the silent queries of each target
    m["NFeatures"] = len({(q["family"], q["feature"]) for q in queries})
    # silent in every translated/untranslated engine (plain modes)
    plain = ["duckdb", "sqlite", "datafusion"]
    per_q = defaultdict(set)
    for r in rows:
        if r["target"] in plain and r["outcome"] in SILENT:
            per_q[r["qid"]].add(r["target"])
    m["SilentAllThree"] = sum(len(v) == 3 for v in per_q.values())
    m["SilentAnyPlain"] = len(per_q)
    # versions
    vs = sorted(vers, key=lambda v: tuple(int(x) for x in v.split(".")))
    first, last = vs[0], vs[-1]
    m["VFirst"], m["VLast"], m["NReleases"] = first, last, len(vs)
    for t in ["duckdb", "sqlite"]:
        k = MACRO[t]
        sil = [vers[v][t]["silent"] for v in vs]
        loud = [vers[v][t]["loud"] for v in vs]
        m[f"VSilentMin{k}"], m[f"VSilentMax{k}"] = min(sil), max(sil)
        m[f"VLoudFirst{k}"], m[f"VLoudLast{k}"] = loud[0], loud[-1]
        m[f"VSilentFirst{k}"], m[f"VSilentLast{k}"] = sil[0], sil[-1]
    # transitions first -> last release (plain sqlite and duckdb)
    def load(v):
        return {(r["qid"], r["target"]): r["outcome"]
                for r in map(json.loads, open(os.path.join(vdir, v, "results.jsonl"), encoding="utf-8"))}
    a, b = load(first), load(last)
    cls = lambda o: "silent" if o in SILENT else "loud" if o in LOUD else "ok"
    for t in ["duckdb", "sqlite"]:
        tr = Counter((cls(a[k]), cls(b[k])) for k in a if k[1] == t)
        k = MACRO[t]
        m[f"LoudToSilent{k}"] = tr[("loud", "silent")]
        m[f"LoudToOk{k}"] = tr[("loud", "ok")]
        m[f"SilentToOk{k}"] = tr[("silent", "ok")]
    m["RtBadReleases"] = sum(1 for v in vs if vers[v]["pg_roundtrip"]["silent"] > 0)

    with open(os.path.join(out, "numbers.tex"), "w", encoding="utf-8") as f:
        f.write("% generated by ddiv.tables; do not edit\n")
        for k, v in m.items():
            f.write(f"\\newcommand{{\\n{k}}}{{{v}}}\n")

    # Table: outcomes per target
    cols = ["agree", "type_only", "silent_value", "masked_error", "target_error", "agree_error"]
    with open(os.path.join(out, "tab_outcomes.tex"), "w", encoding="utf-8") as f:
        f.write("\\begin{tabular}{@{}lrrrrrrr@{}}\\toprule\n")
        f.write("Target & Agree & Type & Silent & Masked & Target & Both & Silent \\\\\n & & only & value & error & error & error & \\% \\\\\\midrule\n")
        for t in targets:
            o = summ["outcomes"][t]
            f.write(f"{NAMES[t]} & " + " & ".join(str(o[c]) for c in cols) + f" & {pct(o['silent'], o['total'])} \\\\\n")
        f.write("\\bottomrule\\end{tabular}\n")

    # Table: query set by family
    fam_q = Counter(q["family"] for q in queries)
    fam_t = Counter()
    for fam, *_ in G.ROWWISE:
        fam_t[fam] += 1
    for fam, *_ in G.TABLE:
        fam_t[fam] += 1
    for fam, *_ in G.LITERAL:
        fam_t[fam] += 1
    with open(os.path.join(out, "tab_families.tex"), "w", encoding="utf-8") as f:
        f.write("\\begin{tabular}{@{}lrrrrr@{}}\\toprule\n")
        f.write("Family & Templates & Queries & \\multicolumn{3}{c}{Silent divergences (plain translation)}\\\\\n")
        f.write("\\cmidrule(l){4-6} & & & DuckDB & SQLite & DataFusion \\\\\\midrule\n")
        for fam in FAM:
            s = summ["silent_by_family"][fam]
            f.write(f"{fam} & {fam_t[fam]} & {fam_q[fam]} & {s['duckdb']} & {s['sqlite']} & {s['datafusion']} \\\\\n")
        tot = {t: sum(summ['silent_by_family'][x][t] for x in FAM) for t in plain}
        f.write(f"\\midrule Total & {sum(fam_t.values())} & {nq} & {tot['duckdb']} & {tot['sqlite']} & {tot['datafusion']} \\\\\n")
        f.write("\\bottomrule\\end{tabular}\n")

    # Table: warnings
    with open(os.path.join(out, "tab_warnings.tex"), "w", encoding="utf-8") as f:
        f.write("\\begin{tabular}{@{}lrrrr@{}}\\toprule\n")
        f.write("Target & Queries with a warning & Silent divergences & Silent and warned & Recall \\\\\\midrule\n")
        for t in ["duckdb", "duckdb+schema", "sqlite", "sqlite+schema"]:
            w = summ["warnings"][t]
            rec = f"{w['silent_warned'] / w['silent']:.2f}" if w["silent"] else "--"
            f.write(f"{NAMES[t]} & {w['warned']} & {w['silent']} & {w['silent_warned']} & {rec} \\\\\n")
        f.write("\\bottomrule\\end{tabular}\n")

    # Table: versions
    with open(os.path.join(out, "tab_versions.tex"), "w", encoding="utf-8") as f:
        f.write("\\begin{tabular}{@{}lrrrrrr@{}}\\toprule\n")
        f.write("Release & \\multicolumn{2}{c}{DuckDB} & \\multicolumn{2}{c}{SQLite} & \\multicolumn{2}{c}{Round trip}\\\\\n")
        f.write("\\cmidrule(lr){2-3}\\cmidrule(lr){4-5}\\cmidrule(l){6-7} & silent & loud & silent & loud & silent & loud\\\\\\midrule\n")
        for v in vs:
            r = vers[v]
            f.write(f"{v} & {r['duckdb']['silent']} & {r['duckdb']['loud']} & {r['sqlite']['silent']} & "
                    f"{r['sqlite']['loud']} & {r['pg_roundtrip']['silent']} & {r['pg_roundtrip']['loud']} \\\\\n")
        f.write("\\bottomrule\\end{tabular}\n")

    # Table: examples (selected features; values come from the results)
    picks = [("duckdb", "literal", "int_div"), ("duckdb", "temporal", "date_trunc_date"),
             ("duckdb", "string", "like_escape"), ("sqlite", "string", "like"),
             ("sqlite", "temporal", "ts_plus_interval"), ("sqlite", "rounding", "trunc_1"),
             ("duckdb", "temporal", "to_char_dy"), ("datafusion", "arithmetic", "caret"),
             ("datafusion", "literal", "array_index_neg"), ("duckdb", "error", "int_div_zero")]
    with open(os.path.join(out, "tab_examples.tex"), "w", encoding="utf-8") as f:
        f.write("\\begin{tabular}{@{}p{1.6cm}p{4.2cm}p{4.4cm}p{1.6cm}p{1.6cm}@{}}\\toprule\n")
        f.write("Target & PostgreSQL & Translated & PostgreSQL result & Target result\\\\\\midrule\n")
        for t, fam, feat in picks:
            r = next(x for x in rows if x["target"] == t and x["family"] == fam and x["feature"] == feat
                     and x["outcome"] in SILENT)
            d = r.get("detail") or {}
            fi = d.get("first", {}) if isinstance(d, dict) else {}
            ref = "error" if r["ref_error"] else fi.get("ref", "")
            got = fi.get("got", "") if not r["ref_error"] else (repr(r["got_rows"][0][0]) if r["got_rows"] else "")
            short = lambda s: s.replace("SELECT id, ", "").replace(" AS v FROM t ORDER BY id NULLS LAST", "") \
                .replace(" AS v FROM t ORDER BY id", "").replace("SELECT ", "").replace(" AS v", "")
            val = lambda s: esc(pyval(s))
            f.write(f"{NAMES[t].replace(' (untranslated)', '')} & \\texttt{{{esc(short(r['sql_pg']))}}} & "
                    f"\\texttt{{{esc(short(r['sql_target']))}}} & {val(ref)} & {val(got)} \\\\\n")
        f.write("\\bottomrule\\end{tabular}\n")
    print(f"{len(m)} macros, 5 tables -> {out}")


if __name__ == "__main__":
    main(*sys.argv[1:4])
