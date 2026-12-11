# AuraDB deployment guide

## 1. Create the instance
1. In the Aura console, create an **AuraDB Professional** (or Business Critical for property-level RBAC)
   instance in the customer's cloud and region. Download the credentials file.
2. Note the connection URI: `neo4j+s://<id>.databases.neo4j.io` (TLS is mandatory).

## 2. Configure the platform
```bash
cp .env.aura.example .env
# NEO4J_URI=neo4j+s://<id>.databases.neo4j.io
# NEO4J_USERNAME=neo4j
# NEO4J_PASSWORD=<from credentials file>
# NEO4J_EDITION=aura
```

## 3. Validate the deployment
```bash
python deploy/auradb/connection-validation.py --out results/deployment-validation
AURA_URI=$NEO4J_URI AURA_PASSWORD=$NEO4J_PASSWORD pytest deploy/auradb/integration-tests -q
```
The validation checks connectivity, TLS scheme, version and edition, APOC Core, migrations (NODE KEY and
type constraints included), vector and full-text indexes, an isolated-tenant write/read round trip,
Text2Cypher accuracy on seeded data, and client-to-Aura latency. It writes
`results/deployment-validation/auradb-validation.{json,md}`.

## 4. CI against Aura
Add repository secrets `AURA_URI`, `AURA_USERNAME`, `AURA_PASSWORD`. The `deployment-validation`
workflow then runs the validation script and the integration tests against the live instance on every
push to `main` and uploads the report. The job is skipped (not failed) when the secrets are absent.

## 5. Aura-specific notes
- **GDS:** use Aura Graph Analytics sessions; `graphrag enrich` detects missing in-database GDS and skips.
- **APOC:** APOC Core only. The runtime uses plain Cypher; only optional ER merging uses `apoc.refactor.mergeNodes`.
- **Network:** restrict access with the Aura IP allow-list or private endpoints (Business Critical).
- **RBAC:** property-level `DENY READ` requires a tier with fine-grained access control; otherwise
  rely on the API redaction layer (`security.redact`), which is always on.
- **Backups:** Aura takes scheduled snapshots; test a restore into a separate instance before go-live.
