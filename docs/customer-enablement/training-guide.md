# Customer training guide

## End users (analysts, researchers): 60 min
- **Ask well:** name the entity exactly as it appears ("Medication X", "Risk Alert Y"); ask one
  relationship question at a time.
- **Read the answer:** check `groundedness`, open citations, and look at the evidence subgraph. "Insufficient
  evidence" is a valid answer, not a failure.
- **Choose a strategy:** `auto` by default; `vector`/`hybrid` for exploratory reading; never treat
  a vector answer as a complete list.
- **Report issues:** copy the `audit_id` from the response into the feedback channel.

## Power users and data stewards: 2 h
- Entity pages (`/v1/entities`), aliases and the resolution review queue.
- Interpreting the Cypher inspector; requesting a new template for a recurring question.
- Data quality signals: SHACL shapes, pipeline runs, duplicate checks.

## Administrators and operators: 3 h
- Roles and tenancy (`security.py`, `cypher/security/rbac_enterprise.cypher`), token issuance via IdP.
- Deployment (`deploy/helm`, `deploy/terraform/aws`), migrations, backups, Aura specifics.
- Monitoring (`/metrics`, audit log), run-book (`../playbooks/operational-troubleshooting.md`).
- Quality gates: benchmark, unseen-question and LLM evaluations in CI; when to block a release.

## Certification checklist
- [ ] User can answer three multi-hop questions and verify each with citations
- [ ] Steward can resolve a duplicate and add an alias
- [ ] Admin can rotate a secret, run migrations and read a PROFILE plan
