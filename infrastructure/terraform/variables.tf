variable "project" {
  description = "Name prefix for every resource."
  type        = string
  default     = "compresso"
}

variable "environment" {
  description = "staging or production."
  type        = string
  validation {
    condition     = contains(["staging", "production"], var.environment)
    error_message = "environment must be staging or production."
  }
}

variable "region" {
  description = "AWS region, e.g. eu-west-1."
  type        = string
}

variable "domain_name" {
  description = "Public hostname for the app, e.g. app.example.com."
  type        = string
}

variable "hosted_zone_id" {
  description = "Route 53 public hosted zone that contains domain_name (used for the certificate and the alias record)."
  type        = string
}

variable "image_tag" {
  description = "Image tag deployed when Terraform creates the task definitions. Later deploys register new revisions from CI."
  type        = string
  default     = "bootstrap"
}

variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "single_nat_gateway" {
  description = "One NAT gateway for both AZs (cheaper, not AZ-redundant)."
  type        = bool
  default     = false
}

variable "api_cpu" {
  type    = number
  default = 1024
}

variable "api_memory" {
  description = "MiB. Tokenizers are loaded in memory; 2048 is the tested minimum."
  type        = number
  default     = 2048
}

variable "web_cpu" {
  type    = number
  default = 512
}

variable "web_memory" {
  type    = number
  default = 1024
}

variable "api_min_count" {
  type    = number
  default = 2
}

variable "api_max_count" {
  type    = number
  default = 6
}

variable "web_min_count" {
  type    = number
  default = 2
}

variable "web_max_count" {
  type    = number
  default = 6
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.medium"
}

variable "db_engine_version" {
  description = "PostgreSQL major version."
  type        = string
  default     = "17"
}

variable "db_allocated_storage" {
  description = "GiB."
  type        = number
  default     = 50
}

variable "db_multi_az" {
  type    = bool
  default = true
}

variable "db_password_version" {
  description = "Increase to generate and apply a new database password (the password is never stored in Terraform state)."
  type        = number
  default     = 1
}

variable "session_secret_version" {
  description = "Increase to rotate the session secret. Signs everyone out."
  type        = number
  default     = 1
}

variable "redis_node_type" {
  type    = string
  default = "cache.t4g.small"
}

variable "log_retention_days" {
  type    = number
  default = 30
}

variable "deletion_protection" {
  description = "Protect the database and load balancer from deletion."
  type        = bool
  default     = true
}

variable "alarm_email" {
  description = "Optional address subscribed to alarm notifications (must confirm the subscription)."
  type        = string
  default     = ""
}

variable "maintenance_schedule" {
  description = "When scripts.maintenance runs (EventBridge Scheduler expression, UTC)."
  type        = string
  default     = "cron(30 3 * * ? *)"
}

variable "signup_mode" {
  description = "\"invite\": new accounts need an invitation from an administrator (private beta). \"open\": anyone can sign up."
  type        = string
  default     = "invite"

  validation {
    condition     = contains(["invite", "open"], var.signup_mode)
    error_message = "signup_mode must be \"invite\" or \"open\"."
  }
}

variable "support_email" {
  description = "Support address shown on the Support and Privacy pages. Empty: none is shown."
  type        = string
  default     = ""
}
