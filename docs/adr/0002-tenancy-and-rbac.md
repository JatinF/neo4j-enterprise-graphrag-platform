# ADR 0002: Tenancy by property, defence-in-depth RBAC

**Decision.** Every node and relationship carries `tenant_id`; identity constraints are composite
`(tenant_id, id)`. Every query, including generated Cypher, must bind `$tenant` (guardrail
`TENANT_SCOPE`). Restricted properties are denied in Neo4j Enterprise RBAC
(`cypher/security/rbac_enterprise.cypher`) *and* redacted by the API (`security.redact`) so
Community-edition deployments get the same guarantee.

**Alternative.** Database-per-tenant (Enterprise multi-database) gives stronger isolation and is
recommended for regulated customers with few large tenants; the API maps tenant → database.
