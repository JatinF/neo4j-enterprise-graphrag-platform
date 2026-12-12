#!/usr/bin/env bash
# Run after validate.sh: install metrics-server, apply load and record the autoscaler.
set -euo pipefail
NS=graphrag
kubectl apply -f https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml
kubectl -n kube-system patch deployment metrics-server --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args/-","value":"--kubelet-insecure-tls"}]'
kubectl -n kube-system rollout status deployment/metrics-server --timeout=300s
kubectl -n $NS patch hpa graphrag-api --type=merge -p '{"spec":{"maxReplicas":5}}'
for i in $(seq 1 40); do
  kubectl -n $NS get hpa graphrag-api -o jsonpath='{.status.currentMetrics[0].resource.current.averageUtilization}' \
    | grep -q '[0-9]' && break
  sleep 10
done
TOKEN=$(kubectl -n $NS exec deploy/graphrag-api -- graphrag token --role analyst)
kubectl -n $NS create configmap loadgen --from-file=deploy/kind/loadgen.py
kubectl -n $NS run loadgen --image=graphrag-platform:ci --restart=Never --overrides="$(python3 - "$TOKEN" <<'PY'
import json, sys
print(json.dumps({"spec": {
    "volumes": [{"name": "s", "configMap": {"name": "loadgen"}}],
    "containers": [{"name": "loadgen", "image": "graphrag-platform:ci", "command": ["python", "/s/loadgen.py"],
                    "env": [{"name": "TOKEN", "value": sys.argv[1].strip()}],
                    "volumeMounts": [{"name": "s", "mountPath": "/s"}]}]}}))
PY
)"
kubectl -n $NS wait --for=condition=Ready pod/loadgen --timeout=120s
python3 deploy/kind/autoscale.py
