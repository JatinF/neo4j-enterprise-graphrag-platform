// V001 - identity constraints (all editions)
// IS UNIQUE does not enforce presence; the writer validates required keys and
// V002 (enterprise/aura) upgrades these to NODE KEY.

CREATE CONSTRAINT entity_identity IF NOT EXISTS
FOR (e:Entity) REQUIRE (e.tenant_id, e.id) IS UNIQUE;

CREATE CONSTRAINT document_identity IF NOT EXISTS
FOR (d:Document) REQUIRE (d.tenant_id, d.id) IS UNIQUE;

CREATE CONSTRAINT chunk_identity IF NOT EXISTS
FOR (c:Chunk) REQUIRE (c.tenant_id, c.id) IS UNIQUE;

CREATE CONSTRAINT assertion_identity IF NOT EXISTS
FOR (a:Assertion) REQUIRE (a.tenant_id, a.id) IS UNIQUE;

CREATE CONSTRAINT community_identity IF NOT EXISTS
FOR (c:Community) REQUIRE (c.tenant_id, c.id) IS UNIQUE;

CREATE CONSTRAINT pipeline_run_identity IF NOT EXISTS
FOR (r:PipelineRun) REQUIRE r.id IS UNIQUE;
