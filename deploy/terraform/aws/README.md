# Terraform: AWS EKS reference deployment

Provisions a VPC (3 AZs, private subnets), an EKS cluster with a memory-optimised node group and the
EBS CSI driver, generated secrets (Neo4j password, JWT secret, optional LLM key) and the
`deploy/helm/graphrag` chart, which pulls in the official Neo4j chart.

```bash
cd deploy/terraform/aws
terraform init
terraform apply -var llm_provider=anthropic -var llm_api_key=$ANTHROPIC_API_KEY
$(terraform output -raw kubeconfig_command)
kubectl -n graphrag exec deploy/graphrag-api -- graphrag migrate
kubectl -n graphrag exec deploy/graphrag-api -- graphrag seed
```

CI runs `terraform fmt -check` and `terraform validate` on every push. It does not apply: that
would create billable AWS resources. For AuraDB, skip the Neo4j sub-chart (`neo4j.enabled=false`)
and point `NEO4J_URI` at the `neo4j+s://` Aura endpoint.
