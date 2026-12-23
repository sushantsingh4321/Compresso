data "aws_availability_zones" "available" {
  state = "available"
}

data "aws_caller_identity" "current" {}

locals {
  name   = "${var.project}-${var.environment}"
  azs    = slice(data.aws_availability_zones.available.names, 0, 2)
  origin = "https://${var.domain_name}"

  public_subnets  = [for i, _ in local.azs : cidrsubnet(var.vpc_cidr, 8, i)]
  private_subnets = [for i, _ in local.azs : cidrsubnet(var.vpc_cidr, 8, i + 10)]
}
