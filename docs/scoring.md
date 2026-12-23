# Scoring, coverage and gating

## Module statuses

| Status | Meaning | Module score | Counts in overall score |
| --- | --- | --- | --- |
| `completed` | All planned checks for the module ran | 0–100 | Yes |
| `partial` | Some checks ran, others reported `NOT_RUN` with a reason | 0–100, labelled partial coverage | **No** |
| `not_run` | No check could run (missing tool, disabled by flag, unreachable main page) | `null` | **No** |

Rules for honesty:

- A module that did not run never receives a score and never adds points.
- A partial module score reflects only checks that ran, is clearly labelled, and is excluded from the overall score.
- `info` findings never reduce a score.
- A module with no findings is not automatically "perfect"; its score reflects the checks that actually ran.

## Per-module score

```
module_score = clamp(0, 100 - sum(penalty(rule) for each unique failing rule), 100)
```

The worst severity of a rule is used once per module, regardless of how many URLs are affected. `affected_count` reports the number of affected items.

| Severity | Penalty |
| --- | --- |
| critical | 30 |
| high | 18 |
| medium | 9 |
| low | 4 |
| info | 0 |

Example: one `high` rule (18) and one `low` rule (4) produce `100 - 22 = 78`.

Exception: the Performance module uses the Lighthouse performance category score directly (0–100; the median of successful runs when `--lighthouse-runs` is greater than 1), and its metric rules add evidence and severity context without subtracting again. LCP, CLS, TBT and page weight also use run medians. If some requested runs fail, the module is `partial` and excluded from the overall score.

## Overall score

Weights:

| Module | Weight |
| --- | --- |
| Technical SEO | 0.20 |
| AI Search Readiness | 0.18 |
| Structured Data | 0.10 |
| Social / Meta | 0.12 |
| Accessibility | 0.14 |
| Performance | 0.16 |
| Basic Security | 0.10 |

```text
overall_score = round( sum(module_score * weight for completed modules) / sum(weight for completed modules) )
coverage_%    = round(100 * completed_modules / total_modules)
```

- If no module is completed, `overall.score` is `null` and the grade is `NOT RATED`.
- If any module is `partial` or `not_run`, `overall.is_partial` is `true` and `overall.note` says the score covers only completed modules.
- `scored_modules`, `partial_modules` and `not_run_modules` are listed explicitly in JSON and in the HTML report.

Grades: A ≥ 90, B ≥ 80, C ≥ 70, D ≥ 60, F < 60.

## Baseline comparison and gates

`--compare baseline.json` adds:

- `new_findings`: rules present now and absent in the baseline.
- `resolved_findings`: rules present in the baseline and absent now.
- `worsened_findings` / `improved_findings`: same rule, worse/better severity.
- `score_delta`: current overall score minus baseline overall score (or `null` if either is unrated).

`--fail-on LEVEL` returns exit code `2` when either:

1. Any current finding has severity at or above `LEVEL`, or
2. Any new or worsened finding has severity at or above `LEVEL`.

Severity order: `critical` > `high` > `medium` > `low` > `info`.

This means a baseline does not hide existing problems: to block only regressions, use a baseline whose existing findings are already accepted, or use a threshold above them. The report always shows both current findings and the comparison.

## Determinism and limits

- Static checks are deterministic for the same HTML and headers.
- Live bot probes, network reachability and Lighthouse lab results can vary between runs. By default Performance uses one Lighthouse run and its notes say that lab scores vary with network and host load. Use `--lighthouse-runs 3` or `5` for a median; the report lists the individual scores and the number of successful runs.
- Reports store `generated_at`, tool version, schema version, page URLs, response status, byte size and a SHA-256 of each page body for reproducibility.
- `schema_version` is `1.0`. Breaking JSON shape changes require a schema version bump.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | Audit completed and gate passed (or no gate requested) |
| 1 | Invalid input, rejected URL, unreachable target, invalid baseline or write error |
| 2 | Gate failed (`--fail-on`) or regression at/above threshold |
