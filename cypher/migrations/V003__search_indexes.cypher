// V003 - lookup, full-text and vector indexes.
// {{EMBED_DIM}} is substituted by the migration runner from EMBED_DIM.

CREATE INDEX entity_name IF NOT EXISTS
FOR (e:Entity) ON (e.tenant_id, e.canonical_name);

CREATE INDEX entity_type IF NOT EXISTS
FOR (e:Entity) ON (e.tenant_id, e.entity_type);

CREATE INDEX entity_cluster IF NOT EXISTS
FOR (e:Entity) ON (e.resolution_cluster_id);

CREATE INDEX assertion_predicate IF NOT EXISTS
FOR (a:Assertion) ON (a.tenant_id, a.predicate, a.status);

CREATE INDEX document_hash IF NOT EXISTS
FOR (d:Document) ON (d.content_hash);

CREATE INDEX transaction_time IF NOT EXISTS
FOR (t:Transaction) ON (t.tenant_id, t.timestamp);

CREATE FULLTEXT INDEX chunk_text IF NOT EXISTS
FOR (c:Chunk) ON EACH [c.text]
OPTIONS {indexConfig: {`fulltext.analyzer`: 'english'}};

CREATE FULLTEXT INDEX entity_names IF NOT EXISTS
FOR (e:Entity) ON EACH [e.name, e.aliases_text];

CREATE VECTOR INDEX chunk_embedding IF NOT EXISTS
FOR (c:Chunk) ON c.embedding
OPTIONS {indexConfig: {`vector.dimensions`: {{EMBED_DIM}}, `vector.similarity_function`: 'cosine'}};

CREATE VECTOR INDEX entity_embedding IF NOT EXISTS
FOR (e:Entity) ON e.embedding
OPTIONS {indexConfig: {`vector.dimensions`: {{EMBED_DIM}}, `vector.similarity_function`: 'cosine'}};

CREATE VECTOR INDEX community_summary_embedding IF NOT EXISTS
FOR (c:Community) ON c.summary_embedding
OPTIONS {indexConfig: {`vector.dimensions`: {{EMBED_DIM}}, `vector.similarity_function`: 'cosine'}};
