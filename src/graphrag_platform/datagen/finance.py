"""Synthetic financial-services graph: customers, accounts, transactions, ownership,
risk indicators, policies and regulations. Fraud-like patterns are injected on purpose."""

from __future__ import annotations

import random
from collections import defaultdict

from .base import Dataset, NameMaker

PRODUCTS = ["Current Account", "Savings Account", "Business Account", "Trade Finance Facility",
            "Private Banking Account", "Crypto Custody Account", "Payroll Account", "Escrow Account"]
RISK_TYPES = ["structuring", "high_risk_jurisdiction", "rapid_movement", "sanctions_proximity",
              "unusual_volume"]


def generate_finance(seed: int = 11, scale: float = 1.0, tenant_id: str = "finance-demo") -> Dataset:
    rng = random.Random(seed)
    nm = NameMaker(rng)
    ds = Dataset(tenant_id=tenant_id, domain="finance")
    s = lambda n: max(2, int(n * scale))  # noqa: E731

    products = [ds.add_entity("Product", f"fin-prod-{i}", p) for i, p in enumerate(PRODUCTS)]
    regs = [ds.add_entity("Regulation", f"fin-reg-{i}", f"Regulation {nm.word(2)} Act") for i in range(6)]
    reqs = []
    for i in range(18):
        r = ds.add_entity("Requirement", f"fin-req-{i:02d}", f"Requirement {nm.word(2)}")
        ds.add_rel("DEFINES", regs[i % len(regs)], r)
        reqs.append(r)
    product_policies: dict[str, set[str]] = defaultdict(set)
    for i in range(16):
        p = ds.add_entity("Policy", f"fin-pol-{i:02d}", f"Policy {nm.word()}")
        for prod in rng.sample(products, rng.randint(1, 3)):
            ds.add_rel("GOVERNS", p, prod)
            product_policies[prod].add(p)
        for r in rng.sample(reqs, 2):
            ds.add_rel("IMPLEMENTS", p, r)
        govern_names = ", ".join(ds.name_of(x) for x in sorted(product_policies) if p in product_policies[x])
        ds.add_doc(f"{p}-text", ds.name_of(p), "policy",
                   f"{ds.name_of(p)} is an internal policy governing {govern_names}.",
                   [p] + [x for x in product_policies if p in product_policies[x]])

    customers = [ds.add_entity("Customer", f"fin-cust-{i:04d}", f"Customer {nm.word()}",
                               tax_id_hash=f"h{rng.getrandbits(48):x}", date_of_birth="1980-01-01",
                               segment=rng.choice(["retail", "sme", "private"]))
                 for i in range(s(400))]

    # Ownership forests: customer -> org -> org -> org (depth up to 4)
    orgs: list[str] = []
    owners_of: dict[str, set[str]] = defaultdict(set)
    for _t in range(s(30)):
        root_owner = rng.choice(customers)
        level = [ds.add_entity("Organization", f"fin-org-{len(orgs):04d}", f"{nm.word(2)} Holdings")]
        orgs.append(level[0])
        ds.add_rel("OWNS", root_owner, level[0], pct=round(rng.uniform(51, 100), 1))
        owners_of[level[0]].add(root_owner)
        for _depth in range(rng.randint(1, 3)):
            nxt = []
            for parent in level:
                for _ in range(rng.randint(1, 2)):
                    o = ds.add_entity("Organization", f"fin-org-{len(orgs):04d}", f"{nm.word(2)} Trading")
                    orgs.append(o)
                    ds.add_rel("OWNS", parent, o, pct=round(rng.uniform(20, 100), 1))
                    owners_of[o].add(parent)
                    if rng.random() < 0.25:  # second, minority customer owner
                        c2 = rng.choice(customers)
                        ds.add_rel("OWNS", c2, o, pct=round(rng.uniform(5, 30), 1))
                        owners_of[o].add(c2)
                    nxt.append(o)
            level = nxt

    counterparties = [ds.add_entity("Counterparty", f"fin-cp-{i:03d}", f"Counterparty {nm.word()}")
                      for i in range(s(150))]
    accounts: list[str] = []
    account_owner: dict[str, str] = {}
    for i in range(s(800)):
        a = ds.add_entity("Account", f"fin-acct-{i:04d}", f"Account {nm.word()}",
                          iban_hash=f"x{rng.getrandbits(40):x}")
        owner = rng.choice(orgs) if rng.random() < 0.35 else rng.choice(customers)
        ds.add_rel("OWNS", owner, a, pct=100.0)
        ds.add_rel("OF_PRODUCT", a, rng.choice(products))
        accounts.append(a)
        account_owner[a] = owner

    indicators = [ds.add_entity("RiskIndicator", f"fin-ri-{i}", f"Risk Indicator {t}", type=t)
                  for i, t in enumerate(RISK_TYPES)]
    neighbours: dict[str, set[str]] = defaultdict(set)
    tx_parties: dict[str, tuple[str, str]] = {}
    org_cps: dict[str, set[str]] = defaultdict(set)
    acct_cps: dict[str, list[str]] = defaultdict(list)
    flagged: list[str] = []
    for i in range(s(6000)):
        src, dst = rng.sample(accounts, 2)
        t = ds.add_entity("Transaction", f"fin-tx-{i:05d}", f"Transaction {i:05d}",
                          amount=round(rng.lognormvariate(7, 1.2), 2), timestamp=f"2026-{rng.randint(1, 11):02d}-"
                          f"{rng.randint(1, 28):02d}T{rng.randint(0, 23):02d}:00:00Z")
        cp = rng.choice(counterparties)
        ds.add_rel("SENT", src, t)
        ds.add_rel("RECEIVED_BY", t, dst)
        ds.add_rel("WITH_COUNTERPARTY", t, cp)
        neighbours[src].add(dst)
        neighbours[dst].add(src)
        tx_parties[t] = (src, dst)
        acct_cps[src].append(cp)
        for a in (src, dst):
            if account_owner[a] in orgs:
                org_cps[account_owner[a]].add(cp)
        if rng.random() < 0.03:
            ds.add_rel("FLAGGED_BY", t, rng.choice(indicators))
            flagged.append(t)
    org_set = set(orgs)
    for o, cps in org_cps.items():
        for cp in sorted(cps):
            ds.add_rel("TRANSACTS_WITH", o, cp)

    # Account profile documents (what a conventional RAG corpus would contain)
    for a in accounts:
        cps = sorted(set(acct_cps[a]))[:3]
        txt = (f"{ds.name_of(a)} is held by {ds.name_of(account_owner[a])}. "
               f"Frequent counterparties include {', '.join(ds.name_of(c) for c in cps) or 'none'}. "
               f"It has transacted with {len(neighbours[a])} other accounts.")
        ds.add_doc(f"{a}-profile", f"Profile of {ds.name_of(a)}", "account_profile", txt,
                   [a, account_owner[a], *cps])
    for o in orgs:
        txt = (f"{ds.name_of(o)} is owned by {', '.join(ds.name_of(x) for x in sorted(owners_of[o]))}.")
        ds.add_doc(f"{o}-profile", f"Ownership of {ds.name_of(o)}", "org_profile", txt, [o, *owners_of[o]])

    alerts = []
    for i, t in enumerate(rng.sample(flagged, min(40, len(flagged)))):
        al = ds.add_entity("RiskAlert", f"fin-alert-{i:03d}", f"Risk Alert {nm.word(2)}-{i}")
        src, _dst = tx_parties[t]
        ds.add_rel("CONCERNS", al, src)
        evs = []
        for j in range(rng.randint(1, 3)):
            ev = ds.add_entity("EvidenceDocument", f"fin-ev-{i:03d}-{j}", f"Evidence {nm.word(2)}-{i}-{j}")
            ds.add_rel("SUPPORTS", ev, al)
            ds.add_doc(ev, ds.name_of(ev), "evidence",
                       f"{ds.name_of(ev)} supports {ds.name_of(al)} concerning {ds.name_of(src)} and "
                       f"{ds.name_of(t)}.", [ev, al, src, t])
            evs.append(ev)
        alerts.append((al, evs))

    _questions(ds, rng, flagged, tx_parties, neighbours, org_cps, org_set, owners_of, customers,
               product_policies, alerts)
    return ds


