#!/usr/bin/env bash
# Scripted mutation demo against land-demo-api (coordination + landdemo DIGIT must be provisioned).
set -euo pipefail
API="${LAND_DEMO_API:-http://127.0.0.1:8170}"
H=( -H "Authorization: Bearer dev-local" -H "Content-Type: application/json" )

echo "1) Seed coordination + landdemo demo data..."
curl -sS "${H[@]}" -X POST "$API/api/demo/seed" | jq .

echo "2) Citizen submits mutation..."
R=$(curl -sS "${H[@]}" -X POST "$API/api/citizen/mutation/submit" \
  -d '{"applicantName":"Script User","applicantMobile":"999","localParcelRef":"demo-PCL-001","serviceType":"MUTATION"}')
echo "$R" | jq .
APP=$(echo "$R" | jq -r .applicationNumber)
CASE=$(echo "$R" | jq -r .officeCaseNumber)

echo "3) Office start verification..."
curl -sS "${H[@]}" -X POST "$API/api/office/case/$CASE/start-verification" | jq .

echo "4) Registration verify deed..."
curl -sS "${H[@]}" -X POST "$API/api/registration/verify" \
  -d "{\"applicationNumber\":\"$APP\",\"deedRef\":\"new\",\"localParcelRef\":\"demo-PCL-001\",\"partyNames\":\"Script Owner\"}" | jq .

echo "5) Office approve..."
curl -sS "${H[@]}" -X POST "$API/api/office/case/$CASE/approve" | jq .

echo "6) Record update..."
curl -sS "${H[@]}" -X POST "$API/api/record/update" \
  -d "{\"applicationNumber\":\"$APP\",\"localParcelRef\":\"demo-PCL-001\"}" | jq .

echo "7) Dashboard snapshot..."
curl -sS "${H[@]}" "$API/api/dashboard" | jq '.timelinePreview[:12]'

echo "Done. Open UI Coordination tab for full observability summary."
