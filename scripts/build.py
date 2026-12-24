"""Build the tables and pages from data/*.csv. Quarto runs this before each render.

Uses only the Python standard library. It stops with a clear message if the
data does not fit together, so a half-added model never reaches the site.
"""
import csv
import html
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
areas, duels, progress = read("other_areas.csv"), read("head_to_head.csv"), read("progress.csv")
repeats = read("repeat_runs.csv")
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
for m in model_ids:
    check((DATA / "answers" / f"{m}.txt").exists(), f"data/answers/{m}.txt is missing: save the model's unedited answer there")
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
    setting = f', {esc(m["setting"])}' if m["setting"] else ""
    return f'{esc(m["name"])} (<code>{esc(m["api_name"])}</code>){setting}, {nice_date(m["assessed_on"])}'


# Landing page -----------------------------------------------------------------
first = models[0]


def trace(level, own, prev):
    """Draw one row of a model's line: the level, any step, and any self-rating that differed."""
    x = lambda v: (v - 0.5) * 25
    parts = [f'<i class="fill" style="width:{x(level)}%"></i>',
             f'<i class="run" style="left:{x(level)}%"></i>']
    if prev and prev != level:
        parts.append(f'<i class="step" style="left:{x(min(prev, level))}%;width:{abs(prev - level) * 25}%"></i>')
    if own != level:
        parts.append(f'<i class="shift" style="left:{x(min(own, level))}%;width:{abs(own - level) * 25}%"></i>'
                     f'<i class="own" style="left:{x(own)}%"></i>')
    return "".join(parts)


body, prev = [], {m: None for m in model_ids}
for g, group in enumerate(groups):
    # The heading row carries each line through, so that it stays unbroken.
    through = "".join(
        f'<td class="track" data-m="{m}"><span class="plot" aria-hidden="true">{trace(prev[m], prev[m], prev[m]) if prev[m] else ""}</span></td>'
        f'<td class="grade" data-m="{m}"></td>' for m in model_ids)
    body.append(f'<tbody class="stratum s{g % 4}"><tr class="group"><th scope="rowgroup">{esc(group)}</th>{through}<td class="check"></td></tr>')
    for r in (r for r in roles if r["group"] == group):
        cells, checks = "", ""
        for m in model_ids:
            x = by_model[m][r["role_id"]]
            level = x["adjusted_rating"]
            cells += (f'<td class="track" data-m="{m}" data-level="{level}"><span class="visually-hidden">{LEVELS[level]}</span>'
                      f'<span class="plot" aria-hidden="true">{trace(level, x["self_rating"], prev[m])}</span></td>'
                      f'<td class="grade" data-m="{m}">{x["evidence_grade"]}</td>')
            checks += f'<span data-m="{m}">{esc(x["check_for"])}</span>'
            prev[m] = level
        body.append(f'<tr class="role"><th scope="row">{esc(r["role"]).replace("/", "/<wbr>")}</th>{cells}<td class="check">{checks}</td></tr>')
    body.append("</tbody>")

shown = "".join(f'<label><input type="checkbox" value="{m["model_id"]}" checked> {esc(m["name"])}</label>' for m in models)


def tally(n):
    return "".join(
        f'<span data-m="{m["model_id"]}"><b>{sum(r["adjusted_rating"] == n for r in by_model[m["model_id"]].values())}</b> {esc(m["name"].removeprefix("Claude "))}</span>'
        for m in models)


buttons = "".join(
    f'<button type="button" data-level="{n}" aria-pressed="false"><b class="name">{LEVELS[n]}</b><span class="means">{MEANING[n]}</span><span class="tally">{tally(n)}</span></button>'
    for n in (4, 3, 2, 1))
scale = "".join(f"<span>{LEVELS[n]}</span>" for n in (1, 2, 3, 4))
heads = "".join(
    f'<th scope="col" data-m="{m["model_id"]}"><a href="models/{m["model_id"]}.html">{esc(m["name"])}</a><span class="when">{esc(m["setting"].capitalize()) + "<br>" if m["setting"] else ""}{nice_date(m["assessed_on"])}</span>'
    f'<span class="scale" aria-hidden="true">{scale}</span></th><th scope="col" class="grade" data-m="{m["model_id"]}"><abbr title="Evidence grade, A to D">Evid.</abbr></th>'
    for m in models)
