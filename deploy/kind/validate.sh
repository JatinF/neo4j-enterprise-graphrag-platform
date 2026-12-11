#!/usr/bin/env bash
# Deploy the Helm chart (API + official Neo4j chart) to a kind cluster and run smoke tests.
set -euo pipefail
NS=graphrag
PW=ci-password-123
docker build -t graphrag-platform:ci .
kind load docker-image graphrag-platform:ci --name "${KIND_CLUSTER:-chart-testing}"
kubectl create namespace $NS
kubectl -n $NS create secret generic graphrag-secrets \
  --from-literal=NEO4J_PASSWORD=$PW --from-literal=JWT_SECRET=ci-jwt-secret
helm repo add neo4j https://helm.neo4j.com/neo4j >/dev/null
helm dependency build deploy/helm/graphrag
helm lint deploy/helm/graphrag
helm install graphrag deploy/helm/graphrag -n $NS \
  --set image.repository=graphrag-platform --set image.tag=ci --set replicas=1 \
  --set autoscaling.minReplicas=1 \
  --set env.NEO4J_EDITION=community \
  --set neo4j.neo4j.edition=community --set neo4j.neo4j.password=$PW \
  --set neo4j.neo4j.resources.cpu=1 --set neo4j.neo4j.resources.memory=2Gi
echo "waiting for Neo4j pod"
kubectl -n $NS wait --for=condition=Ready pod -l app=graphrag-neo4j --timeout=900s || \
  kubectl -n $NS wait --for=condition=Ready pod -l helm.neo4j.com/instance=graphrag-neo4j --timeout=600s
SVC=$(kubectl -n $NS get svc -o json | python3 -c "
import json,sys
svcs=json.load(sys.stdin)['items']
c=[s['metadata']['name'] for s in svcs if s['spec'].get('type')=='ClusterIP'
   and any(p.get('port')==7687 for p in s['spec'].get('ports',[])) and 'admin' not in s['metadata']['name']]
print(sorted(c, key=len)[0])")
echo "Neo4j bolt service: $SVC"
helm upgrade graphrag deploy/helm/graphrag -n $NS --reuse-values --set env.NEO4J_URI=neo4j://$SVC:7687
kubectl -n $NS rollout status deploy/graphrag-api --timeout=300s
kubectl -n $NS exec deploy/graphrag-api -- graphrag migrate
kubectl -n $NS exec deploy/graphrag-api -- graphrag seed --scale 0.2
TOKEN=$(kubectl -n $NS exec deploy/graphrag-api -- graphrag token --role analyst)
kubectl -n $NS port-forward svc/graphrag-api 8000:80 >/tmp/pf.log 2>&1 &
sleep 5
mkdir -p results/deployment-validation
kubectl -n $NS get pods -o wide > results/deployment-validation/kind-pods.txt
helm -n $NS status graphrag > results/deployment-validation/kind-helm-status.txt
TOKEN=$TOKEN python3 deploy/kind/smoke.py --out results/deployment-validation
