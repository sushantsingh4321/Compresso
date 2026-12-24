resource "aws_ecs_cluster" "this" {
  name = local.name
  setting {
    name  = "containerInsights"
    value = "enhanced"
  }
}

resource "aws_cloudwatch_log_group" "app" {
  for_each          = toset(["api", "web", "migrate", "maintenance"])
  name              = "/${var.project}/${var.environment}/${each.key}"
  retention_in_days = var.log_retention_days
}

# ---------- IAM ----------

data "aws_iam_policy_document" "ecs_tasks_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["ecs-tasks.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "execution" {
  name               = "${local.name}-ecs-execution"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

resource "aws_iam_role_policy_attachment" "execution" {
  role       = aws_iam_role.execution.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AmazonECSTaskExecutionRolePolicy"
}

resource "aws_iam_role_policy" "execution_secrets" {
  name = "read-app-secrets"
  role = aws_iam_role.execution.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = ["secretsmanager:GetSecretValue"]
        Resource = [
          aws_secretsmanager_secret.db_password.arn,
          aws_secretsmanager_secret.session.arn,
          aws_secretsmanager_secret.credentials.arn,
          aws_secretsmanager_secret.integrations.arn,
        ]
      },
      {
        Effect   = "Allow"
        Action   = ["kms:Decrypt"]
        Resource = [aws_kms_key.app.arn]
      },
    ]
  })
}

# The application makes no AWS API calls; its task role has no permissions.
resource "aws_iam_role" "task" {
  name               = "${local.name}-ecs-task"
  assume_role_policy = data.aws_iam_policy_document.ecs_tasks_assume.json
}

# ---------- Task definitions ----------

locals {
  api_image = "${aws_ecr_repository.this["api"].repository_url}:${var.image_tag}"
  web_image = "${aws_ecr_repository.this["web"].repository_url}:${var.image_tag}"

  api_environment = [
    { name = "COMPRESSO_ENVIRONMENT", value = var.environment },
    { name = "COMPRESSO_DATABASE_URL", value = "postgresql+asyncpg://compresso@${aws_db_instance.this.address}:${aws_db_instance.this.port}/compresso?ssl=require" },
    { name = "COMPRESSO_REDIS_URL", value = "rediss://${aws_elasticache_replication_group.this.primary_endpoint_address}:6379/0" },
    { name = "COMPRESSO_PUBLIC_WEB_URL", value = local.origin },
    { name = "COMPRESSO_ALLOWED_ORIGINS", value = local.origin },
    { name = "COMPRESSO_SESSION_COOKIE_SECURE", value = "true" },
    { name = "COMPRESSO_HSTS", value = "true" },
    { name = "COMPRESSO_LOG_JSON", value = "true" },
    { name = "COMPRESSO_TOKENIZER_AUTO_DOWNLOAD", value = "false" },
    { name = "COMPRESSO_SIGNUP_MODE", value = var.signup_mode },
    { name = "COMPRESSO_SUPPORT_EMAIL", value = var.support_email },
    # The load balancer's nodes live in the VPC; only their X-Forwarded-For is trusted.
    { name = "FORWARDED_ALLOW_IPS", value = var.vpc_cidr },
  ]

  integrations = aws_secretsmanager_secret.integrations.arn
  api_secrets = [
    { name = "COMPRESSO_DATABASE_PASSWORD", valueFrom = aws_secretsmanager_secret.db_password.arn },
    { name = "COMPRESSO_SESSION_SECRET", valueFrom = aws_secretsmanager_secret.session.arn },
    { name = "COMPRESSO_CREDENTIALS_SECRET", valueFrom = aws_secretsmanager_secret.credentials.arn },
    { name = "COMPRESSO_ANTHROPIC_API_KEY", valueFrom = "${local.integrations}:ANTHROPIC_API_KEY::" },
    { name = "COMPRESSO_OAUTH_GOOGLE_CLIENT_ID", valueFrom = "${local.integrations}:OAUTH_GOOGLE_CLIENT_ID::" },
    { name = "COMPRESSO_OAUTH_GOOGLE_CLIENT_SECRET", valueFrom = "${local.integrations}:OAUTH_GOOGLE_CLIENT_SECRET::" },
    { name = "COMPRESSO_OAUTH_GITHUB_CLIENT_ID", valueFrom = "${local.integrations}:OAUTH_GITHUB_CLIENT_ID::" },
    { name = "COMPRESSO_OAUTH_GITHUB_CLIENT_SECRET", valueFrom = "${local.integrations}:OAUTH_GITHUB_CLIENT_SECRET::" },
  ]

  api_container = {
    name                   = "api"
    image                  = local.api_image
    essential              = true
    environment            = local.api_environment
    secrets                = local.api_secrets
    portMappings           = [{ containerPort = 8000, protocol = "tcp" }]
    readonlyRootFilesystem = false
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.app["api"].name
        awslogs-region        = var.region
        awslogs-stream-prefix = "api"
      }
    }
  }
}

resource "aws_ecs_task_definition" "api" {
  family                   = "${local.name}-api"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.api_cpu
  memory                   = var.api_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }
  container_definitions = jsonencode([local.api_container])
}

resource "aws_ecs_task_definition" "migrate" {
  family                   = "${local.name}-migrate"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 512
  memory                   = 1024
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }
  container_definitions = jsonencode([merge(local.api_container, {
    name         = "migrate"
    command      = ["alembic", "upgrade", "head"]
    portMappings = []
    logConfiguration = merge(local.api_container.logConfiguration, {
      options = merge(local.api_container.logConfiguration.options, {
        awslogs-group         = aws_cloudwatch_log_group.app["migrate"].name
        awslogs-stream-prefix = "migrate"
      })
    })
  })])
}

