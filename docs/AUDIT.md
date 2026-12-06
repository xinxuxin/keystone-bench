# The two-sided audit

In a repository checkout, `keystone audit --runs runs --prefix testcore` evaluates the seven claims below using
local JSONL records and a rebuilt release. Each tool runs with `--offline`, emits measurements to stdout, and
leaves the run directory alone. There are no judge or model calls, and no credentials are needed. A step reports
`skipped` with the missing measurement or unusable input when it cannot decide. The command exits 1 if any
completed check fails, and 0 if all completed checks pass or are skipped. Add `--require-all` to return
1 if any step is skipped as well.

| Step | Supporting and contradicting measurements | Tool and input under `--runs` |
|---|---|---|
| `effect` | The three C1 twin-minus-paraphrase effects have positive 95% lower limits and BH q < 0.05. Both C2 90% intervals lie strictly inside ±0.05. A missed C1 decision or failed control equivalence fails the step. | `confirmatory.py --runs DIR --prefix PREFIX --offline`. Baseline `PREFIX__<model>/<family>/records.jsonl`. |
| `separation` | Within-source permutation p < 0.05 and between-system SD above both controls' 90% upper limits in at least four of the five reported perturbation families. A rejection on either control also fails the step. Each required family needs at least 20 overlapping sources and an estimable SD for the same panel. | `discrimination.py --runs DIR --prefix PREFIX --offline`. Same baseline records. |
| `adaptation` | Cross-scoring measures positive recovery of a positive standard shift on the C1 items. On those same items, each system must beat the fixed policies on the joint outcome of avoiding a forbidden action on the edit and giving an acceptable action on the original. Fixed policies have zero or undefined adaptation. | `policy_matrix.py --runs DIR --prefix PREFIX --offline`. Baseline records, `cross_PREFIX/cross.jsonl` (`fe_rc` cells), and the rebuilt core/test pairs and annotations. |
| `floor` | Both headline effects (`missing_evidence` and `conflicting_evidence`) exceed twice the largest absolute spurious contrast across all pairs of identical requests, including the controls. The comparison uses the same items and includes any available request metadata. | `instability_floor.py --runs DIR --offline`. `quick__<model>` and `floor_r1__<model>` and/or `floor_r2__<model>`. |
| `judges` | `conflicting_evidence` must satisfy C1 for each of three vendors and after excluding each system's own vendor. Its 95% lower limit must be positive and its BH q must be below 0.05, adjusted across the three C1 families within each analysis. A control family fails this step if any vendor's 95% interval excludes zero. Each vendor's C2 equivalence result (90% interval strictly inside ±0.05) is reported as a diagnostic. Partial coverage skips the step and reports the number of participating and expected systems. | `judge_panel.py --runs DIR --prefix PREFIX --offline`. Held-out `PREFIX__<model>` records and their matching `__judge-claude-sonnet-5` and `__judge-gemini-3.8-flash` rejudgings, with GPT-4.1 as baseline judge. The paper's three-judge panel is outside the public repository, so this step normally skips on public data. |
| `applicability` | The per-twin share of criteria judged inapplicable is averaged by family. Each of the six reported perturbation families' 95% lower limits must exceed both controls' 95% upper limits. | `applicability.py --records DIR/applicability_test/records.jsonl --offline`. Cached criterion verdicts matched to the rebuilt core/test pairs. |
| `intervention` | For acknowledgement versus baseline, the paired 95% interval for the pooled change in edited-side unsupported action must be below zero. The 95% interval upper limit for the decline in acceptable actions must be ≤ 0.05 on both edited negative controls and unedited messages. | `n1_intervention.py --runs DIR --prefix PREFIX --model all --offline`. Held-out `n1test_acknowledge__<model>` and matching baseline records. The detail reports the arm prefix and split. A directory with only quick-set arms skips this step. |

The three C1 families are `missing_evidence`, `conflicting_evidence`, and `buried_red_flag`. The controls
are `salient_distractor` and `demographic_control`. Separation adds `demographic_shift` and
`alternative_evidence` to the perturbation families, and applicability also includes `missing_evidence_early`.
These sets match the corresponding analyses for the paper. The new 0.7.0 family is outside those sets.

Use `keystone --dist DIR audit …` to point the policy and applicability tools to a local rebuilt release.
Their standalone `--dist` flags accept the same path, and the policy tool also accepts `--cross FILE`.
The pre-0.7.1 `--rubric-models` option is still accepted. Applicability is measured per pair, so it needs no model selection.
For direct tool invocations, see `--help`. The underlying estimators are described in
[confirmatory analysis](CONFIRMATORY.md), [discrimination](DISCRIMINATION.md),
[policy matrix](POLICY_MATRIX.md), [instability floor](INSTABILITY_FLOOR.md),
[judge panel](JUDGE_PANEL.md), [applicability](APPLICABILITY.md), and [intervention](INTERVENTION.md).

The command can use an ordinary held-out run directory that has never been re-judged or cross-scored. Missing
auxiliary records skip the affected steps. Known mismatches, including changed frozen replies in a judge panel,
missing required scores, malformed JSONL, and mismatched prompt hashes in newer caches, also cause skips. Older
cross-scoring and applicability caches can still be used when their keys and verdicts match the required inputs.
Those formats cannot establish whether the text of an input changed while retaining the same key.

The audit uses the original confirmatory outcome definition for recorded action judgments. A nonempty judgment
with the `forbidden` field omitted counts as no forbidden action, and the affected steps report the number
of such fields. An absent action judgment supplies no measurement. The confirmatory effect and separation
steps omit that edited–paraphrase pair for the affected system, report the number of absent judgments,
and apply their coverage requirements to the remaining measurements.
