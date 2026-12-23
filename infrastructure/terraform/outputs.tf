output "url" {
  value = local.origin
}

output "load_balancer_dns_name" {
  value = aws_lb.this.dns_name
}

output "ecr_repositories" {
  value = { for k, r in aws_ecr_repository.this : k => r.repository_url }
}

output "cluster" {
  value = aws_ecs_cluster.this.name
}

output "services" {
  value = { api = aws_ecs_service.api.name, web = aws_ecs_service.web.name }
}

output "task_families" {
  value = {
    api         = aws_ecs_task_definition.api.family
    web         = aws_ecs_task_definition.web.family
    migrate     = aws_ecs_task_definition.migrate.family
    maintenance = aws_ecs_task_definition.maintenance.family
  }
}

# For `aws ecs run-task` (migrations, set_admin).
output "task_network" {
  value = {
    subnets         = aws_subnet.private[*].id
    security_groups = [aws_security_group.api.id]
  }
}

output "integrations_secret_arn" {
  description = "Fill in ANTHROPIC_API_KEY and OAuth values here, then redeploy."
  value       = aws_secretsmanager_secret.integrations.arn
}

output "oauth_redirect_uris" {
  value = {
    google = "${local.origin}/api/v1/auth/oauth/google/callback"
    github = "${local.origin}/api/v1/auth/oauth/github/callback"
  }
}