resource "aws_ecs_task_definition" "maintenance" {
  family                   = "${local.name}-maintenance"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }
  container_definitions = jsonencode([merge(local.api_container, {
    name         = "maintenance"
    command      = ["python", "-m", "scripts.maintenance"]
    portMappings = []
    logConfiguration = merge(local.api_container.logConfiguration, {
      options = merge(local.api_container.logConfiguration.options, {
        awslogs-group         = aws_cloudwatch_log_group.app["maintenance"].name
        awslogs-stream-prefix = "maintenance"
      })
    })
  })])
}

resource "aws_ecs_task_definition" "web" {
  family                   = "${local.name}-web"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = var.web_cpu
  memory                   = var.web_memory
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = aws_iam_role.task.arn
  runtime_platform {
    operating_system_family = "LINUX"
    cpu_architecture        = "X86_64"
  }
  container_definitions = jsonencode([{
    name         = "web"
    image        = local.web_image
    essential    = true
    portMappings = [{ containerPort = 3000, protocol = "tcp" }]
    environment = [
      { name = "COMPRESSO_HSTS", value = "true" },
      { name = "HOSTNAME", value = "0.0.0.0" },
    ]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        awslogs-group         = aws_cloudwatch_log_group.app["web"].name
        awslogs-region        = var.region
        awslogs-stream-prefix = "web"
      }
    }
  }])
}

# ---------- Services ----------

resource "aws_ecs_service" "api" {
  name                              = "api"
  cluster                           = aws_ecs_cluster.this.id
  task_definition                   = aws_ecs_task_definition.api.arn
  desired_count                     = var.api_min_count
  launch_type                       = "FARGATE"
  health_check_grace_period_seconds = 60
  enable_execute_command            = false
  network_configuration {
    subnets          = aws_subnet.private[*].id
    security_groups  = [aws_security_group.api.id]
    assign_public_ip = false
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.api.arn
    container_name   = "api"
    container_port   = 8000
  }
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  # CI registers new revisions on deploy (infrastructure/aws/deploy.sh).
  lifecycle {
    ignore_changes = [task_definition, desired_count]
  }
  depends_on = [aws_lb_listener_rule.api]
}

resource "aws_ecs_service" "web" {
  name                              = "web"
  cluster                           = aws_ecs_cluster.this.id
  task_definition                   = aws_ecs_task_definition.web.arn
  desired_count                     = var.web_min_count
  launch_type                       = "FARGATE"
  health_check_grace_period_seconds = 30
  network_configuration {
    subnets          = aws_subnet.private[*].id
    security_groups  = [aws_security_group.web.id]
    assign_public_ip = false
  }
  load_balancer {
    target_group_arn = aws_lb_target_group.web.arn
    container_name   = "web"
    container_port   = 3000
  }
  deployment_circuit_breaker {
    enable   = true
    rollback = true
  }
  lifecycle {
    ignore_changes = [task_definition, desired_count]
  }
  depends_on = [aws_lb_listener.https]
}

# ---------- Autoscaling ----------

resource "aws_appautoscaling_target" "service" {
  for_each = {
    api = { min = var.api_min_count, max = var.api_max_count, name = aws_ecs_service.api.name }
    web = { min = var.web_min_count, max = var.web_max_count, name = aws_ecs_service.web.name }
  }
  service_namespace  = "ecs"
  resource_id        = "service/${aws_ecs_cluster.this.name}/${each.value.name}"
  scalable_dimension = "ecs:service:DesiredCount"
  min_capacity       = each.value.min
  max_capacity       = each.value.max
}

resource "aws_appautoscaling_policy" "cpu" {
  for_each           = aws_appautoscaling_target.service
  name               = "${local.name}-${each.key}-cpu"
  policy_type        = "TargetTrackingScaling"
  service_namespace  = each.value.service_namespace
  resource_id        = each.value.resource_id
  scalable_dimension = each.value.scalable_dimension
  target_tracking_scaling_policy_configuration {
    target_value       = 60
    scale_in_cooldown  = 300
    scale_out_cooldown = 60
    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
  }
}

# ---------- Scheduled maintenance ----------

data "aws_iam_policy_document" "scheduler_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["scheduler.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "scheduler" {
  name               = "${local.name}-scheduler"
  assume_role_policy = data.aws_iam_policy_document.scheduler_assume.json
}

resource "aws_iam_role_policy" "scheduler" {
  role = aws_iam_role.scheduler.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = ["ecs:RunTask"]
        Resource = ["${aws_ecs_task_definition.maintenance.arn_without_revision}:*"]
      },
      {
        Effect   = "Allow"
        Action   = ["iam:PassRole"]
        Resource = [aws_iam_role.execution.arn, aws_iam_role.task.arn]
      },
    ]
  })
}

resource "aws_scheduler_schedule" "maintenance" {
  name                = "${local.name}-maintenance"
  schedule_expression = var.maintenance_schedule
  flexible_time_window {
    mode = "OFF"
  }
  target {
    arn      = aws_ecs_cluster.this.arn
    role_arn = aws_iam_role.scheduler.arn
    ecs_parameters {
      # Family without revision: always the latest revision registered by deploys.
      task_definition_arn = aws_ecs_task_definition.maintenance.arn_without_revision
      launch_type         = "FARGATE"
      network_configuration {
        subnets          = aws_subnet.private[*].id
        security_groups  = [aws_security_group.api.id]
        assign_public_ip = false
      }
    }
    retry_policy {
      maximum_retry_attempts = 2
    }
  }
}
