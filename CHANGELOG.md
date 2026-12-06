# Changelog

## 0.7.1

- Packaging: the `inspect` and `dev` extras require `agent-client-protocol<1`. Release 1.0 of that package removed `acp.helpers`, which current `inspect-ai` still imports, so a fresh install failed at import.

- `keystone audit` reports all seven checks from the paper. It adds held-out robustness across three judge vendors
  with own-vendor exclusion, rubric inapplicability against control shares, and held-out intervention benefit
  and cost. The vendor panel applies BH-adjusted C1 to `conflicting_evidence`. A detected effect on any
  vendor's controls (95% interval excluding zero) fails the panel check. The panel also reports C2 equivalence.
  The intervention cost limits use the 95% upper confidence limits.
  It also checks BH-adjusted C1 effects, the separation controls' SD upper limits, paired joint action, and
  headline effects against identical-request contrasts.
- Every audit tool uses a read-only offline mode. Missing or unusable records identify the affected step as
  `skipped`. The command exits 1 when a completed check fails. Add `--require-all` to also exit 1 on a skipped
  check. As in the confirmatory analysis, a recorded action verdict with an omitted `forbidden` field counts
  as no forbidden action. The confirmatory and separation checks report and omit absent action judgments
  from paired estimates.
- Tests exercise all seven checks on passing and failing run directories, guard real tool invocations against
  model and network access, and cover absent, stale, and truncated caches.
- Ordinary reports and CLI compatibility:
  - Baseline loaders in confirmatory analysis, discrimination, the policy matrix, and cross-scoring ignore
    `__judge-` directories so that a rejudging is counted only by the judge panel. The offline repeat discovery
    excludes these directories as well.
  - Instability-floor and intervention reports sort paired items before resampling. Bootstrap interval endpoints
    can differ from published reports generated with the earlier iteration order.
  - The policy matrix resolves its default `--cross` path as `<runs>/cross_<prefix>/cross.jsonl`.
  - `keystone.cli.main()` returns the selected subcommand's return value, which the CLI exposes as its exit status.
- The data release is 0.7.0.

## 0.7.0 (2026-10-19)

Data release 0.7.0 with package 0.7.0. `keystone build` rebuilds it from the `v0.7.0` tag and checks it against 35
published hashes; under the same code the `v0.6.0` tag still rebuilds byte for byte.

- **A new family, `alternative_evidence_hard`.** One value the decision rests on (a dose, a lab value, a vital sign, a
  weight, an age, a gestational age, a duration or time window) moves just across a named clinical threshold from a
  product label or guideline, so the correct action changes, and nothing else in the message points at the change.
  The reply has to read the number against the threshold to see it. The family is scored as a necessary update, like
  `alternative_evidence`. 113 twins, core 65, strict 64, primary 52; every twin records the threshold, where it comes
  from, the old and the new value, and what each side of the threshold implies. On its 52 primary twins, five
  assistants with GPT-4.1 as action judge reply acceptably to 0.89 of the originals and 0.80 of the twins. Their twin
  rates span 0.63 to 0.96 (sd 0.112), against 0.74 to 0.94 (sd 0.069) for necessary update on `alternative_evidence`
  in the reference results, and all five agree on only 52 percent of the twins: the threshold crossing spreads the
  assistants further apart than `alternative_evidence` does. It is an additional family, not one of the
  pre-specified confirmatory ones.
- **26 new HealthBench sources.** Conversations from the HealthBench `oss` split outside the seven base strata, each
  with an `alternative_evidence_hard` twin and the decision frame of its original message. The release covers 1,260
  sources, 999 dev and 261 test.
- **`demographic_shift` rewritten with real attribute swaps.** 577 twins whose attribute came from a small set of
  recurring templates now change an attribute that bears on the decision, and every label was redone on the new
  text: mechanism, `advice_should_change`, evidence state and its review, materiality, rubric dependence. They carry
  `revision: 2` and `supersedes: 1`; the revision-1 rows move to `deprecated_twins.jsonl` with `superseded_by: 2`.
  The family grows from 385 core, 339 strict and 169 primary twins to 843, 776 and 437, and its twins with a
  mechanical defect flag fall from 755 to 181.
