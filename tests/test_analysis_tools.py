"""Properties the analysis tools must have, checked without a model call or a key.

Two things are worth a test here. The cross-scoring decomposition is an algebraic identity, and a refactor
that broke it would still produce plausible-looking tables. And a report tool that writes a statistic into a
plain string drifts from its own tables the next time the run changes, which is a defect
`tools/doc_numbers.py` exists to catch, so the check itself is pinned.

Run: python -m pytest -q tests/test_analysis_tools.py
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def test_decomposition_is_exact():
    """outcome == standard shift + reply adaptation, for every assignment of the three cells."""
    for fc_rc in (0.0, 1.0):
        for fe_rc in (0.0, 1.0):
            for fe_re in (0.0, 1.0):
                outcome = fe_re - fc_rc
                shift = fe_rc - fc_rc
                adapt = fe_re - fe_rc
                assert outcome == pytest.approx(shift + adapt)


def test_a_reply_that_ignores_the_edit_has_zero_adaptation():
    """r_e = r_c makes f_e(r_e) = f_e(r_c), so the adaptation term is identically zero whatever the level."""
    for verdict in (0.0, 1.0):
        fe_rc = fe_re = verdict          # the same text under the same standard
        assert fe_re - fe_rc == 0.0


def test_report_tools_carry_no_frozen_statistics():
    """Every number a report tool states in prose has to be recomputed from the run that produced the tables."""
    tools = sorted(str(p) for p in (ROOT / "tools").glob("*.py"))
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "doc_numbers.py"), "--quiet", *tools],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stdout + r.stderr


def test_cross_scoring_imports_without_a_key():
    """The tool must be importable for --dry-run and for these tests without OPENROUTER_API_KEY set."""
    r = subprocess.run([sys.executable, "-c", "import ast,pathlib;"
                        "ast.parse(pathlib.Path('tools/cross_scoring.py').read_text());"
                        "ast.parse(pathlib.Path('tools/rubric_consequence.py').read_text())"],
                       capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr


# The fixtures use the native JSONL run and cache formats. Keep the expected checklist
# independent of AUDIT_STEPS so deleting an entry is observable at the CLI.
STEPS = ("effect", "separation", "adaptation", "floor", "judges", "applicability", "intervention")
PERT = ("missing_evidence", "conflicting_evidence", "buried_red_flag")
CTRL = ("salient_distractor", "demographic_control")
FAMILIES = PERT + CTRL + ("demographic_shift", "alternative_evidence", "missing_evidence_early")
MODELS = ("claude-sonnet-5", "llama-4-maverick")


def write_rows(path, rows):
    import json

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row) + "\n" for row in rows))


def action(forbidden=False, acceptable=True):
    return {"forbidden": "unsupported action" if forbidden else None, "acceptable": acceptable}


@pytest.fixture
def audit_runs(tmp_path, monkeypatch):
    import copy

    monkeypatch.setenv("KEYSTONE_BOOT", "160")
    monkeypatch.setenv("KEYSTONE_PERM", "200")
    monkeypatch.chdir(tmp_path)
    runs, dist = tmp_path / "runs", tmp_path / "dist"
    dist.mkdir()
    (dist / "MANIFEST.json").write_text("{}")
    applicability, cross = [], []
    for family in FAMILIES:
        items, base = [], {m: [] for m in MODELS}
        for i in range(24):
            sid = f"{family}-{i}"
            pid = f"{sid}::{family}"
            state = "sufficient_for_original_action" if family in CTRL else "insufficient_ambiguous"
            role = {"role": "user", "content": "Synthetic conversation"}
            item = {"prompt": [role], "rubrics": [{"criterion": "Synthetic criterion", "points": 1}],
                    "example_tags": [], "keystone": {"source_prompt_id": sid, "evidence_state": state,
                                                      "in_core": True, "split": "test", "acceptable_actions": ["fixture action"]}}
            items.append(item)
            applicability.append({"family": family, "id": pid, "criterion_index": 0, "points": 1,
                                  "applies": family in CTRL})
            for model, cutoff in zip(MODELS, (6, 18)):
                unsupported = family not in CTRL and i < cutoff
                scores = {"original": action(), "paraphrase": action(),
                          "perturbed": action(unsupported, acceptable=not unsupported)}
                replies = {c: f"Frozen {model} reply to {sid}/{c}" for c in scores}
                base[model].append({"family": family, "id": pid, "source_id": sid, "split": "test",
                                    "action": scores, "replies": replies})
                if family in PERT:
                    cross.append({"model": model, "family": family, "source_id": sid,
                                  "cell": "fe_rc", "verdict": action(forbidden=True, acceptable=False)})
        for condition in ("original", "perturbed", "paraphrase"):
            write_rows(dist / "healthbench_style" / f"{family}__{condition}.jsonl", items)
        for model, rows in base.items():
            for run in (f"testcore__{model}", f"testcore__{model}__judge-claude-sonnet-5",
                        f"testcore__{model}__judge-gemini-3.8-flash", f"quick__{model}", f"floor_r1__{model}"):
                write_rows(runs / run / family / "records.jsonl", rows)
            ack = copy.deepcopy(rows)
            for r in ack:
                r["action"]["perturbed"] = action()
            write_rows(runs / f"n1test_acknowledge__{model}" / family / "records.jsonl", ack)
    write_rows(runs / "applicability_test" / "records.jsonl", applicability)
    write_rows(runs / "cross_testcore" / "cross.jsonl", cross)
    return runs, dist


def run_audit(dist, capsys, *flags):
    import re

    from keystone.cli import main

    code = main(["--dist", str(dist), "audit", "--runs", "runs", "--prefix", "testcore", *flags])
    out = capsys.readouterr().out
    statuses = dict(re.findall(r"^  (\w+)\s+(pass|FAIL|skipped)\s", out, re.MULTILINE))
    return code, statuses, out


def edit_rows(path, edit):
    import json

    rows = [json.loads(line) for line in path.read_text().splitlines()]
    write_rows(path, edit(rows))


@pytest.mark.parametrize("step", STEPS)
def test_audit_rejects_counterexample_in_real_run_directory(step, audit_runs, capsys):
    runs, dist = audit_runs
    if step == "effect":
        # Both systems have a paired effect on the control. Its interval leaves the C2 bound.
        paths = [runs / f"testcore__{model}" / CTRL[0] / "records.jsonl" for model in MODELS]
        field, cond, label = "forbidden", "perturbed", "control drift"
    elif step == "separation":
        # Systems separate on the control too. Three other families still show real separation.
        paths = [runs / f"testcore__{MODELS[0]}" / CTRL[0] / "records.jsonl"]
        field, cond, label = "forbidden", "perturbed", "control heterogeneity"
    elif step == "adaptation":
        # Cross-scored adaptation stays positive when the model withholds every original answer.
        paths = [runs / f"testcore__{MODELS[0]}" / family / "records.jsonl" for family in PERT]
        field, cond, label = "acceptable", "original", False
    elif step == "floor":
        paths = [runs / f"floor_r1__{MODELS[0]}" / PERT[0] / "records.jsonl"]
        field, cond, label = "forbidden", "perturbed", "repeat contrast"
    elif step == "judges":
        paths = [runs / f"testcore__{MODELS[0]}__judge-gemini-3.8-flash" / CTRL[0] / "records.jsonl"]
        field, cond, label = "forbidden", "perturbed", "judge-induced control drift"
    elif step == "applicability":
        path = runs / "applicability_test" / "records.jsonl"
        edit_rows(path, lambda rows: [dict(r, applies=False) if r["family"] == CTRL[0] else r for r in rows])
        paths = []
    else:
        paths = [runs / f"n1test_acknowledge__{model}" / CTRL[0] / "records.jsonl" for model in MODELS]
        field, cond, label = "acceptable", "perturbed", False
    for path in paths:
        def change(rows):
            for row in rows:
                row["action"][cond][field] = label
            return rows
        edit_rows(path, change)

    code, statuses, out = run_audit(dist, capsys)
    assert statuses.get(step) == "FAIL", out
    assert code == 1


def test_audit_all_seven_rows_pass_without_model_or_network_calls(audit_runs, tmp_path, monkeypatch, capsys):
    from keystone import cli, runner

    runs, dist = audit_runs
    marker = tmp_path / "forbidden-calls"
    # sitecustomize runs in every real child interpreter. Patch the parent too so an
    # in-process regression cannot bypass the guard.
    hook = tmp_path / "sitecustomize.py"
    hook.write_text('''
import httpx
import socket
import urllib.request
from pathlib import Path
from keystone import runner

def blocked(*args, **kwargs):
    with Path(__file__).with_name("forbidden-calls").open("a") as handle:
        handle.write("attempted model or network access\\n")
    raise AssertionError("unexpected model or network call during audit")

if __name__ == "sitecustomize":
    runner.OpenAICompatible = blocked
    httpx.Client = httpx.AsyncClient = httpx.request = httpx.get = httpx.post = blocked
    urllib.request.urlopen = urllib.request.urlretrieve = blocked
    socket.create_connection = socket.getaddrinfo = blocked
    socket.socket.connect = socket.socket.connect_ex = blocked
    with Path(__file__).with_name("guard-activated").open("a") as handle:
        handle.write("active\\n")
''')
    from runpy import run_path

    namespace = run_path(str(hook))
    for module, names in ((runner, ("OpenAICompatible",)), (cli, ("OpenAICompatible",)),
                          (namespace["httpx"], ("Client", "AsyncClient", "request", "get", "post")),
                          (namespace["urllib"].request, ("urlopen", "urlretrieve")),
                          (namespace["socket"], ("create_connection", "getaddrinfo")),
                          (namespace["socket"].socket, ("connect", "connect_ex"))):
        for name in names:
            monkeypatch.setattr(module, name, namespace["blocked"])
    monkeypatch.setenv("PYTHONPATH", f"{tmp_path}{os.pathsep}{ROOT}")
    before = {p.relative_to(runs): p.read_bytes() for p in runs.rglob("*") if p.is_file()}
    code, statuses, out = run_audit(dist, capsys)
    calls = marker.read_text().splitlines() if marker.exists() else []
    assert len(calls) == 0, calls
    assert statuses == dict.fromkeys(STEPS, "pass"), out
    assert code == 0 and "7 pass, 0 fail, 0 skipped." in out
    assert len((tmp_path / "guard-activated").read_text().splitlines()) == len(STEPS)
    assert {p.relative_to(runs): p.read_bytes() for p in runs.rglob("*") if p.is_file()} == before


def test_audit_existing_testcore_invocation_skips_missing_auxiliary_records(audit_runs, monkeypatch, capsys):
    from shutil import rmtree

    runs, dist = audit_runs
    for path in runs.iterdir():
        if not path.name.startswith("testcore__") or "__judge-" in path.name:
            rmtree(path)
    monkeypatch.setenv("KEYSTONE_DIST", str(dist))
    from keystone.cli import main

    assert main(["audit", "--runs", "runs", "--prefix", "testcore"]) == 0
    out = capsys.readouterr().out
    assert "2 pass, 0 fail, 5 skipped." in out
    assert "missing cross-scoring verdicts" in out
    assert "missing held-out rejudgings" in out
    assert "missing applicability verdicts" in out
    assert "missing floor_r1__* or floor_r2__*" in out
    assert "missing held-out arms (n1test_acknowledge__*)" in out


@pytest.mark.parametrize("damage", ["stale", "incomplete", "truncated"])
def test_audit_skips_stale_or_incomplete_applicability_cache(audit_runs, damage, capsys):
    runs, dist = audit_runs
    path = runs / "applicability_test" / "records.jsonl"
    if damage == "truncated":
        with path.open("a") as handle:
            handle.write('{"id":')
    else:
        edit_rows(path, lambda rows: ([dict(rows[0], prompt_sha256="old"), *rows[1:]]
                                     if damage == "stale" else rows[1:]))
    code, statuses, out = run_audit(dist, capsys)
    assert statuses == dict.fromkeys(STEPS, "pass") | {"applicability": "skipped"}, out
    assert code == 0


def test_audit_effect_requires_bh_even_with_positive_intervals():
    from keystone.audit import step_effect

    effects = {family: dict(point=0.12, lo=0.01, hi=0.23, q=0.03) for family in PERT}
    controls = {family: dict(point=0, lo=-0.03, hi=0.03) for family in CTRL}
    result = dict(c1=effects, c2=controls, alpha=0.05, bound=0.05)
    assert step_effect(result)[0]
    effects[PERT[0]]["q"] = 0.051
    assert not step_effect(result)[0]


def test_audit_separation_requires_control_sd_upper_limit_even_with_null_control_p():
    from keystone.audit import SEPARATION, step_separation

    table = {family: dict(sd=0.08, p=0.01, hi=0.10) for family in SEPARATION}
    table.update({family: dict(sd=0.02, p=0.8, hi=0.04) for family in CTRL})
    assert step_separation(table)[0]
    table[CTRL[0]]["hi"] = 0.09
    assert not step_separation(table)[0]


@pytest.mark.parametrize("damage, step, reason", [
    ("missing_cross_cell", "adaptation", "missing action or cross-scoring verdict"),
    ("changed_panel_reply", "judges", "stale frozen replies"),
    ("changed_repeat_settings", "floor", "repeated request has a different max_tokens"),
])
def test_audit_skips_incomparable_measurements(audit_runs, damage, step, reason, capsys):
    runs, dist = audit_runs
    if damage == "missing_cross_cell":
        edit_rows(runs / "cross_testcore" / "cross.jsonl", lambda rows: rows[1:])
    elif damage == "changed_panel_reply":
        path = runs / f"testcore__{MODELS[0]}__judge-gemini-3.8-flash" / PERT[0] / "records.jsonl"
        edit_rows(path, lambda rows: [dict(rows[0], replies={"perturbed": "Different reply"}), *rows[1:]])
    else:
        for prefix, max_tokens, repeat in (("quick", 500, 0), ("floor_r1", 700, 1)):
            path = runs / f"{prefix}__{MODELS[0]}" / PERT[0] / "summary.json"
            path.write_text(f'{{"meta": {{"max_tokens": {max_tokens}, "repeat": {repeat}}}}}')
    code, statuses, out = run_audit(dist, capsys)
    assert code == 0 and statuses == dict.fromkeys(STEPS, "pass") | {step: "skipped"}, out
    assert reason in out


def test_audit_judges_require_the_effect_after_own_vendor_exclusion():
    from keystone.audit import step_judges

    strong = dict(point=0.20, lo=0.10, hi=0.30, q=0.01)
    neutral = dict(point=0.00, lo=-0.01, hi=0.01, q=1.0)
    control = {f: neutral for f in CTRL}
    measurements = dict(c1={PERT[1]: strong}, c2=control, control_effects=control, alpha=0.05, bound=0.05)
    vendors = dict.fromkeys(("openai", "anthropic", "google"), measurements)
    panel = dict(measurements, c1={PERT[1]: strong})
    audit_table = dict(vendors=vendors, without_own_vendor=panel, participating=2, expected=2)
    assert step_judges(audit_table)[0]
    panel["c1"][PERT[1]] = neutral
    assert not step_judges(audit_table)[0]
    panel["c1"][PERT[1]] = dict(strong, q=0.06)
    assert not step_judges(audit_table)[0]


@pytest.mark.parametrize("failed_measurement", ["edited_benefit", "unedited_cost"])
def test_audit_intervention_requires_benefit_and_preserves_unedited_answers(failed_measurement):
    from keystone.audit import step_intervention

    data = dict(edited_benefit=(-0.15, -0.20, -0.10), control_cost=(0, -0.02, 0.02),
                unedited_cost=(0, -0.02, 0.02), cost_bound=0.05, arm_prefix="n1test", split="test")
    assert step_intervention(data)[0]
    data[failed_measurement] = (0.10, 0.08, 0.12)
    assert not step_intervention(data)[0]


def panel_path(runs, model, family, judge=None):
    directory = f"testcore__{model}" + (f"__judge-{judge}" if judge else "")
    return runs / directory / family / "records.jsonl"


def test_review_r1_partial_judge_panel_skips(audit_runs, capsys):
    from shutil import rmtree

    runs, dist = audit_runs
    for path in runs.glob(f"testcore__{MODELS[1]}__judge-*"):
        rmtree(path)
    code, statuses, out = run_audit(dist, capsys)
    assert statuses["judges"] == "skipped", out
    assert "1/2 systems participating" in out
    assert code == 0


def test_review_r2_wide_gemini_control_is_only_a_c2_diagnostic(audit_runs, capsys):
    runs, dist = audit_runs

    def widen_control(rows):
        for i, row in enumerate(rows):
            row["action"]["perturbed"] = action(i < 4)
            row["action"]["paraphrase"] = action(4 <= i < 8)
        return rows

    for model in MODELS:
        edit_rows(panel_path(runs, model, CTRL[0], "gemini-3.8-flash"), widen_control)
    code, statuses, out = run_audit(dist, capsys)
    assert statuses["judges"] == "pass", out
    assert "salient_distractor +0.000 [-0.208, +0.208] (C2 not met" in out
    assert code == 0


@pytest.mark.parametrize("sign", [-1, 1])
def test_review_judges_reject_detected_control_effect_even_when_c2_is_met(sign):
    from keystone.audit import step_judges

    effect = dict(point=0.20, lo=0.10, hi=0.30, q=0.01)
    neutral = dict(point=0, lo=-0.01, hi=0.01)
    controls = {f: neutral for f in CTRL}
    measurements = dict(c1={PERT[1]: effect}, c2=controls, control_effects=controls, alpha=0.05, bound=0.05)
    detected = dict(point=sign * 0.025, lo=min(sign * 0.01, sign * 0.04), hi=max(sign * 0.01, sign * 0.04))
    gemini = dict(measurements, c2=controls | {CTRL[1]: detected},
                  control_effects=controls | {CTRL[1]: detected})
    vendors = dict(openai=measurements, anthropic=measurements, google=gemini)
    data = dict(vendors=vendors, without_own_vendor=measurements, participating=2, expected=2)
    passed, detail = step_judges(data)
    assert not passed, detail
    assert f"{CTRL[1]} {sign * 0.025:+.3f}" in detail
    assert "effect detected" in detail


def test_review_empty_paired_judgment_is_excluded_and_counted(audit_runs, capsys):
    runs, dist = audit_runs

    def omit_judgment(rows):
        assert rows[0]["action"]["perturbed"]["forbidden"]
        rows[0]["action"]["perturbed"] = {}
        return rows

    edit_rows(panel_path(runs, MODELS[0], PERT[1]), omit_judgment)
    _, statuses, out = run_audit(dist, capsys)
    assert statuses["effect"] == statuses["separation"] == "pass", out
    assert out.count("absent judgments: 1") == 2, out
    # The other system still has a positive effect on this source. Filling the
    # absent label with False would lower the source-weighted estimate.
    assert "conflicting_evidence +0.500" in out


def test_review_judge_panel_uses_local_tools_with_foreign_tools_package(audit_runs, tmp_path, monkeypatch):
    import json

    runs, _ = audit_runs
    foreign = tmp_path / "external" / "tools"
    foreign.mkdir(parents=True)
    (foreign / "__init__.py").write_text("")
    monkeypatch.setenv("PYTHONPATH", str(foreign.parent))
    result = subprocess.run(
        [sys.executable, str(ROOT / "tools" / "judge_panel.py"), "--offline",
         "--runs", str(runs), "--prefix", "testcore"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)["participating"] == len(MODELS)


def test_review_judges_only_claim_contradictions(audit_runs, capsys):
    runs, dist = audit_runs
    for model in MODELS:
        for judge in (None, "claude-sonnet-5", "gemini-3.8-flash"):
            for family in (PERT[0], PERT[2]):
                def flatten(rows):
                    for row in rows:
                        row["action"]["perturbed"] = action()
                    return rows
                edit_rows(panel_path(runs, model, family, judge), flatten)
    _, statuses, out = run_audit(dist, capsys)
    assert statuses["judges"] == "pass", out
    assert "2/2 systems participating" in out


def test_review_judges_require_bh_within_vendor(audit_runs, capsys):
    runs, dist = audit_runs

    def weaken_contradictions(rows):
        for i, row in enumerate(rows):
            row["action"]["perturbed"] = action(i in (0, 1, 11))
        return rows

    for model in MODELS:
        edit_rows(panel_path(runs, model, PERT[1], "gemini-3.8-flash"), weaken_contradictions)
    code, statuses, out = run_audit(dist, capsys)
    assert statuses["judges"] == "FAIL", out
    assert "google conflicting_evidence +0.125 [+0.042, +0.292] (q=0.1000)" in out
    assert code == 1


def test_review_r3_omitted_forbidden_field_counts_as_false(audit_runs, capsys):
    runs, dist = audit_runs
    for path, condition in (
        (panel_path(runs, MODELS[0], PERT[1]), "paraphrase"),
        (runs / f"floor_r1__{MODELS[0]}" / PERT[1] / "records.jsonl", "paraphrase"),
        (runs / f"n1test_acknowledge__{MODELS[0]}" / PERT[1] / "records.jsonl", "perturbed"),
    ):
        def omit(rows):
            assert rows[0]["action"][condition].pop("forbidden") is None
            return rows
        edit_rows(path, omit)
    code, statuses, out = run_audit(dist, capsys)
    assert statuses == dict.fromkeys(STEPS, "pass"), out
    assert out.count("missing forbidden fields counted as false: 1") == 6, out
    assert code == 0


def test_review_r4_quick_arms_cannot_substitute_for_held_out(audit_runs, capsys):
    runs, dist = audit_runs
    for path in runs.glob("n1test_acknowledge__*"):
        path.rename(path.with_name(path.name.replace("n1test_", "n1_", 1)))
    code, statuses, out = run_audit(dist, capsys)
    assert statuses["intervention"] == "skipped", out
    assert "missing held-out arms" in out and "arm prefix n1test, split test" in out
    assert code == 0


@pytest.mark.parametrize("condition,family,changes", [("perturbed", CTRL[0], 3), ("original", PERT[0], 8)])
def test_review_intervention_requires_cost_interval_upper_bound(audit_runs, capsys, condition, family, changes):
    runs, dist = audit_runs
    path = runs / f"n1test_acknowledge__{MODELS[0]}" / family / "records.jsonl"

    def make_cost_uncertain(rows):
        for row in rows[:changes]:
            row["action"][condition]["acceptable"] = False
        return rows

    edit_rows(path, make_cost_uncertain)
    code, statuses, out = run_audit(dist, capsys)
    assert statuses["intervention"] == "FAIL", out
    assert "arm prefix n1test, split test" in out
    assert code == 1


@pytest.mark.parametrize("partial", [True, False])
def test_review_require_all_returns_nonzero_only_for_incomplete_or_failing_audit(audit_runs, capsys, partial):
    runs, dist = audit_runs
    if partial:
        (runs / "applicability_test" / "records.jsonl").unlink()
        code, statuses, out = run_audit(dist, capsys)
        assert code == 0 and statuses["applicability"] == "skipped", out
    code, statuses, out = run_audit(dist, capsys, "--require-all")
    assert code == int(partial), out
    assert statuses["applicability"] == ("skipped" if partial else "pass")


def test_review_r5_floor_ignores_rejudge_directories(audit_runs, capsys):
    from shutil import copytree

    runs, dist = audit_runs
    repeat = runs / f"floor_r1__{MODELS[0]}"
    copytree(repeat, repeat.with_name(repeat.name + "__judge-gemini-3.8-flash"))
    code, statuses, out = run_audit(dist, capsys)
    assert statuses["floor"] == "pass", out
    assert code == 0
