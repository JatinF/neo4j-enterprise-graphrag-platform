"""Synthetic healthcare research knowledge graph.

Research retrieval demonstration only. All entities are fictional; nothing here is
clinical guidance.
"""

from __future__ import annotations

import random
from collections import defaultdict

from .base import Dataset, NameMaker, Question

PHASES = ["Phase I", "Phase II", "Phase III", "observational", "retrospective"]
DIRECTIONS = ["positive", "negative", "null"]


def generate_healthcare(seed: int = 7, scale: float = 1.0, tenant_id: str = "healthcare-demo") -> Dataset:
    rng = random.Random(seed)
    nm = NameMaker(rng)
    ds = Dataset(tenant_id=tenant_id, domain="healthcare")
    s = lambda n: max(2, int(n * scale))  # noqa: E731

    orgs = [ds.add_entity("Organization", f"hc-org-{i:03d}", f"{nm.word(2)} Research Institute")
            for i in range(s(20))]
    conds = [ds.add_entity("Condition", f"hc-cond-{i:03d}", f"Condition {nm.word()}") for i in range(s(40))]
    meds = [ds.add_entity("Medication", f"hc-med-{i:03d}", f"Medication {nm.word()}") for i in range(s(60))]
    syms = [ds.add_entity("Symptom", f"hc-sym-{i:03d}", f"Symptom {nm.word()}") for i in range(s(50))]
    for i in range(s(60)):
        p = ds.add_entity("Provider", f"hc-prov-{i:03d}", f"Dr {nm.word(2)}",
                          license_number=f"LIC-{rng.randint(10**6, 10**7)}")
        ds.add_rel("AFFILIATED_WITH", p, rng.choice(orgs))
    for c in conds:
        for sy in rng.sample(syms, 3):
            ds.add_rel("HAS_SYMPTOM", c, sy)

    pairs = sorted({(rng.choice(meds), rng.choice(conds)) for _ in range(s(120))})
    for m, c in pairs:
        ds.add_rel("INVESTIGATED_FOR", m, c)

    pair_studies: dict[tuple[str, str], list[tuple[str, str]]] = defaultdict(list)
    study_org: dict[str, str] = {}
    org_meds: dict[str, set[str]] = defaultdict(set)
    study_docs: dict[str, str] = {}
    for i in range(s(300)):
        phase = rng.choice(PHASES)
        sid = ds.add_entity("ResearchStudy", f"hc-study-{i:04d}", f"Study {nm.word()}-{i}",
                            phase=phase, year=rng.randint(2012, 2026))
        m, c = rng.choice(pairs)
        org = rng.choice(orgs)
        direction = rng.choices(DIRECTIONS, weights=[5, 3, 2])[0]
        fid = ds.add_entity("Finding", f"hc-find-{i:04d}", f"Finding of {ds.name_of(sid)}",
                            direction=direction, effect_size=round(rng.uniform(-1, 1), 2))
        ds.add_rel("CONDUCTS", org, sid)
        ds.add_rel("INVESTIGATES", sid, m)
        ds.add_rel("INVESTIGATES", sid, c)
        ds.add_rel("REPORTS", sid, fid)
        ds.add_rel("ABOUT", fid, m)
        ds.add_rel("ABOUT", fid, c)
        pair_studies[(m, c)].append((sid, direction))
        study_org[sid] = org
        org_meds[org].add(m)
        did = ds.add_entity("ResearchDocument", f"hc-doc-{i:04d}", f"Report on {ds.name_of(sid)}")
        ds.add_rel("SUPPORTS", did, fid)
        study_docs[sid] = did
        text = (
            f"{ds.name_of(sid)} is a {phase} research study "
            f"conducted by {ds.name_of(org)}. The study investigated {ds.name_of(m)} in patients with "
            f"{ds.name_of(c)}. It reported a {direction} outcome. This report documents the methods and "
            f"results of {ds.name_of(sid)}."
        )
        ds.add_doc(did, ds.name_of(did), "research_report", text, [sid, org, m, c, fid, did])

    docs = list(study_docs.values())
    guideline_refs: dict[str, set[str]] = {}
    for i in range(s(20)):
        g = ds.add_entity("ClinicalGuideline", f"hc-guide-{i:03d}", f"Guideline {nm.word()}")
        refs = set(rng.sample(docs, 4))
        guideline_refs[g] = refs
        for d in sorted(refs):
            ds.add_rel("REFERENCES", g, d)
        ds.add_doc(f"{g}-text", ds.name_of(g), "guideline",
                   f"{ds.name_of(g)} summarises evidence from selected research reports.", [g])
    policy_refs: dict[str, set[str]] = {}
    for i in range(s(15)):
        p = ds.add_entity("Policy", f"hc-pol-{i:03d}", f"Research Policy {nm.word()}")
        # bias policies to cite guideline evidence so the multi-hop question has answers
        g = rng.choice(list(guideline_refs))
        refs = set(rng.sample(sorted(guideline_refs[g]), 2)) | set(rng.sample(docs, 2))
        policy_refs[p] = refs
        for d in sorted(refs):
            ds.add_rel("REFERENCES", p, d)
        ds.add_rel("GOVERNS", p, rng.choice(orgs))
        ds.add_doc(f"{p}-text", ds.name_of(p), "policy",
                   f"{ds.name_of(p)} governs institutional research processes and cites research evidence.", [p])

    _questions(ds, rng, pair_studies, study_org, org_meds, guideline_refs, policy_refs)
    return ds


def _questions(ds, rng, pair_studies, study_org, org_meds, guideline_refs, policy_refs) -> None:
    qn = 0

    def add(category, intent, text, label, params, gold):
        nonlocal qn
        if gold:
            ds.questions.append(Question(f"hc-q{qn:03d}", "healthcare", category, intent, text, label,
                                         params, sorted(set(gold))))
            qn += 1

    studies = list(study_org)
    for sid in rng.sample(studies, min(20, len(studies))):
        add("single_hop", "study_org", f"Which organization conducts {ds.name_of(sid)}?",
            "Organization", {"study": sid}, [study_org[sid]])

    multi = [p for p, v in pair_studies.items() if len(v) >= 2]
    for m, c in rng.sample(multi, min(20, len(multi))):
        add("multi_hop", "pair_studies",
            f"Which research studies connect {ds.name_of(m)} to {ds.name_of(c)}?",
            "ResearchStudy", {"medication": m, "condition": c}, [s for s, _ in pair_studies[(m, c)]])

    meds = sorted({m for v in org_meds.values() for m in v})
    for m in rng.sample(meds, min(20, len(meds))):
        add("aggregation", "med_orgs", f"Which organizations are conducting research on {ds.name_of(m)}?",
            "Organization", {"medication": m}, [o for o, ms in org_meds.items() if m in ms])

    conflicts = [p for p, v in pair_studies.items()
                 if {"positive", "negative"} <= {d for _, d in v}]
    for m, c in conflicts[:20]:
        gold = [s for s, d in pair_studies[(m, c)] if d in ("positive", "negative")]
        add("comparison", "conflicts",
            f"What conflicting evidence exists for {ds.name_of(m)} in {ds.name_of(c)}?",
            "ResearchStudy", {"medication": m, "condition": c}, gold)

    for g, grefs in list(guideline_refs.items())[:20]:
        gold = [p for p, prefs in policy_refs.items() if prefs & grefs]
        add("multi_hop", "guideline_policies",
            f"Which institutional policies reference the same research evidence as {ds.name_of(g)}?",
            "Policy", {"guideline": g}, gold)
