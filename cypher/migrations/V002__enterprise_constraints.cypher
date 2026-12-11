// V002 - enterprise / aura only: NODE KEY (unique + required) and property type constraints.
// Skipped automatically when NEO4J_EDITION=community.

DROP CONSTRAINT entity_identity IF EXISTS;
CREATE CONSTRAINT entity_key IF NOT EXISTS
FOR (e:Entity) REQUIRE (e.tenant_id, e.id) IS NODE KEY;

DROP CONSTRAINT document_identity IF EXISTS;
CREATE CONSTRAINT document_key IF NOT EXISTS
FOR (d:Document) REQUIRE (d.tenant_id, d.id) IS NODE KEY;

DROP CONSTRAINT chunk_identity IF EXISTS;
CREATE CONSTRAINT chunk_key IF NOT EXISTS
FOR (c:Chunk) REQUIRE (c.tenant_id, c.id) IS NODE KEY;

DROP CONSTRAINT assertion_identity IF EXISTS;
CREATE CONSTRAINT assertion_key IF NOT EXISTS
FOR (a:Assertion) REQUIRE (a.tenant_id, a.id) IS NODE KEY;

CREATE CONSTRAINT entity_name_required IF NOT EXISTS
FOR (e:Entity) REQUIRE e.canonical_name IS NOT NULL;

CREATE CONSTRAINT entity_confidence_type IF NOT EXISTS
FOR (e:Entity) REQUIRE e.confidence IS :: FLOAT;

CREATE CONSTRAINT assertion_confidence_type IF NOT EXISTS
FOR (a:Assertion) REQUIRE a.confidence IS :: FLOAT;
