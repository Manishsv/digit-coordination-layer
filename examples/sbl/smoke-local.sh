#!/usr/bin/env bash
set -euo pipefail

# Assumes:
# - digit3 stack is up
# - coordination + governance are running via docker-compose

COORDINATION_API="${COORDINATION_API:-http://127.0.0.1:8090}"
GOVERNANCE_API="${GOVERNANCE_API:-http://127.0.0.1:8098}"

TENANT_ID="${TENANT_ID:-CITY_A}"
JWT="${JWT:-dev-local}"
X_CLIENT_ID="${X_CLIENT_ID:-smoke}"

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RULES_YAML="$(cat "${ROOT_DIR}/ruleset.sbl_license.v1.yaml")"

H_AUTH=(-H "Authorization: Bearer ${JWT}")
H_TENANT=(-H "X-Tenant-ID: ${TENANT_ID}")
H_CLIENT=(-H "X-Client-ID: ${X_CLIENT_ID}")
H_JSON=(-H "Content-Type: application/json")

echo "== health =="
curl -sS "${COORDINATION_API}/health" | jq .
curl -sS "${GOVERNANCE_API}/governance/v1/health" | jq .

echo "== publish ruleset =="
curl -sS -X POST "${GOVERNANCE_API}/governance/v1/rulesets" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d "$(jq -nc --arg y "$RULES_YAML" \
    '{yamlText:$y,status:"ACTIVE",humanVersion:"SBL/2026 demo",issuerAuthorityId:"authority.regulator.sbl",policyDocuments:[]}')" | jq .

echo "== resolve applicant + case =="
APP_CAN="$(curl -sS -X POST "${COORDINATION_API}/coordination/entity/resolve" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{"entityType":"Applicant","sourceSystem":"SBL_PORTAL","localId":"A-1"}' | jq -r .canonicalId)"

CASE_CAN="$(curl -sS -X POST "${COORDINATION_API}/coordination/entity/resolve" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{"entityType":"Case","sourceSystem":"SBL_DOMAIN","localId":"SBL-REQ-1"}' | jq -r .canonicalId)"

echo "Applicant canonicalId: ${APP_CAN}"
echo "Case canonicalId: ${CASE_CAN}"

echo "== link applicant -> case =="
curl -sS -X POST "${COORDINATION_API}/coordination/link" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d "$(jq -nc --arg a "$APP_CAN" --arg c "$CASE_CAN" \
    '{fromEntityType:"Applicant",fromCanonicalId:$a,relationType:"APPLICANT_TO_CASE",toEntityType:"Case",toCanonicalId:$c,sourceSystem:"SBL_DOMAIN",status:"ACTIVE",confidence:1.0}')" | jq .

echo "== decide via coordination (service provider style) =="
curl -sS -X POST "${COORDINATION_API}/coordination/v1/cases/${CASE_CAN}/governance:decide" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d "$(jq -nc --arg y "$RULES_YAML" --arg app "$APP_CAN" \
    '{correlationId:"corr-sbl-0001",requestId:"req-sbl-0001",applicantCanonicalId:$app,rulesetId:"SBL_LICENSE",rulesetVersion:"1.0.0",factsSnapshot:{rulesYaml:$y,facts:{fireNocId:""}}}')" | jq .

