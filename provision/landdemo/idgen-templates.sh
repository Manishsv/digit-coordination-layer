#!/usr/bin/env bash
# IdGen templates for landdemo operational tenant (local DIGIT docker).
set -euo pipefail
: "${IDGEN_BASE_URL:=http://localhost:8100}"
: "${JWT:?Set JWT}"
: "${TENANT_ID:?Set TENANT_ID (landdemo realm)}"
: "${CLIENT_ID:?Set CLIENT_ID}"

hdr=(-H "Authorization: Bearer ${JWT}" -H "X-Tenant-ID: ${TENANT_ID}" -H "X-Client-ID: ${CLIENT_ID}" -H "Content-Type: application/json")

post_tpl() {
  local code="$1" template="$2"
  # -f: fail on 4xx/5xx so missing JWT/tenant or IdGen errors surface (set -e aborts the script).
  curl -sS -f -X POST "${IDGEN_BASE_URL}/idgen/v1/template" "${hdr[@]}" -d "$(jq -nc \
    --arg c "$code" --arg t "$template" \
    '{templateCode:$c,config:{template:$t,sequence:{scope:"global",start:1,padding:{length:6,char:"0"}},random:{length:2,charset:"A-Z0-9"}}}')"
  echo "IdGen template ok: ${code}"
}

post_tpl "landdemo.citizen.app" "CAP-{SEQ}"
post_tpl "landdemo.office.case" "OFC-{SEQ}"
post_tpl "landdemo.survey.ref" "SRV-{SEQ}"
post_tpl "landdemo.gis.ref" "GIS-{SEQ}"
post_tpl "landdemo.registration.deed" "REG-{SEQ}"
post_tpl "landdemo.payment.ref" "PAY-{SEQ}"
post_tpl "landdemo.dispute.case" "DSP-{SEQ}"

echo "landdemo IdGen templates done."
