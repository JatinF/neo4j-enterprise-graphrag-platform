// Neo4j Enterprise / AuraDB Business Critical RBAC mirroring security.ROLES.
// Run as an admin against the system database. Not applicable to Community edition,
// where the API enforces the same rules (security.redact + read-only routing).

CREATE ROLE graphrag_viewer IF NOT EXISTS;
GRANT ACCESS ON DATABASE neo4j TO graphrag_viewer;
GRANT MATCH {*} ON GRAPH neo4j TO graphrag_viewer;
DENY READ {license_number} ON GRAPH neo4j NODES Provider TO graphrag_viewer;
DENY READ {tax_id_hash, date_of_birth} ON GRAPH neo4j NODES Customer TO graphrag_viewer;
DENY READ {iban_hash} ON GRAPH neo4j NODES Account TO graphrag_viewer;

// Text2Cypher executes as this role: read-only, no restricted properties.
CREATE ROLE graphrag_text2cypher IF NOT EXISTS AS COPY OF graphrag_viewer;
DENY EXECUTE PROCEDURE dbms.* ON DBMS TO graphrag_text2cypher;
DENY EXECUTE PROCEDURE apoc.* ON DBMS TO graphrag_text2cypher;
GRANT EXECUTE PROCEDURE db.index.* ON DBMS TO graphrag_text2cypher;

// Investigators may read restricted finance properties.
CREATE ROLE graphrag_investigator IF NOT EXISTS;
GRANT ACCESS ON DATABASE neo4j TO graphrag_investigator;
GRANT MATCH {*} ON GRAPH neo4j TO graphrag_investigator;

// Ingestion service account: writes, no admin.
CREATE ROLE graphrag_ingest IF NOT EXISTS;
GRANT ACCESS ON DATABASE neo4j TO graphrag_ingest;
GRANT MATCH {*} ON GRAPH neo4j TO graphrag_ingest;
GRANT WRITE ON GRAPH neo4j TO graphrag_ingest;
GRANT NAME MANAGEMENT ON DATABASE neo4j TO graphrag_ingest;
GRANT INDEX MANAGEMENT ON DATABASE neo4j TO graphrag_ingest;
GRANT CONSTRAINT MANAGEMENT ON DATABASE neo4j TO graphrag_ingest;
