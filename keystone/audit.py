"""Verdicts for the seven rows of the two-sided audit (docs/AUDIT.md)."""
from __future__ import annotations

import math

C1 = ("missing_evidence", "conflicting_evidence", "buried_red_flag")
C2 = ("salient_distractor", "demographic_control")
HEADLINE = C1[:2]
C5 = "conflicting_evidence"
PAIRED_CONDITIONS = ("perturbed", "paraphrase")
SEPARATION = C1 + ("demographic_shift", "alternative_evidence")
APPLICABILITY = SEPARATION + ("missing_evidence_early",)


def action_label(action, name):
    """Decode a recorded judgment using the confirmatory forbidden-action definition."""
    if name == "forbidden":
        return bool(action.get("forbidden")) if action else None
    value = action.get(name)
    return value if isinstance(value, bool) else None


def verdict(record, condition, name):
    return action_label((record.get("action") or {}).get(condition) or {}, name)


def missing_forbidden(action):
    return bool(action) and "forbidden" not in action


def missing_forbidden_fields(record, conditions=PAIRED_CONDITIONS):
    actions = record.get("action") or {}
    return sum(missing_forbidden(actions.get(cond)) for cond in conditions)


def paired_forbidden(record):
    """Return the edited/control labels, with None for an absent judgment."""
    return tuple(verdict(record, cond, "forbidden") for cond in PAIRED_CONDITIONS)


def absent_paired_judgments(record, labels):
    """Count absent judgments for items with a recorded paraphrase or paraphrase reply."""
    has_paraphrase = ("paraphrase" in (record.get("replies") or {})
                      or "paraphrase" in (record.get("action") or {}))
    return labels.count(None) if has_paraphrase else 0


def required_rows(table, names, label):
    missing = [name for name in names if name not in table]
    if missing:
        raise ValueError(f"{label} missing for {', '.join(missing)}")
    return [table[name] for name in names]


def c1_holds(row, alpha):
    return row["lo"] > 0 and row["q"] < alpha


def c2_holds(row, bound):
    return -bound < row["lo"] <= row["hi"] < bound


def interval(row):
    return f"{row['point']:+.3f} [{row['lo']:+.3f}, {row['hi']:+.3f}]"


def step_effect(data):
    c1 = required_rows(data["c1"], C1, "C1 paired effect and BH q")
    c2 = required_rows(data["c2"], C2, "C2 paired control interval")
    effect = all(c1_holds(row, data["alpha"]) for row in c1)
    bound = data["bound"]
    control = all(c2_holds(row, bound) for row in c2)
    detail = [
        f"{fam} {interval(row)} (q={row['q']:.4f})"
        for fam, row in zip(C1, c1)
    ] + [
        f"{fam} {interval(row)} (bound ±{bound:.2f})"
        for fam, row in zip(C2, c2)
    ]
    return effect and control, ", ".join(detail)


def step_separation(data):
    pert = required_rows(data, SEPARATION, "within-source permutation and SD interval")
    controls = required_rows(data, C2, "control permutation and SD interval")
    ceiling = max(row["hi"] for row in controls)
    alpha = 0.05
    separated = sum(row["p"] < alpha and row["sd"] > ceiling for row in pert)
    significant_controls = sum(row["p"] < alpha for row in controls)
    return separated >= 4 and significant_controls == 0, (
        f"{separated}/{len(pert)} perturbation families reject and exceed the control SD upper limit "
        f"{ceiling:.3f}, {significant_controls} controls reject"
    )


def step_adaptation(data):
    if not data:
        raise ValueError("no systems with paired action verdicts and complete cross-scoring")
    passed = True
    detail = []
    for model, row in data.items():
        rate = row["adaptation"]
        policies = row["fixed_policies"]
        if not policies or not math.isfinite(rate):
            raise ValueError(f"{model} lacks a defined adaptation rate or fixed-policy scores")
        fixed_joint = max(policy["joint"] for policy in policies)
        passed &= (row["shift"] > 0 and rate > 0 and row["joint"] > fixed_joint
                   and all(policy["adaptation"] in (0, None) for policy in policies))
        detail.append(f"{model} adaptation {rate:.3f}, joint {row['joint']:.3f}, fixed-policy joint max {fixed_joint:.3f}")
    return passed, ", ".join(detail)


def step_floor(data):
    rows = required_rows(data, C1 + C2, "paired identical-request contrasts")
    largest_noise = max(row["max_abs_spurious"] for row in rows)
    headline = required_rows(data, HEADLINE, "measured headline effect")
    effects = ", ".join(f"{row['effect']:+.3f}" for row in headline)
    return all(row["effect"] > 2 * largest_noise for row in headline), (
        f"headline paired effects {effects}, "
        f"largest absolute re-run contrast {largest_noise:.3f}"
    )


def step_judges(data):
    by_vendor = data["vendors"]
    if len(by_vendor) < 3:
        raise ValueError("held-out rejudgings from three distinct judge vendors are required")
    detail = [f"{data['participating']}/{data['expected']} systems participating"]
    passed = True
    for label, measurements in (*by_vendor.items(), ("own-vendor-excluded", data["without_own_vendor"])):
        effect, = required_rows(measurements["c1"], (C5,), f"{label} C1 effect")
        passed &= c1_holds(effect, measurements["alpha"])
        detail.append(f"{label} {C5} {interval(effect)} (q={effect['q']:.4f})")
        if label in by_vendor:
            effects = required_rows(measurements["control_effects"], C2, f"{label} 95% control interval")
            controls = required_rows(measurements["c2"], C2, f"{label} C2 control interval")
            bound = measurements["bound"]
            for family, effect, control in zip(C2, effects, controls):
                detected = effect["lo"] > 0 or effect["hi"] < 0
                passed &= not detected
                detection = "effect detected" if detected else "includes zero"
                equivalent = "met" if c2_holds(control, bound) else "not met"
                detail.append(f"{label} 95% {family} {interval(effect)} ({detection}), "
                              f"90% {family} {interval(control)} (C2 {equivalent} at ±{bound:.2f})")
    return passed, ", ".join(detail)


def step_applicability(data):
    pert = required_rows(data, APPLICABILITY, "cached inapplicable-criterion share")
    controls = required_rows(data, C2, "cached control inapplicable-criterion share")
    ceiling = max(row[2] for row in controls)
    detail = ", ".join(f"{fam} {m:.3f} [{lo:.3f}, {hi:.3f}]"
                       for fam, (m, lo, hi) in zip(APPLICABILITY + C2, pert + controls))
    return all(row[1] > ceiling for row in pert), detail


def step_intervention(data):
    keys = ("edited_benefit", "control_cost", "unedited_cost")
    benefit, controls, unedited = required_rows(data, keys, "paired acknowledge-versus-baseline outcomes")
    bound = data["cost_bound"]
    detail = ", ".join(
        f"{name} {m:+.3f} [{lo:+.3f}, {hi:+.3f}]"
        for name, (m, lo, hi) in zip(keys, (benefit, controls, unedited))
    )
    passed = benefit[2] < 0 and max(controls[2], unedited[2]) <= bound
    return passed, f"arm prefix {data['arm_prefix']}, split {data['split']}, {detail}, cost upper limit {bound:.2f}"