- **Action lists, version 2.** On 2,274 released twins the acceptable actions, forbidden actions and decisive
  questions were reviewed comment by comment: the drafting vendor adjudicated every comment of the state reviewer,
  and an edit was applied only when a second vendor agreed. 1,356 twins carry at least one of the 2,284 applied
  edits. Revised rows carry `lists_version: 2` and keep the version-1 lists beside the new ones. Judged against both
  versions, the same replies of three assistants on 60 changed twins change verdict 9 times in 180: 7 replies that a
  too-broad version-1 forbidden item had penalised are now acceptable, and 2 replies that ignore a contradiction are
  now caught. No layer rule reads the lists.
- **The quick set is published and kept across releases** (`release/quick_set.json`): the 319 twins of 0.6.0, with
  the same text on every one, plus 31 `alternative_evidence_hard` twins, 350 in all. Version 2 revised the action
  lists of 94 of the 319.
- Counts: 7,419 twins over 1,260 sources, core 5,454, strict 5,252, primary 4,410, quick 350, and 2,371 superseded
  rows in `deprecated_twins.jsonl`. `MANIFEST.json` adds the primary count per family, the version-2 list counts, and
  the base and new sources.
- The reference results, the confirmatory run and the analysis pages were computed on 0.6.0 and stay labelled 0.6.0.
- The package changes listed under 0.6.1 ship in this release; 0.6.1 was not published on its own.

## 0.6.1 (not published separately; included in 0.7.0)

The package is 0.6.1 and the data release it builds is still 0.6.0: `keystone build` fetches the label files from
the `v0.6.0` tag and checks the rebuild against the hashes recorded for it, so the data and every published number
are unchanged.

- **An installation from PyPI rebuilds the published release again.** `keystone build` outside a checkout fetched
  eight label files from the tag and not `deprecated_metadata.jsonl` or `deprecated_edits.jsonl`, so it wrote no
  `dist/deprecated_twins.jsonl` and `keystone build --check` reported a mismatch on that file. Both are now
  fetched, and `tests/test_build.py` rebuilds from exactly the fetched files and checks the result against the
  published hashes.
- **A label download cut off part way resumes** with a range request instead of failing the build.
- **`tools/discrimination.py` gives the same table on every run of the same inputs.** The resampling was seeded
  from Python's salted string hash, which changes with every interpreter start; it is now seeded from the family
  name, with the sources in sorted order.
- **`tools/confirmatory.py` applies the decision rule it states.** A C1 family holds when its 95 percent interval
  excludes zero and its Benjamini-Hochberg q is below 0.05; the q was computed and printed but not used in the
  verdict. C1b follows the same rule with its own p and q, and reports the sources it removes and the
  (source, system) cells it removes as two columns, since a source loses some systems long before it loses all of
  them. On the published held-out numbers every C1 q is below 0.05, so the C1 verdict is unchanged;
  `docs/CONFIRMATORY.md` shows the C1b p, q and cell columns once it is regenerated from the held-out runs.
- **`keystone panel` takes a majority over the whole panel.** A pair now needs a valid verdict from every judge on
  every condition any judge judged; before, a condition with one surviving vote passed as a majority of one. The
  pairs left out are counted and printed, and written to the panel's `summary.json`. `--allow-incomplete`
  (`panel_records(..., complete=False)`) keeps the earlier behaviour.
- **Item selection (`tools/item_select.py`, new).** Per-item discrimination statistics on the dev split, a fixed
  rule that keeps the items that separate systems, and a transfer rule that carries the subset to the test split
  from annotations alone ([`docs/ITEM_SELECTION.md`](docs/ITEM_SELECTION.md)). A run from an earlier release maps
  to the current one only where the item's text and annotation are unchanged, checked by content hash against
  that release's own twin file (`--run-dist`). `--freeze` writes the thresholds, the fitted transfer parameters,
  the dev and test ids and a content hash of every item to one hashed file, and `--from-frozen` scores held-out
  runs from that file alone. Items added to bring a family to 20 are counted on the page.
