# LLM assistant capabilities

How closely should you check an LLM's work? This site rates LLMs on 30 kinds of work, from R and Python to hydrology, climate adaptation and policy, and shows the evidence behind each rating.

Site: <https://kitmacleod.github.io/llm-assistant-capabilities/>

## Preview

Install [Quarto](https://quarto.org/docs/get-started/) and Python 3.9 or later, then run:

```sh
quarto preview
```

No Python packages are needed. Before each render, `scripts/build.py` checks the data and rebuilds `_generated/` and `models/`. Commit those folders with your data changes, because Quarto needs them to exist when it starts.

## Data

| File | Holds |
| --- | --- |
| `data/roles.csv` | The 30 kinds of work |
| `data/models.csv` | Each model assessed, with its exact name and date |
| `data/ratings.csv` | Self-rating, adjusted rating and evidence grade for each model and role |
| `data/evidence.csv` | Published tests: model tested, result, date, who ran it and link |
| `data/other_areas.csv` | Strong and weak areas beyond the 30 roles |
| `data/head_to_head.csv` | Tests taken by more than one model |
| `data/progress.csv` | Scores over the past year, including models that have not rated themselves |
| `data/repeat_runs.csv` | Ratings from an earlier run of the same model, to show how much they vary |
| `data/summaries/` | A short summary for each model, and one comparing them |
| `data/answers/` | Each model's unedited answer to the prompt |

To add a model, follow [the steps on the Method page](method.qmd#add-a-model).

## Publishing

A push to `main` renders the site and publishes it. This needs one setting: under **Settings > Pages**, set the source to **GitHub Actions**.

## Licence

Text and data are licensed under [CC BY 4.0](LICENSE). The Commissioner typeface is under the [SIL Open Font License](assets/fonts/OFL.txt).
