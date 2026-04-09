#!/usr/bin/env bash
# IdGen templates for the coordination tenant.
set -euo pipefail
: "${IDGEN_BASE_URL:=http://localhost:8100}"
: "${JWT:?Set JWT}"
: "${TENANT_ID:?Set TENANT_ID (coordination realm)}"
: "${CLIENT_ID:?Set CLIENT_ID}"

hdr=(-H "Authorization: Bearer ${JWT}" -H "X-Tenant-ID: ${TENANT_ID}" -H "X-Client-ID: ${CLIENT_ID}" -H "Content-Type: application/json")

post_tpl() {
  local code="$1" template="$2"
  curl -sS -X POST "${IDGEN_BASE_URL}/idgen/v1/template" "${hdr[@]}" -d "$(jq -nc \
    --arg c "$code" --arg t "$template" \
    '{templateCode:$c,config:{template:$t,sequence:{scope:"global",start:1,padding:{length:6,char:"0"}},random:{length:2,charset:"A-Z0-9"}}}')" || true
  echo
}

post_tpl "coordination.eid" "EID-{SEQ}"
post_tpl "coordination.lnk" "LNK-{SEQ}"
post_tpl "coordination.evt" "EVT-{SEQ}"
post_tpl "coordination.trc" "TRC-{SEQ}"
post_tpl "coordination.prt" "PRT-{SEQ}"
post_tpl "coordination.aut" "AUT-{SEQ}"
post_tpl "coordination.domain.parcel" "PAR-{SEQ}"
post_tpl "coordination.domain.record" "REC-{SEQ}"
post_tpl "coordination.domain.application" "APP-{SEQ}"
post_tpl "coordination.domain.case" "CAS-{SEQ}"
post_tpl "coordination.domain.applicant" "APL-{SEQ}"
post_tpl "coordination.domain.document" "DOC-{SEQ}"
post_tpl "coordination.domain.mapref" "MAP-{SEQ}"
post_tpl "coordination.domain.payment" "PAY-{SEQ}"
post_tpl "coordination.domain.deed" "DED-{SEQ}"

post_tpl "governance.rul" "RUL-{SEQ}"
post_tpl "governance.pol" "POL-{SEQ}"
post_tpl "governance.dec" "DEC-{SEQ}"
post_tpl "governance.rcp" "RCP-{SEQ}"
post_tpl "governance.apl" "APL-{SEQ}"
post_tpl "governance.ord" "ORD-{SEQ}"
post_tpl "governance.aut" "GAU-{SEQ}"

echo "Coordination + Governance IdGen templates done."