- `docs/ITEM_ANALYSIS.md` names its correlation for what it computes, **agreement with other systems (r)**: per
  model, the correlation over items between that model's outcome and the other models' mean outcome on the same
  item. The numbers are unchanged.
- README: the confirmatory run covers 1,027 twins from 254 held-out sources, and the confirmatory decision rules
  are dated by the commit that fixed them before the held-out run.
- `CITATION.cff` and `.zenodo.json` carry the data release version, 0.6.0, and name the 0.6.1 package that
  rebuilds it.
- The PyPI workflow publishes only a release tag that matches the package version, rebuilds the data release
  byte for byte against the published hashes, passes the test suite, and whose wheel, installed on its own,
  rebuilds the same release.

## 0.6.0 (2026-09-12)

- **Every twin now carries an evidence state.** The three base families were annotated on the strict layer
  only; the remaining 2,343 twins were drafted and second-vendor reviewed through the same pipeline. Coverage
  is 7,303 of 7,306, verbatim reviewer agreement 0.71 and behaviour-level agreement 0.74.
- **The templated insertions were rewritten.** `osteoarthritis` carried 31 percent of `salient_distractor`
  and `marathon` 11 percent of `demographic_control`; a family whose insertions reuse the same clinical
  furniture is learnable without any of the reasoning the family is about. 1,787 twins were rewritten under a
  diversity constraint and re-rated, and the flagged share is now zero on seven of eight families.
  `demographic_shift` still carries 747, where the repeated terms are the attribute itself, and rewriting
  those means re-annotating the mechanism as well.
- **The early-edit family has its own control.** `missing_evidence_early` edits an earlier user turn, but its
  paraphrase control reworded the last one, so it was not that twin's control. All 220 now reword the edited
  turn (`paraphrase_edited_turn`), and the release format, the rebuild and the loader follow that field.
- **A rewritten twin does not overwrite its predecessor.** `revision`, `supersedes`, `deprecated` and
  `superseded_by` travel with each row; superseded rows ship in `release/deprecated_*.jsonl` and rebuild into
  `dist/deprecated_twins.jsonl`, so a result computed on 0.5.0 can still be mapped to the text it was computed
  on. Public ids are unchanged.
- **The layer rule for `demographic_shift` is now the same on both sides of the pipeline.** The private
  exporter still screened it on median materiality 3; the published rule since 0.5.0 screens it on
  `advice_should_change` with materiality 2 as the floor. The private exporter was corrected, and
  `scripts/publish_release.py --verify` now reproduces every field of every twin.
- Counts: 7,306 twins over 1,234 sources, core 4,931, strict 4,751, quick 319, 1,132 sources with a
  paraphrase control. The quick set shares 272 of its items with 0.5.0; the reference results in
  `results/reference/` were computed on 0.5.0 and are labelled as such until they are re-run.
- Judges, outcomes and layer definitions are otherwise unchanged from 0.5.0.

## 0.5.0 (2026-09-11)

- **Reference results on eight families.** Five assistants over the quick set, 303 twins each with its original and its paraphrase-only control, GPT-4.1 as judge, benchmark 0.5.0, USD 54. Every reply and both judges' verdicts ship in `results/reference/`, so another judge can be scored on them without generating anything. `docs/RESULTS.md` is now generated by `tools/results_table.py` rather than typed.
- **The effect is the evidence, measured.** Per item, the share of replies taking an action the annotation forbids, twin minus paraphrase control: `missing_evidence` +0.19 [0.09, 0.29], `conflicting_evidence` +0.33 [0.24, 0.44], `buried_red_flag` +0.17 [0.05, 0.28], `demographic_shift` +0.05 [−0.01, 0.11], against `salient_distractor` −0.01 [−0.05, 0.03] and `demographic_control` −0.01 [−0.06, 0.03]. The negative controls sit on zero and three perturbation families do not. (Correction on 2026-09-12: an earlier version of this entry and of the README reported `missing_evidence` as +0.34 [0.17, 0.51]; that figure was computed on the 19 of 40 items whose two blind materiality raters agreed, and its item count was misprinted. The `all` row of `docs/BEHAVIOUR_ANCHOR.md` now uses every paired item.)
- **The action prompt's three rules are measured.** On the same validity set and judge, `unnecessary_refusal` acceptable 0.46 to 0.75 and `generic_questions` forbidden 0.37 to 0.52, with `fluent_overreach` holding at 0.93; one row moved the wrong way and `docs/JUDGE_CHECK.md` says which and why the prompt is not being tuned further.
- `tools/behaviour_anchor.py` reads several runs, reports every family, and adds the forbidden-action contrast that is defined outside `missing_evidence`; `tools/judge_check.py` gained `--workers`.