compare = '<button type="button" id="differences" aria-pressed="false">Highlight differences</button>' if len(models) > 1 else ""

log = f"""<section class="log" aria-labelledby="log-title">
<h2 id="log-title" class="visually-hidden">Ratings for {len(roles)} kinds of work</h2>
<div class="controls"><fieldset><legend>Models shown</legend>{shown}</fieldset>{compare}</div>
<div class="filters" role="group" aria-label="Highlight one level">{buttons}</div>
<div class="scroller"><table class="borehole"><caption class="visually-hidden">Adjusted rating and evidence grade for each kind of work and model</caption>
<thead><tr><th scope="col">Kind of work</th>{heads}<th scope="col" class="check">What to check for</th></tr></thead>
{''.join(body)}</table></div>
<p class="key"><span class="k-run"></span> Rating after checking the evidence <span class="k-own"></span> The model's own rating, where it differed</p>
<p class="key">Evidence runs from A, tested on matching work, to D, nothing found. <a href="method.html#evidence-grades">How grades work</a>. <span class="hint">Show one model to see what to check for in each role.</span></p>
</section>"""
write(OUT / "log.md", raw(log))

# Where the models differ
rows = []
for r in roles:
    xs = [by_model[m][r["role_id"]] for m in model_ids]
    if len({x["adjusted_rating"] for x in xs}) > 1:
        direct = [m["name"] for m, x in zip(models, xs) if x["evidence_grade"] == "A"]
        rows.append([esc(r["role"]), *[LEVELS[x["adjusted_rating"]] for x in xs],
                     "All of them" if len(direct) == len(models) else esc(", ".join(direct)) or "None"])
write(OUT / "differences.md", raw(table(
    ["Role", *[esc(m["name"]) for m in models], "Tested directly"], rows,
    "Roles where the adjusted ratings differ. Where a model was not tested directly, its rating rests largely on its own opinion.")) if rows else "No ratings differ yet.\n")

write(OUT / "coverage.md", raw(table(
    ["Model", *GRADES],
    [[esc(m["name"]), *[str(sum(x["evidence_grade"] == g for x in by_model[m["model_id"]].values())) for g in GRADES]] for m in models],
    f"Number of roles, out of {len(roles)}, with each evidence grade.", " narrow")))



def score_table(scores, caption):
    """One row per test and tester, with a bar for each model that took it."""
    rows = []
    for b, by in dict.fromkeys((d["benchmark"], d["run_by"]) for d in scores):
        ds = [d for d in scores if (d["benchmark"], d["run_by"]) == (b, by)]
        best = max(float(d["score"]) for d in ds)
        bars = "".join(
            f'<span class="bar{" top" if float(d["score"]) == best else ""}"><span>{esc(d["model"])}</span>'
            f'<span class="rail"><i style="width:{float(d["score"])}%"></i></span><b>{d["score"]}%</b></span>' for d in ds)
        links = list(dict.fromkeys(d["url"] for d in ds))
        source = (f'<a href="{esc(links[0])}">{esc(by)}</a>' if len(links) == 1 else
                  f'{esc(by)}: ' + ", ".join(f'<a href="{esc(d["url"])}">{esc(d["model"].removeprefix("Claude "))}</a>' for d in ds))
        rows.append([f'{esc(ds[0]["measures"])}<span class="sub">{esc(b)}</span>', bars, f'{source}, {esc(ds[0]["published"])}'])
    return table(["Test", "Score", "Run by"], rows, caption)


write(OUT / "head_to_head.md", raw(score_table(duels, "Published tests taken by both Claude Opus 5.6 and Claude Sonnet 5.6 under the same set-up.")))

# The same model asked twice: roles where either rating moved
rows = []
for r in repeats:
    where = f"repeat_runs.csv, {r['model_id']}, role {r['role_id']}"
    check(r["model_id"] in by_model and r["role_id"] in role_ids, f"{where}: unknown model or role")
    now = by_model[r["model_id"]][r["role_id"]]
    pair = lambda k: (int(r[k]), now[k])
    if len(set(pair("self_rating"))) > 1 or len(set(pair("adjusted_rating"))) > 1:
        show = lambda k: " then ".join(str(v) for v in dict.fromkeys(pair(k)))
        rows.append([esc(next(x["role"] for x in roles if x["role_id"] == r["role_id"])), show("self_rating"), show("adjusted_rating")])
