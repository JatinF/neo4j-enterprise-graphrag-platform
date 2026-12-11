# Neo4j vs Amazon Neptune: decision framework

A neutral guide for customers evaluating both. Feature sets change quickly: confirm current
capabilities against each vendor's documentation before deciding.

## Characteristics to compare

| Area | Neo4j (AuraDB / Enterprise) | Amazon Neptune (Database / Analytics) |
|---|---|---|
| Data models | Labelled property graph | Property graph and RDF |
| Query languages | Cypher (with GQL alignment) | openCypher, Gremlin, SPARQL |
| Deployment | AuraDB on AWS, Azure and GCP; self-managed anywhere (on-prem, Kubernetes) | AWS-managed only |
| Graph algorithms | Graph Data Science library (large algorithm catalogue, ML pipelines, in-database or Aura Graph Analytics) | Neptune Analytics provides algorithms on an in-memory analytics engine |
| Vector search | Native vector indexes in the database alongside graph data | Vector search available through Neptune Analytics |
| GenAI tooling | neo4j-graphrag Python package; LangChain, LlamaIndex integrations | LangChain and LlamaIndex integrations; AWS Bedrock ecosystem |
| Security | RBAC to property level (Enterprise), SSO | IAM integration, VPC isolation |
| Ecosystem | Bloom, Browser, APOC, connectors (Kafka, Spark), large Cypher community | Tight integration with AWS services |

## Decision guide

Choose **Neo4j** when:
- Cypher skills, GDS algorithms or property-level RBAC are central to the use case.
- Multi-cloud, on-prem or Kubernetes deployment is required.
- One engine should serve transactional graph queries, analytics and vector retrieval together.

Choose **Neptune** when:
- The organisation mandates AWS-native managed services with IAM as the control plane.
- RDF/SPARQL and property graph are both needed on one managed service.
- Gremlin is the existing team standard.

Either works when the workload is a moderate-size property graph on AWS with openCypher-compatible
queries. Then decide on team skills, algorithm needs and operating model.

## How to settle it objectively
Run this repository's benchmark (`graphrag benchmark`) and the PROFILE studies on the customer's own
question set, with each platform's equivalent queries. Compare answer quality, p95 latency, cost per
1k queries (`business-value/tco_calculator.py`) and operational effort.