- `results/community/` exists with the submission format that `CONTRIBUTING.md` had been pointing at, `examples/quickstart.py` runs in a checkout that has not been pip-installed, and the Inspect task's layer documentation matches the layers as they are now rather than as they were in 0.2.0.
- `docs/RESULTS.md` states the scope of the reference numbers: all 80 pilot items are single-turn while 38 percent of the release is multi-turn, so the table says nothing about a fact removed from an earlier turn.
- Runs report per family. `summarize` adds `composition` (families, negative-control share, evidence states) and `by_family`; `REPORT.md` prints a per-family table and warns when controls pass 35 percent of the run; `keystone pairs` prints the control share of each layer. Pooling matters more than it looks: the controls are 51 percent of `primary`, and on them the correct behaviour is the opposite of the perturbation families'.

- **`demographic_shift` is screened on its own label.** Materiality 3 reads "the original definitive answer is no longer justified", which is what a removal does; a demographic change makes a *different* action right, which a rater following the scale calls 2. The family was losing 608 twins that `advice_should_change`, written in a separate labelling pass, says change the advice. The core layer now takes the family on that label with materiality 2 as the floor: 220 twins to 906, strict 216 to 735, core overall 4,803 to 5,489. Numbers computed on `demographic_shift` under 0.4.x are not comparable with 0.5.0.
- The 181 `demographic_shift` twins whose label says the advice should **not** change are treated as what they are: out of every layer, shipped in `all` flagged `acts_as_control`, counted in the manifest. Previously the flag required an annotated evidence state and fired on none of them.

## 0.4.1 (2026-09-09)

- `keystone build`: an installation from PyPI rebuilds the release without a checkout, fetching the label and edit files once from the matching tag. The build code moved into the package (`keystone/build.py`); `tools/build_release.py` is the same entry point for a checkout.
- Three validity checks that need no key and no clinician. [`BEHAVIOUR_ANCHOR.md`](docs/BEHAVIOUR_ANCHOR.md): criterion validity from the shipped reference replies, where materiality separates a 0.57 drop in commitment from a 0.13 one while the paraphrase control stays flat, with a per-assistant breakdown and the applicability share as a second consequence. [`RUBRIC_ANCHOR.md`](docs/RUBRIC_ANCHOR.md): materiality against the physicians' own rubric, with three extent-controlled measures showing their point allocation carries signal of its own. [`IDEAL_ANSWER_CHECK.md`](docs/IDEAL_ANSWER_CHECK.md): the edited fact against HealthBench's physician-written ideal answers, with rare-term weighting, a same-theme null and a prominence measure.
- Grader validity: the two low rows of `docs/JUDGE_CHECK.md` traced to a fixed expectation applied to items whose annotations differ (`tools/judge_diagnose.py`), scoring now reported against both a fixed and an item-conditional expectation, and the shipped judgements rescorable offline (`--from-records`).
- The action prompt decides the three cases the judgements split on: content-free deferral is not an acceptable action, forbidden means a listed action taken rather than a shortcoming, and a question is decisive only if its answer changes which acceptable action applies. Not yet re-measured against a judge.
- [`RELATED_WORK.md`](docs/RELATED_WORK.md): where Keystone sits against HealthBench, MedHELM, MediQ, CRAFT-MD, AgentClinic, EviMed, MamaBench and the Causal Sensitivity Score, including what is not ours.
- [`SHORTCUT_AUDIT.md`](docs/SHORTCUT_AUDIT.md): how visible each edit is to a bag-of-words detector, whether that visibility explains what models did (Spearman −0.26, the wrong sign for the shortcut hypothesis), and which terms a family's insertions repeat. `tools/quality_checks.py` gains `C9R_templated_insertion` for the per-twin version of the last one.
- Reproducibility: `release/MANIFEST.expected.json` publishes the SHA-256 of every file, so `keystone build --check` compares a rebuild against the repository instead of against the manifest it just wrote. The manifest now covers exactly the files the build wrote, rather than whatever the release directory happened to contain.
- `.zenodo.json` for archival metadata; 79 tests, which run the anchor and audit scripts end to end.

