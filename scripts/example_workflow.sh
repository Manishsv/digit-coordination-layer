#!/usr/bin/env bash
# Example coordination workflow — set JWT and optional API base.
set -euo pipefail
API="${API:-http://localhost:8090}"
: "${JWT:?Export JWT (Bearer token for coordination realm with COORDINATION_ADMIN)}"
TENANT="${TENANT:-COORDINATION}"
CLIENT="${CLIENT:-example-workflow}"

COMMON=(
  -H "Authorization: Bearer ${JWT}"
  -H "X-Tenant-ID: ${TENANT}"
  -H "X-Client-ID: ${CLIENT}"
  -H "Content-Type: application/json"
)

echo "== Resolve Application =="
APP_JSON=$(curl -sS "${COMMON[@]}" "$API/coordination/entity/resolve" \
  -d '{"entityType":"Application","sourceSystem":"LRS-MUTATION","localId":"MUT-2026-00042"}')
echo "$APP_JSON"
APP_ID=$(python3 -c "import json,sys; print(json.loads(sys.argv[1])['canonicalId'])" "$APP_JSON")

echo "== Resolve Parcel =="
PAR_JSON=$(curl -sS "${COMMON[@]}" "$API/coordination/entity/resolve" \
  -d '{"entityType":"Parcel","sourceSystem":"CADASTRE","localId":"KHASRA-77821"}')
echo "$PAR_JSON"
PAR_ID=$(python3 -c "import json,sys; print(json.loads(sys.argv[1])['canonicalId'])" "$PAR_JSON")

echo "== Link Application -> Parcel =="
curl -sS "${COMMON[@]}" "$API/coordination/link" \
  -d "$(python3 -c "import json; print(json.dumps({
    'fromEntityType':'Application','fromCanonicalId':'${APP_ID}',
    'relationType':'APPLICATION_TO_PARCEL','toEntityType':'Parcel','toCanonicalId':'${PAR_ID}',
    'sourceSystem':'LRS-MUTATION'}))")"

echo ""
echo "== Publish MUTATION_SUBMITTED =="
curl -sS "${COMMON[@]}" "$API/coordination/event" \
  -d "$(python3 -c "import json; print(json.dumps({
    'eventType':'MUTATION_SUBMITTED','subjectEntityType':'Application','subjectCanonicalId':'${APP_ID}',
    'correlationId':'corr-mut-2026-00042','sourceSystem':'LRS-MUTATION','actor':'user:registry-clerk-01',
    'payloadSummary':'Mutation filed'}))")"

echo ""
echo "== Timeline =="
curl -sS "${COMMON[@]}" "$API/coordination/entity/Application/${APP_ID}/timeline"

echo ""
echo "Done."
