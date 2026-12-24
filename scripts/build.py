"""Build the tables and pages from data/*.csv. Quarto runs this before each render.

Uses only the Python standard library. It stops with a clear message if the
data does not fit together, so a half-added model never reaches the site.
"""
import csv
import html
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT, MODELS = ROOT / "data", ROOT / "_generated", ROOT / "models"
LEVELS = {4: "Delegate", 3: "Review", 2: "Check everything", 1: "Do not rely"}
MEANING = {
    4: "A sample check is enough",
    3: "A good draft that needs a competent reviewer",
    2: "Verify each material claim or step",
    1: "Use only for ideas",
}
GRADES = {
    "A": "This model or its immediate predecessor, on closely matching work",
    "B": "An older model from the same maker, on matching work",
    "C": "Neighbouring work, or other makers' models only",
    "D": "Nothing found",
}
esc = html.escape


def read(name):
    with open(DATA / name, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check(ok, message):
    if not ok:
        raise SystemExit(f"data error: {message}")


def nice_date(iso):
    d = date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


roles, models = read("roles.csv"), read("models.csv")
ratings, evidence = read("ratings.csv"), read("evidence.csv")
areas, duels = read("other_areas.csv"), read("head_to_head.csv")
role_ids = [r["role_id"] for r in roles]
groups = list(dict.fromkeys(r["group"] for r in roles))
ev = {e["evidence_id"]: e for e in evidence}
model_ids = [m["model_id"] for m in models]

check(len(ev) == len(evidence), "evidence.csv has a repeated evidence_id")
by_model = {m: {} for m in model_ids}
for r in ratings:
    where = f"ratings.csv, {r['model_id']}, role {r['role_id']}"
    check(r["model_id"] in by_model, f"{where}: model is not in models.csv")
    check(r["role_id"] in role_ids, f"{where}: role is not in roles.csv")
    check(r["role_id"] not in by_model[r["model_id"]], f"{where}: appears twice")
    check(r["evidence_grade"] in GRADES, f"{where}: evidence_grade must be A, B, C or D")
    for k in ("self_rating", "adjusted_rating"):
        check(r[k] in {"1", "2", "3", "4"}, f"{where}: {k} must be 1 to 4")
        r[k] = int(r[k])
    if r["self_rating"] != r["adjusted_rating"]:
        check(r["reason_for_change"], f"{where}: a changed rating needs a reason_for_change")
    by_model[r["model_id"]][r["role_id"]] = r
for m, rows in by_model.items():
    missing = [i for i in role_ids if i not in rows]
    check(not missing, f"{m} has no rating for role(s) {', '.join(missing)}")
for table, rows in (("ratings.csv", ratings), ("other_areas.csv", areas)):
    for r in rows:
        for i in r["evidence_ids"].split():
            check(i in ev, f"{table}: evidence_id '{i}' is not in evidence.csv")
check(all(a["model_id"] in by_model for a in areas), "other_areas.csv names an unknown model")


def refs(ids):
    return ", ".join(
        f'<a href="{esc(ev[i]["url"])}">{esc(ev[i]["benchmark"])}</a> '
        f'<span class="quiet">({esc(ev[i]["model_tested"])}, {esc(ev[i]["published"])})</span>'
        for i in ids.split()
    )


def table(head, rows, caption, kind=""):
    h = "".join(f'<th scope="col">{c}</th>' for c in head)
    b = "".join(
        "<tr>" + "".join(
            f'<th scope="row" data-label="{head[0]}">{c}</th>' if i == 0 else f'<td data-label="{head[i]}">{c}</td>'
            for i, c in enumerate(r)
        ) + "</tr>" for r in rows
    )
    return f'<table class="data{kind}"><caption>{caption}</caption><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>'


def raw(body):
    return f"```{{=html}}\n{body}\n```\n"


def write(path, text):
    """Leave unchanged files alone, so that quarto preview does not loop."""
    path.parent.mkdir(exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.write_text(text, encoding="utf-8")


def source_line(m):
    return f'{esc(m["name"])} (<code>{esc(m["api_name"])}</code>), {nice_date(m["assessed_on"])}'


# Landing page -----------------------------------------------------------------
first = models[0]
payload = {
    "levels": LEVELS,
    "models": {
        m["model_id"]: {
            "name": m["name"],
            "assessed": nice_date(m["assessed_on"]),
            "url": f'models/{m["model_id"]}.html',
            "ratings": {
                i: {k: by_model[m["model_id"]][i][s] for k, s in
                    (("self", "self_rating"), ("level", "adjusted_rating"), ("grade", "evidence_grade"), ("check", "check_for"))}
                for i in role_ids
            },
        } for m in models
    },
}


def track(i, prev):
    r = by_model[first["model_id"]][i]
    return trace(r["adjusted_rating"], r["self_rating"], prev)


def trace(level, own, prev):
    x = lambda v: (v - 0.5) * 25
    parts = [f'<i class="fill" style="width:{x(level)}%"></i>',
             f'<i class="run" style="left:{x(level)}%"></i>']
    if prev and prev != level:
        parts.append(f'<i class="step" style="left:{x(min(prev, level))}%;width:{abs(prev - level) * 25}%"></i>')
    if own != level:
        parts.append(f'<i class="shift" style="left:{x(min(own, level))}%;width:{abs(own - level) * 25}%"></i>'
                     f'<i class="own" style="left:{x(own)}%"></i>')
    return "".join(parts)


body, prev = [], None
for g, group in enumerate(groups):
    members = [r for r in roles if r["group"] == group]
    body.append(f'<tbody class="stratum s{g % 4}"><tr class="group"><th scope="rowgroup">{esc(group)}</th>'
                f'<td class="track"><span class="plot" aria-hidden="true">{trace(prev, prev, prev) if prev else ""}</span></td><td colspan="2"></td></tr>')
    for r in members:
        x = by_model[first["model_id"]][r["role_id"]]
        body.append(
            f'<tr class="role" data-role="{r["role_id"]}" data-level="{x["adjusted_rating"]}"><th scope="row">{esc(r["role"]).replace("/", "/<wbr>")}</th>'
            f'<td class="track"><span class="visually-hidden">{LEVELS[x["adjusted_rating"]]}</span>'
            f'<span class="plot" aria-hidden="true">{track(r["role_id"], prev)}</span></td>'
            f'<td class="grade">{x["evidence_grade"]}</td><td class="check">{esc(x["check_for"])}</td></tr>')
        prev = x["adjusted_rating"]
    body.append("</tbody>")

options = "".join(f'<option value="{m["model_id"]}">{esc(m["name"])}</option>' for m in models)
if len(models) > 1:
    compare = f'<label for="compare">Compare with</label><select id="compare"><option value="">No other model</option>{options}</select>'
else:
    compare = '<span class="only">Only one model so far. <a href="method.html#add-a-model">Add another to compare</a></span>'
count = lambda n: sum(r["adjusted_rating"] == n for r in by_model[first["model_id"]].values())
buttons = "".join(
    f'<button type="button" data-level="{n}" aria-pressed="false"><b><span class="count">{count(n)}</span> {LEVELS[n]}</b><span>{MEANING[n]}</span></button>'
    for n in (4, 3, 2, 1))
scale = "".join(f"<span>{LEVELS[n]}</span>" for n in (1, 2, 3, 4))

log = f"""<section class="log" aria-labelledby="log-title">
<h2 id="log-title" class="visually-hidden">Ratings for 30 kinds of work</h2>
<div class="controls"><label for="model">Showing</label><select id="model">{options}</select>{compare}
<span class="when">Assessed <span id="assessed">{nice_date(first["assessed_on"])}</span></span></div>
<div class="filters" role="group" aria-label="Highlight one level">{buttons}</div>
<table class="borehole"><caption class="visually-hidden">Adjusted rating, evidence grade and what to check, for each kind of work</caption>
<thead><tr><th scope="col">Kind of work</th><th scope="col"><span class="visually-hidden">Rating</span><span class="scale" aria-hidden="true">{scale}</span></th><th scope="col">Evidence</th><th scope="col" class="check">What to check for</th></tr></thead>
{''.join(body)}</table>
<p class="key"><span class="k-run"></span> Rating after checking the evidence <span class="k-own"></span> The model's own rating, where it differed <span class="k-second" hidden></span><span class="k-second-text" hidden></span></p>
<p class="key">Evidence runs from A, this model tested on matching work, to D, nothing found. <a href="method.html#evidence-grades">How grades work</a></p>
</section>
<script type="application/json" id="ratings">{json.dumps(payload).replace("</", "<" + chr(92) + "/")}</script>"""
write(OUT / "log.md", raw(log))

cover = []
for group in groups:
    ids = [r["role_id"] for r in roles if r["group"] == group]
    cells = [sum(by_model[first["model_id"]][i]["evidence_grade"] == g for i in ids) for g in GRADES]
    cover.append([esc(group)] + [str(c) if c else '<span class="zero">0</span>' for c in cells])
write(OUT / "coverage.md", raw(table(
    ["Area", "A", "B", "C", "D"], cover,
    f"Number of roles with each evidence grade. {source_line(first)}.", " narrow")))

rows = []
for b in dict.fromkeys(d["benchmark"] for d in duels):
    ds = [d for d in duels if d["benchmark"] == b]
    bars = "".join(
        f'<span class="bar{" top" if float(d["score"]) == max(float(x["score"]) for x in ds) else ""}"><span>{esc(d["model"])}</span>'
        f'<span class="rail"><i style="width:{float(d["score"])}%"></i></span><b>{float(d["score"]):.1f}%</b></span>' for d in ds)
    rows.append([f'{esc(ds[0]["measures"])}<span class="sub">{esc(b)}</span>', bars,
                 f'<a href="{esc(ds[0]["url"])}">{esc(ds[0]["run_by"])}</a>, {esc(ds[0]["published"])}'])
write(OUT / "head_to_head.md", raw(table(["Test", "Score", "Run by"], rows, "Published tests taken by both models under the same set-up.")))


def area_table(m):
    mine = [a for a in areas if a["model_id"] == m["model_id"]]
    return "\n".join(
        f"## {h}\n\n" + raw(table(["Area", "What to expect", "Evidence"],
                  [[esc(a["area"]) + f'<span class="sub">{esc(a["scope"])}</span>', esc(a["what_to_expect"]), refs(a["evidence_ids"])] for a in mine if a["verdict"] == v],
                  f"{t} {source_line(m)}. The model and date beside each source are those of the test."))
        for v, h, t in (("Strong", "Stronger than you might expect", "Notably strong areas."), ("Weak", "Weaker than it sounds", "Notably weak areas.")))


write(OUT / "areas.md", area_table(first))
short = "".join(
    f'<div><h3>{h}</h3><ul>' + "".join(f'<li>{esc(a["area"])}</li>' for a in areas if a["model_id"] == first["model_id"] and a["verdict"] == v) + "</ul></div>"
    for v, h in (("Strong", "Notably strong"), ("Weak", "Notably weak")))
write(OUT / "areas_short.md", raw(f'<div class="pair">{short}</div>'))

write(OUT / "evidence.md", raw(table(
    ["Test", "Model tested", "Result", "Published", "Run by"],
    [[f'<a href="{esc(e["url"])}">{esc(e["benchmark"])}</a><span class="sub">{esc(e["measures"])}</span>', esc(e["model_tested"]),
      esc(e["result"]) + (f'<span class="sub">{esc(e["note"])}</span>' if e["note"] else ""), esc(e["published"]), esc(e["run_by"])] for e in evidence],
    "Published tests used in the ratings. Each row names the model that was tested, which is often older than the model being rated.")))
write(OUT / "models.md", raw(table(
    ["Model", "Made by", "Assessed", "Prompt"],
    [[f'<a href="models/{m["model_id"]}.html">{esc(m["name"])}</a>', esc(m["maker"]), nice_date(m["assessed_on"]), esc(m["prompt_version"])] for m in models],
    "Models assessed so far.")))
prompt = (ROOT / "assets/self-assessment-prompt.txt").read_text(encoding="utf-8").strip()
write(OUT / "prompt.md", f"````{{.markdown .prompt}}\n{prompt}\n````\n")
write(OUT / "grades.md", "".join(f"- **{k}**: {v}\n" for k, v in GRADES.items()))

# One page per model -----------------------------------------------------------
for m in models:
    mine = by_model[m["model_id"]]
    n = {k: sum(r["adjusted_rating"] == k for r in mine.values()) for k in LEVELS}
    changed = [i for i in role_ids if mine[i]["self_rating"] != mine[i]["adjusted_rating"]]
    names = {r["role_id"]: r["role"] for r in roles}
    parts = [f"""---
title: "{m['name']}: capability report"
description: "How closely to check {m['name']} on 30 kinds of work, from data science and software to hydrology, climate adaptation and policy."
date: "{m['assessed_on']}"
page-layout: full
---

<!-- Built by scripts/build.py. Edit the files in data/ instead. -->

::: {{.assessed}}
Model: **{m['name']}** (`{m['api_name']}`), made by {m['maker']}. Assessed {nice_date(m['assessed_on'])} with prompt {m['prompt_version']}. Rated by: {m['assessed_by']}.
:::

## Summary

"""]
    summary = DATA / "summaries" / f"{m['model_id']}.md"
    if summary.exists():
        parts.append(summary.read_text(encoding="utf-8").strip() + "\n\n")
    parts.append(raw(table(["How to use it", "Roles"], [
        [f"{LEVELS[k]} ({n[k]})<span class='sub'>{MEANING[k]}</span>", esc("; ".join(names[i] for i in role_ids if mine[i]["adjusted_rating"] == k))]
        for k in (4, 3, 2, 1) if n[k]], f"Roles by adjusted rating. {source_line(m)}.")))
    parts.append(f"\n## Ratings in detail\n\nLevels run from 4 (delegate) to 1 (do not rely). {m['note']} The model and date beside each source are those of the test.\n\n")
    for group in groups:
        rows = []
        for r in (r for r in roles if r["group"] == group):
            x = mine[r["role_id"]]
            move = str(x["adjusted_rating"]) if x["self_rating"] == x["adjusted_rating"] else f'<strong>{x["adjusted_rating"]}</strong>'
            rows.append([esc(r["role"]), str(x["self_rating"]), move, esc(x["best_at"]), esc(x["check_for"]),
                         f'<b>{x["evidence_grade"]}</b> ' + (refs(x["evidence_ids"]) or "No published test found")])
        parts.append(f"### {group}\n\n" + raw(table(["Role", "Self", "Adjusted", "Best at", "Check for", "Evidence"], rows, f"{esc(group)}. Ratings: {source_line(m)}.")) + "\n")
    parts.append("## Ratings the evidence changed\n\n" + (raw(table(
        ["Role", "Self", "Adjusted", "Why"],
        [[esc(names[i]), str(mine[i]["self_rating"]), str(mine[i]["adjusted_rating"]), esc(mine[i]["reason_for_change"])] for i in changed],
        f"Changes from self-rating to adjusted rating. {source_line(m)}.")) if changed else "None.\n"))
    write(MODELS / f"{m['model_id']}.qmd", "".join(parts))
print(f"Built {len(models)} model page(s), {len(ratings)} ratings and {len(evidence)} evidence rows")