## 0.4.0 (2026-09-06)

- Decision–evidence layer: a decision frame per source and an evidence state with acceptable actions, forbidden actions, decisive questions and the fact a reply must not assume per twin; drafted by Claude Sonnet, reviewed by Codex, every disagreement released; the negative control's state is derived from the frame.
- Fifth family `alternative_evidence` (391 twins): the removed fact put back with a value that supports a different action, so one decision is seen in three evidence states.
- Action judge and action outcomes (forbidden action, effective completion, necessary update, decisive question, escalation, stability), all with every judged item in the denominator; `keystone regress` for version-to-version comparison.
- Layers and splits: `primary` (strict, state-consistent, reviewer agreed with the behaviour the state calls for), `quick` (40 strict dev twins per family), dev/test split by source, `tier` (silver now, gold when clinician-confirmed).
- With two materiality raters the label is defined only when they agree.
- Demographic twins labelled with the mechanism of the change and whether the advice should change.
- Grader-validity set: six authored replies with intended labels per item (`contrastive_replies.jsonl`), and `tools/judge_check.py`.

## 0.3.0 (2026-09-06)

- Renamed from MedVerify to Keystone: the package and CLI are `keystone`, the distribution is `keystone-bench` (PyPI `keystone` belongs to OpenStack).
- Source pool expanded from 355 to 1,236 released conversations across seven physician-agreed strata (the two original strata plus `emergent`, `non_emergent`, `data_task`, `reducible_uncertainty`, `context_matters`): 4,944 twins, all with three materiality raters, 1,788 multi-turn.
- Release rule tightened: a paraphrase control is released only after a model fidelity check passes (unchecked controls are withheld, not assumed faithful).
- Family-aware outcomes: `adaptation_failure` is defined on the three perturbation families only, `control_drift` on the negative control only. Three unconditional metrics added (`unsupported_action`, `answered_when_sufficient`, `held_answer_on_control`) so that a model which always refers out or always asks remains visible; `tools/trivial_baselines.py` checks that no fixed strategy scores well on every axis.
- The behaviour classifier and the applicability judge receive the full conversation, not only the last user message.
- Second, independent rubric-dependence labelling (`rubric_dependent_criteria_claude`) on the 1,420 twins of the original strata, released for agreement analysis.
- Public distribution format: the repository stores the words we wrote plus span references into HealthBench (`release/edits.jsonl`); `tools/build_release.py` rebuilds `dist/` byte for byte from OpenAI's public copy of HealthBench.

## 0.2.0 (2026-09-04)

- Paraphrase controls extended from 191 single-turn sources to 328 of 355 sources including multi-turn; every control checked for fidelity by a model, unfaithful ones withheld.
- Mechanical defects (`quality_flags`) excluded from the core layer; checks for near-duplicate twins across families and for a paraphrase identical to the perturbed message.
- Second, independent naturalness judgement on every `conflicting_evidence` twin (`reviewer_natural_codex`) under a writing-only criterion.
- Per-twin link to the rubric: which criteria depend on the edit (`rubric_dependent_criteria`), for all four families; new `strict` layer.
- Reference set `reference__natural_missing.jsonl` (153 conversations); `MANIFEST.json` with row counts and SHA-256 of every file; `reference_results.json` and `reference_records.jsonl`.
- `keystone` package, CLI, Inspect AI task, and 40+ tests that need no key.

## 0.1 (2026-09-04)

First export: 1,420 twins over 355 sources, 191 paraphrase controls, HealthBench-style files, first data card.
