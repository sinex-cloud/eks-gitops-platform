module "vpc" {
  source  = "terraform-aws-modules/vpc/aws"
  version = "6.9.0"

  name = var.cluster_name
  cidr = "10.0.0.0/16"

  azs            = var.availability_zones
  public_subnets = ["10.0.0.0/20", "10.0.16.0/20"]

  enable_nat_gateway      = false
  map_public_ip_on_launch = true

  public_subnet_tags = {
    "kubernetes.io/role/elb" = 1
  }
}
