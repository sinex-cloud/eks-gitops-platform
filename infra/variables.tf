variable "region" {
  description = "AWS region. eu-north-1 is the only region this account may use."
  type        = string
  default     = "eu-north-1"
}

variable "cluster_name" {
  description = "Name of the EKS cluster."
  type        = string
  default     = "gitops-eks"
}

variable "availability_zones" {
  description = "Two availability zones for the subnets and nodes."
  type        = list(string)
  default     = ["eu-north-1a", "eu-north-1b"]
}
