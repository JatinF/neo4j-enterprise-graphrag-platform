variable "region" {
  type    = string
  default = "us-east-1"
}

variable "name" {
  type    = string
  default = "graphrag"
}

variable "cluster_version" {
  type    = string
  default = "1.31"
}

variable "node_instance_type" {
  description = "Neo4j needs memory: r6i/r7i families are a good fit for page cache."
  type        = string
  default     = "r6i.xlarge"
}

variable "node_count" {
  type    = number
  default = 3
}

variable "image_repository" {
  type    = string
  default = "ghcr.io/jatinf/neo4j-enterprise-graphrag-platform"
}

variable "image_tag" {
  type    = string
  default = "latest"
}

variable "llm_provider" {
  description = "none | anthropic | openai | ollama"
  type        = string
  default     = "none"
}

variable "llm_api_key" {
  description = "Provider key, stored only in a Kubernetes Secret. Prefer External Secrets in production."
  type        = string
  default     = ""
  sensitive   = true
}
