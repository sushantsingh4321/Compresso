# ---------- Secrets ----------
# Generated values are ephemeral: they go to Secrets Manager and RDS through write-only
# arguments, so they never appear in Terraform state or plans.

ephemeral "random_password" "db" {
  length  = 40
  special = false
}

ephemeral "random_password" "session" {
  length  = 64
  special = false
}

ephemeral "random_password" "credentials" {
  length  = 64
  special = false
}

resource "aws_kms_key" "app" {
  description             = "${local.name} secrets, database and logs"
  enable_key_rotation     = true
  deletion_window_in_days = 30
}

resource "aws_kms_alias" "app" {
  name          = "alias/${local.name}"
  target_key_id = aws_kms_key.app.key_id
}

resource "aws_secretsmanager_secret" "db_password" {
  name       = "${var.project}/${var.environment}/db-password"
  kms_key_id = aws_kms_key.app.arn
}

resource "aws_secretsmanager_secret_version" "db_password" {
  secret_id                = aws_secretsmanager_secret.db_password.id
  secret_string_wo         = ephemeral.random_password.db.result
  secret_string_wo_version = var.db_password_version
}

resource "aws_secretsmanager_secret" "session" {
  name       = "${var.project}/${var.environment}/session-secret"
  kms_key_id = aws_kms_key.app.arn
}

resource "aws_secretsmanager_secret_version" "session" {
  secret_id                = aws_secretsmanager_secret.session.id
  secret_string_wo         = ephemeral.random_password.session.result
  secret_string_wo_version = var.session_secret_version
}

# Master secret that encrypts users' own provider keys (bring your own key). Written once:
# Terraform never replaces it, because stored keys could no longer be read. Rotation is a
# manual, two-step operator task (docs/security/provider-keys.md).
resource "aws_secretsmanager_secret" "credentials" {
  name       = "${var.project}/${var.environment}/credentials-secret"
  kms_key_id = aws_kms_key.app.arn
}

resource "aws_secretsmanager_secret_version" "credentials" {
  secret_id                = aws_secretsmanager_secret.credentials.id
  secret_string_wo         = ephemeral.random_password.credentials.result
  secret_string_wo_version = 1
}

# Optional integrations. Terraform creates the secret with empty values; operators fill
# them in (docs/deployment/README.md) and Terraform leaves their edits alone.
resource "aws_secretsmanager_secret" "integrations" {
  name       = "${var.project}/${var.environment}/integrations"
  kms_key_id = aws_kms_key.app.arn
}

resource "aws_secretsmanager_secret_version" "integrations" {
  secret_id = aws_secretsmanager_secret.integrations.id
  secret_string = jsonencode({
    ANTHROPIC_API_KEY          = ""
    OAUTH_GOOGLE_CLIENT_ID     = ""
    OAUTH_GOOGLE_CLIENT_SECRET = ""
    OAUTH_GITHUB_CLIENT_ID     = ""
    OAUTH_GITHUB_CLIENT_SECRET = ""
  })
  lifecycle {
    ignore_changes = [secret_string]
  }
}

# ---------- PostgreSQL ----------

resource "aws_db_subnet_group" "this" {
  name       = local.name
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_parameter_group" "this" {
  name   = "${local.name}-pg${var.db_engine_version}"
  family = "postgres${var.db_engine_version}"
  parameter {
    name  = "rds.force_ssl"
    value = "1"
  }
  parameter {
    name  = "log_min_duration_statement"
    value = "1000"
  }
}

resource "aws_db_instance" "this" {
  identifier                          = local.name
  engine                              = "postgres"
  engine_version                      = var.db_engine_version
  instance_class                      = var.db_instance_class
  allocated_storage                   = var.db_allocated_storage
  max_allocated_storage               = var.db_allocated_storage * 4
  storage_type                        = "gp3"
  storage_encrypted                   = true
  kms_key_id                          = aws_kms_key.app.arn
  db_name                             = "compresso"
  username                            = "compresso"
  password_wo                         = ephemeral.random_password.db.result
  password_wo_version                 = var.db_password_version
  db_subnet_group_name                = aws_db_subnet_group.this.name
  vpc_security_group_ids              = [aws_security_group.db.id]
  parameter_group_name                = aws_db_parameter_group.this.name
  multi_az                            = var.db_multi_az
  publicly_accessible                 = false
  backup_retention_period             = 14
  backup_window                       = "02:00-02:30"
  maintenance_window                  = "sun:04:00-sun:04:30"
  auto_minor_version_upgrade          = true
  copy_tags_to_snapshot               = true
  deletion_protection                 = var.deletion_protection
  skip_final_snapshot                 = !var.deletion_protection
  final_snapshot_identifier           = var.deletion_protection ? "${local.name}-final" : null
  performance_insights_enabled        = true
  iam_database_authentication_enabled = false
  enabled_cloudwatch_logs_exports     = ["postgresql"]
}

# ---------- Redis-compatible rate-limit store ----------

resource "aws_elasticache_subnet_group" "this" {
  name       = local.name
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_elasticache_replication_group" "this" {
  replication_group_id       = local.name
  description                = "Compresso shared rate limits"
  engine                     = "valkey"
  engine_version             = "8.0"
  node_type                  = var.redis_node_type
  num_cache_clusters         = 2
  automatic_failover_enabled = true
  multi_az_enabled           = true
  subnet_group_name          = aws_elasticache_subnet_group.this.name
  security_group_ids         = [aws_security_group.redis.id]
  at_rest_encryption_enabled = true
  kms_key_id                 = aws_kms_key.app.arn
  transit_encryption_enabled = true
  port                       = 6379
  apply_immediately          = false
}
