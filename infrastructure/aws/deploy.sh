#!/usr/bin/env bash
# Deploy new images to an environment created by infrastructure/terraform.
#
#   PREFIX=compresso-production API_IMAGE=<uri>:<tag> WEB_IMAGE=<uri>:<tag> \
#     infrastructure/aws/deploy.sh
#
# 1. Registers new revisions of the migrate, maintenance, api and web task definitions
#    with the new images (everything else is copied from the current revision).
# 2. Runs database migrations and stops if they fail.
# 3. Points the api and web services at the new revisions and waits until they are
#    stable. A failing deployment is rolled back by the ECS circuit breaker.
set -euo pipefail

: "${PREFIX:?PREFIX is required, e.g. compresso-production}"
: "${API_IMAGE:?API_IMAGE is required}"
: "${WEB_IMAGE:?WEB_IMAGE is required}"
CLUSTER="${CLUSTER:-$PREFIX}"

register() {
  # register <family> <image> -> prints the new task definition ARN
  local family="$1" image="$2"
  aws ecs describe-task-definition --task-definition "$family" --query taskDefinition --output json |
    jq --arg image "$image" '
      del(.taskDefinitionArn, .revision, .status, .requiresAttributes, .compatibilities,
          .registeredAt, .registeredBy, .deregisteredAt)
      | .containerDefinitions[0].image = $image' >"$tmp/$family.json"
  aws ecs register-task-definition --cli-input-json "file://$tmp/$family.json" \
    --query taskDefinition.taskDefinitionArn --output text
}

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

echo "Registering task definitions"
migrate_arn="$(register "$PREFIX-migrate" "$API_IMAGE")"
register "$PREFIX-maintenance" "$API_IMAGE" >/dev/null
api_arn="$(register "$PREFIX-api" "$API_IMAGE")"
web_arn="$(register "$PREFIX-web" "$WEB_IMAGE")"

echo "Running migrations ($migrate_arn)"
network="$(aws ecs describe-services --cluster "$CLUSTER" --services api \
  --query 'services[0].networkConfiguration' --output json)"
task_arn="$(aws ecs run-task --cluster "$CLUSTER" --launch-type FARGATE \
  --task-definition "$migrate_arn" --network-configuration "$network" \
  --started-by deploy --query 'tasks[0].taskArn' --output text)"
aws ecs wait tasks-stopped --cluster "$CLUSTER" --tasks "$task_arn"
exit_code="$(aws ecs describe-tasks --cluster "$CLUSTER" --tasks "$task_arn" \
  --query 'tasks[0].containers[0].exitCode' --output text)"
if [ "$exit_code" != "0" ]; then
  echo "Migrations failed (exit code $exit_code). Services were not updated." >&2
  echo "Logs: CloudWatch log group /${PREFIX%%-*}/${PREFIX#*-}/migrate" >&2
  exit 1
fi

echo "Updating services"
aws ecs update-service --cluster "$CLUSTER" --service api --task-definition "$api_arn" >/dev/null
aws ecs update-service --cluster "$CLUSTER" --service web --task-definition "$web_arn" >/dev/null
aws ecs wait services-stable --cluster "$CLUSTER" --services api web

for svc in api web; do
  running="$(aws ecs describe-services --cluster "$CLUSTER" --services "$svc" \
    --query 'services[0].taskDefinition' --output text)"
  expected="$api_arn"
  [ "$svc" = web ] && expected="$web_arn"
  if [ "$running" != "$expected" ]; then
    echo "$svc did not move to the new revision (the circuit breaker rolled it back)." >&2
    exit 1
  fi
done
echo "Deployed: $api_arn, $web_arn"
