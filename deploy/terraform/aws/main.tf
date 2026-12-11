provider "aws" {
  region = var.region
}

data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  azs  = slice(data.aws_availability_zones.available.names, 0, 3)
  tags = { project = var.name, managed-by = "terraform" }
}

module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "~> 5.13"

  name               = "${var.name}-vpc"
  cidr               = "10.40.0.0/16"
  azs                = local.azs
  private_subnets    = ["10.40.1.0/24", "10.40.2.0/24", "10.40.3.0/24"]
  public_subnets     = ["10.40.101.0/24", "10.40.102.0/24", "10.40.103.0/24"]
  enable_nat_gateway = true
  single_nat_gateway = true

  private_subnet_tags = { "kubernetes.io/role/internal-elb" = 1 }
  public_subnet_tags  = { "kubernetes.io/role/elb" = 1 }
  tags                = local.tags
}

module "eks" {
  source  = "terraform-aws-modules/eks/aws"
  version = "~> 20.24"

  cluster_name                             = "${var.name}-eks"
  cluster_version                          = var.cluster_version
  vpc_id                                   = module.vpc.vpc_id
  subnet_ids                               = module.vpc.private_subnets
  cluster_endpoint_public_access           = true
  enable_cluster_creator_admin_permissions = true

  cluster_addons = {
    aws-ebs-csi-driver = { most_recent = true }
    coredns            = { most_recent = true }
    kube-proxy         = { most_recent = true }
    vpc-cni            = { most_recent = true }
  }

  eks_managed_node_groups = {
    graph = {
      instance_types = [var.node_instance_type]
      min_size       = var.node_count
      max_size       = var.node_count + 2
      desired_size   = var.node_count
      iam_role_additional_policies = {
        ebs = "arn:aws:iam::aws:policy/service-role/AmazonEBSCSIDriverPolicy"
      }
    }
  }
  tags = local.tags
}

data "aws_eks_cluster_auth" "this" {
  name = module.eks.cluster_name
}

provider "kubernetes" {
  host                   = module.eks.cluster_endpoint
  cluster_ca_certificate = base64decode(module.eks.cluster_certificate_authority_data)
  token                  = data.aws_eks_cluster_auth.this.token
}

provider "helm" {
  kubernetes {
    host                   = module.eks.cluster_endpoint
    cluster_ca_certificate = base64decode(module.eks.cluster_certificate_authority_data)
    token                  = data.aws_eks_cluster_auth.this.token
  }
}

resource "random_password" "neo4j" {
  length  = 24
  special = false
}

resource "random_password" "jwt" {
  length  = 48
  special = false
}

resource "kubernetes_namespace" "graphrag" {
  metadata { name = var.name }
}

resource "kubernetes_secret" "graphrag" {
  metadata {
    name      = "graphrag-secrets"
    namespace = kubernetes_namespace.graphrag.metadata[0].name
  }
  data = {
    NEO4J_PASSWORD    = random_password.neo4j.result
    JWT_SECRET        = random_password.jwt.result
    ANTHROPIC_API_KEY = var.llm_provider == "anthropic" ? var.llm_api_key : ""
    OPENAI_API_KEY    = var.llm_provider == "openai" ? var.llm_api_key : ""
  }
}

resource "helm_release" "graphrag" {
  name              = var.name
  namespace         = kubernetes_namespace.graphrag.metadata[0].name
  chart             = "${path.module}/../../helm/graphrag"
  dependency_update = true
  timeout           = 900

  values = [yamlencode({
    image          = { repository = var.image_repository, tag = var.image_tag }
    existingSecret = kubernetes_secret.graphrag.metadata[0].name
    env = {
      NEO4J_URI     = "neo4j://graphrag-neo4j:7687"
      NEO4J_EDITION = "enterprise"
      LLM_PROVIDER  = var.llm_provider
    }
    neo4j = {
      enabled = true
      neo4j   = { name = "graphrag-neo4j", password = random_password.neo4j.result }
    }
  })]
}