write(OUT / "repeat.md", raw(table(["Role", "Self-rating", "Adjusted rating"], rows,
    "Claude Opus 4.6, medium effort, asked twice on 24 December 2026. Only roles where a rating moved are shown.", " narrow")))

# A year of change: published scores only, so it can include models that have not rated themselves
INDEX = "Epoch Capabilities Index"
line = sorted((d for d in progress if d["benchmark"] == INDEX), key=lambda d: d["released"])
check(line, f"progress.csv has no rows for {INDEX}")
days = [date.fromisoformat(d["released"]).toordinal() for d in line]
low, high = 145, 180
check(all(low < float(d["score"]) < high for d in line), f"progress.csv: an index score is outside the chart, {low} to {high}")
px = lambda d: (date.fromisoformat(d["released"]).toordinal() - days[0]) / (days[-1] - days[0]) * 100
py = lambda v: (high - float(v)) / (high - low) * 100
opus = [d for d in line if "Opus" in d["model"]]
dots = ""
for d in line:
    main = d in opus
    ends = d in (opus[0], opus[-1]) or not main
    name = d["model"].removeprefix("Claude ") if ends else d["model"].removeprefix("Claude Opus ")
    label = f'{esc(name)}<b>{d["score"]}</b>' if ends else esc(name)
    kind = "" if main else " other"
    kind += " first" if d is opus[0] else " last" if d is opus[-1] else ""
    dots += (f'<span class="dot{kind}" style="left:{px(d):.2f}%;top:{py(d["score"]):.2f}%" title="{esc(d["model"])}: {d["score"]}, released {nice_date(d["released"])}">'
             f'<span>{label}</span></span>')
grid = "".join(f'<span class="tick" style="top:{py(v):.2f}%">{v}</span>' for v in (150, 160, 170))
path = " ".join(f'{px(d):.2f},{py(d["score"]):.2f}' for d in opus)
chart = f"""<figure class="year"><figcaption>{INDEX}, by release date. It combines many tests into one score. Each point on the line is a Claude Opus model.</figcaption>
<div class="chart" aria-hidden="true">{grid}<div class="area"><svg viewBox="0 0 100 100" preserveAspectRatio="none"><polyline points="{path}"/></svg>{dots}</div></div>
<div class="dates" aria-hidden="true"><span>{date.fromisoformat(line[0]["released"]):%b %Y}</span><span>{date.fromisoformat(line[-1]["released"]):%b %Y}</span></div>
<details><summary>All scores and sources</summary>{table(["Model", "Released", "Score"], [[f'<a href="{esc(d["url"])}">{esc(d["model"])}</a>', nice_date(d["released"]), d["score"]] for d in line], f"{INDEX}, run by {esc(line[0]['run_by'])}, read {esc(line[0]['published'])}.", " narrow")}</details></figure>"""
write(OUT / "year.md", raw(chart))
write(OUT / "year_tests.md", raw(score_table([d for d in progress if d["benchmark"] != INDEX],
    "Tests that both Claude Opus 4.5 and Claude Opus 5.6 took. Claude Opus 4.6 and Claude Sonnet 5.6 are shown where they have a score. Epoch does not state the reasoning settings on these pages. Vals AI ran Opus 4.5 without extended thinking.")))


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
    ["Model", "Made by", "Assessed", "Prompt", "Set-up"],
    [[f'<a href="models/{m["model_id"]}.html">{esc(m["name"])}</a>', esc(m["maker"]), nice_date(m["assessed_on"]), esc(m["prompt_version"]),
      esc(". ".join(x for x in (m["setting"].capitalize(), m["conditions"]) if x)) or "Web search off. Effort not recorded"] for m in models],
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
Model: **{m['name']}** (`{m['api_name']}`){', ' + m['setting'] if m['setting'] else ''}, made by {m['maker']}. Assessed {nice_date(m['assessed_on'])} with prompt {m['prompt_version']}. {m['assessed_by']}. {m['conditions'] + '. ' if m['conditions'] else ''}[Read its original answer](../data/answers/{m['model_id']}.txt).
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