def _questions(ds, rng, flagged, tx_parties, neighbours, org_cps, org_set, owners_of, customers,
               product_policies, alerts) -> None:
    from .base import Question

    qn = 0

    def add(category, intent, text, label, params, gold, cap=None):
        nonlocal qn
        if gold and (cap is None or len(gold) <= cap):
            ds.questions.append(Question(f"fin-q{qn:03d}", "finance", category, intent, text, label,
                                         params, sorted(set(gold))))
            qn += 1
            return True
        return False

    n = 0
    for t in flagged:
        src, dst = tx_parties[t]
        gold = {src, dst} | neighbours[src] | neighbours[dst]
        if add("multi_hop", "flagged_neighbourhood",
               f"Which accounts have direct or indirect relationships with flagged {ds.name_of(t)}?",
               "Account", {"transaction": t}, sorted(gold), cap=60):
            n += 1
        if n >= 20:
            break

    n = 0
    for o in sorted(org_cps):
        gold = [x for x in org_cps if x != o and org_cps[x] & org_cps[o]]
        if add("aggregation", "shared_counterparties",
               f"Which organizations share common counterparties with {ds.name_of(o)}?",
               "Organization", {"organization": o}, gold, cap=60):
            n += 1
        if n >= 20:
            break

    cust = set(customers)

    def ancestors(x, depth=0):
        if depth > 5:
            return set()
        out = set()
        for p in owners_of.get(x, ()):
            out.add(p)
            out |= ancestors(p, depth + 1)
        return out

    deep = [o for o in sorted(org_set) if any(p in org_set for p in owners_of[o])]
    for o in rng.sample(deep, min(20, len(deep))):
        gold = [a for a in ancestors(o) if a in cust]
        add("multi_hop", "ownership_customers",
            f"Which customers are connected to {ds.name_of(o)} through multiple levels of ownership?",
            "Customer", {"organization": o}, gold)

    for prod, pols in product_policies.items():
        add("single_hop", "product_policies", f"Which policies govern the {ds.name_of(prod)} product?",
            "Policy", {"product": prod}, sorted(pols))

    for al, evs in alerts[:20]:
        add("single_hop", "alert_evidence", f"What evidence supports {ds.name_of(al)}?",
            "EvidenceDocument", {"alert": al}, evs)
