output "cluster_name" {
  value = module.eks.cluster_name
}

output "kubeconfig_command" {
  value = "aws eks update-kubeconfig --region ${var.region} --name ${module.eks.cluster_name}"
}

output "api_service" {
  value = "kubectl -n ${var.name} port-forward svc/${var.name}-api 8000:80"
}
