from __future__ import annotations

import socket
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlparse

import httpx
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.config import Settings
from app.coordination_client import CoordinationClient
from app.demo_store import DemoStore, utc_now
from app.digit_land import DigitLandClient


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = Settings()
    Path(s.demo_db_path).parent.mkdir(parents=True, exist_ok=True)
    st = DemoStore(s.demo_db_path)
    st.init()
    app.state.settings = s
    app.state.store = st
    app.state.digit = DigitLandClient(
        s.registry_url, s.idgen_url, s.auth_token, s.landdemo_tenant, s.client_id
    )
    app.state.coord = CoordinationClient(s)
    yield


app = FastAPI(title="Land Systems Coordination Demo API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(httpx.ConnectError)
async def _upstream_connection_error(request: Request, exc: httpx.ConnectError):
    req = getattr(exc, "request", None)
    target = str(req.url) if req is not None else "(unknown URL — check REGISTRY_URL, IDGEN_URL, COORDINATION_URL)"
    return JSONResponse(
        status_code=503,
        content={
            "detail": (
                f"Connection refused to {target}: {exc!s}. "
                "Submit mutation hits IdGen, then Registry, then coordination. "
                "GET /api/ready shows which TCP ports are open. "
                "Start DIGIT (e.g. digit3/deploy/local/docker-compose.yml: idgen :8100, registry :8104) "
                "and coordination-service :8090."
            )
        },
    )


@app.exception_handler(httpx.HTTPStatusError)
async def _httpx_status_error(request: Request, exc: httpx.HTTPStatusError):
    return JSONResponse(
        status_code=502,
        content={"detail": f"HTTP upstream error: {exc!s} — body: {exc.response.text[:500]!s}"},
    )


@app.exception_handler(RuntimeError)
async def _runtime_as_registry_coord(request: Request, exc: RuntimeError):
    msg = str(exc)
    upstream = any(
        s in msg for s in ("Registry", "Coordination", "IdGen", "HTTP ", "non-JSON", "empty body")
    )
    code = 502 if upstream else 500
    return JSONResponse(status_code=code, content={"detail": msg})


@app.exception_handler(httpx.RequestError)
async def _httpx_request_error(request: Request, exc: httpx.RequestError):
    return JSONResponse(
        status_code=503,
        content={"detail": f"Upstream request failed ({type(exc).__name__}): {exc!s}"},
    )


@app.exception_handler(Exception)
async def _unhandled_to_json(request: Request, exc: Exception):
    """Avoid opaque plain-text 500s; restart API after code changes so specific handlers apply first."""
    return JSONResponse(
        status_code=500,
        content={"detail": f"{type(exc).__name__}: {exc}"},
    )


def _s(request: Request) -> Settings:
    return request.app.state.settings


def _store(request: Request) -> DemoStore:
    return request.app.state.store


def _digit(request: Request) -> DigitLandClient:
    return request.app.state.digit


def _coord(request: Request) -> CoordinationClient:
    return request.app.state.coord


@app.get("/health")
def health():
    return {"status": "ok", "service": "land-demo-api"}


def _tcp_reachable(url: str, timeout: float = 2.0) -> tuple[bool, str]:
    u = urlparse(url)
    host = u.hostname or "127.0.0.1"
    if u.port is not None:
        port = u.port
    else:
        port = 443 if u.scheme == "https" else 80
    try:
        with socket.create_connection((host, port), timeout=timeout):
            pass
    except OSError as e:
        return False, str(e)
    return True, "ok"


@app.get("/api/ready")
def api_ready(request: Request):
    """TCP reachability for the three upstreams mutation/submit needs (no auth required)."""
    s = _s(request)
    checks = {
        "coordination": {"url": s.coordination_url, **_tcp_split(s.coordination_url)},
        "registry": {"url": s.registry_url, **_tcp_split(s.registry_url)},
        "idgen": {"url": s.idgen_url, **_tcp_split(s.idgen_url)},
    }
    ok = all(c["ok"] for c in checks.values())
    return {
        "ok": ok,
        "checks": checks,
        "hint": None
        if ok
        else (
            "Start Docker (or your DIGIT stack) so IdGen :8100 and Registry :8104 listen; "
            "run coordination-service on :8090. Open this response in the browser or curl GET /api/ready."
        ),
    }


def _tcp_split(url: str) -> dict[str, bool | str]:
    reachable, msg = _tcp_reachable(url)
    return {"ok": reachable, "tcp": msg}


# --- Citizen ---


class MutationSubmitIn(BaseModel):
    applicantName: str
    applicantMobile: str = ""
    localParcelRef: str
    serviceType: str = "MUTATION"


class NocSubmitIn(BaseModel):
    applicantName: str
    applicantMobile: str = ""
    localParcelRef: str


@app.post("/api/citizen/mutation/submit")
def citizen_mutation_submit(body: MutationSubmitIn, request: Request):
    d, st, co = _digit(request), _store(request), _coord(request)
    now = utc_now()
    app_no = d.idgen("landdemo.citizen.app")
    citizen_payload = {
        "applicationNumber": app_no,
        "serviceType": body.serviceType,
        "localParcelRef": body.localParcelRef,
        "applicantName": body.applicantName,
        "applicantMobile": body.applicantMobile,
        "status": "SUBMITTED",
        "createdTime": now,
        "documents": [],
        "sourceSystem": "CITIZEN",
    }
    try:
        _, reg_id = d.registry_create("landdemo.citizenApplication", citizen_payload)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e

    r_app = co.resolve("Application", "CITIZEN", app_no, metadata={"demo": True})
    r_parcel = co.resolve("Parcel", "CITIZEN", body.localParcelRef, metadata={"demo": True})
    app_c = r_app["canonicalId"]
    par_c = r_parcel["canonicalId"]
    co.link("Application", app_c, "APPLICATION_TO_PARCEL", "Parcel", par_c, "CITIZEN")
    co.event(
        "MUTATION_SUBMITTED",
        "Application",
        app_c,
        app_no,
        "CITIZEN",
        "persona:citizen",
        f"Mutation filed for parcel ref {body.localParcelRef}",
    )

    ofc_no = d.idgen("landdemo.office.case")
    office_payload = {
        "officeCaseNumber": ofc_no,
        "applicationNumber": app_no,
        "serviceType": body.serviceType,
        "assignedTo": "",
        "workflowState": "SUBMITTED",
        "remarks": "",
        "verificationStatus": "PENDING",
        "approvalStatus": "PENDING",
        "createdTime": now,
        "sourceSystem": "OFFICE",
    }
    try:
        _, o_reg = d.registry_create("landdemo.officeCase", office_payload)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e

    citizen_payload["coordinationApplicationCanonical"] = app_c
    citizen_payload["coordinationParcelCanonical"] = par_c
    citizen_payload["officeCaseNumber"] = ofc_no
    st.upsert(app_no, "citizen_application", reg_id, citizen_payload)
    st.upsert(ofc_no, "office_case", o_reg, office_payload)
    return {
        "applicationNumber": app_no,
        "officeCaseNumber": ofc_no,
        "coordination": {"applicationCanonicalId": app_c, "parcelCanonicalId": par_c},
    }


@app.post("/api/citizen/noc/submit")
def citizen_noc_submit(body: NocSubmitIn, request: Request):
    d, st, co = _digit(request), _store(request), _coord(request)
    now = utc_now()
    app_no = d.idgen("landdemo.citizen.app")
    citizen_payload = {
        "applicationNumber": app_no,
        "serviceType": "NOC",
        "localParcelRef": body.localParcelRef,
        "applicantName": body.applicantName,
        "applicantMobile": body.applicantMobile,
        "status": "SUBMITTED",
        "createdTime": now,
        "documents": [],
        "sourceSystem": "CITIZEN",
    }
    _, reg_id = d.registry_create("landdemo.citizenApplication", citizen_payload)
    r_app = co.resolve("Application", "CITIZEN", app_no)
    r_parcel = co.resolve("Parcel", "CITIZEN", body.localParcelRef)
    app_c, par_c = r_app["canonicalId"], r_parcel["canonicalId"]
    co.link("Application", app_c, "APPLICATION_TO_PARCEL", "Parcel", par_c, "CITIZEN")
    co.event(
        "NOC_SUBMITTED",
        "Application",
        app_c,
        app_no,
        "CITIZEN",
        "persona:citizen",
        "NOC submitted",
    )
    ofc_no = d.idgen("landdemo.office.case")
    office_payload = {
        "officeCaseNumber": ofc_no,
        "applicationNumber": app_no,
        "serviceType": "NOC",
        "assignedTo": "",
        "workflowState": "SUBMITTED",
        "remarks": "",
        "verificationStatus": "PENDING",
        "approvalStatus": "PENDING",
        "createdTime": now,
        "sourceSystem": "OFFICE",
    }
    _, o_reg = d.registry_create("landdemo.officeCase", office_payload)
    citizen_payload["coordinationApplicationCanonical"] = app_c
    citizen_payload["coordinationParcelCanonical"] = par_c
    st.upsert(app_no, "citizen_application", reg_id, citizen_payload)
    st.upsert(ofc_no, "office_case", o_reg, office_payload)
    return {"applicationNumber": app_no, "officeCaseNumber": ofc_no}


@app.get("/api/citizen/applications")
def citizen_applications(request: Request):
    return _store(request).list_kind("citizen_application")


# --- Office ---


@app.post("/api/office/case/{case_id}/start-verification")
def office_start_verification(case_id: str, request: Request):
    st, co = _store(request), _coord(request)
    row = st.get(case_id)
    if not row or row["kind"] != "office_case":
        raise HTTPException(status_code=404, detail="Office case not found")
    data = row["data"]
    app_no = data["applicationNumber"]
    app_row = st.get(app_no)
    if not app_row:
        raise HTTPException(status_code=400, detail="Linked application missing")
    app_c = app_row["data"].get("coordinationApplicationCanonical")
    if not app_c:
        raise HTTPException(status_code=400, detail="No coordination application id")
    data["workflowState"] = "UNDER_VERIFICATION"
    data["verificationStatus"] = "IN_PROGRESS"
    st.update_payload(case_id, data)
    co.event(
        "VERIFICATION_STARTED",
        "Application",
        app_c,
        app_no,
        "OFFICE",
        "persona:verifier",
        "Verification started",
    )
    r_case = co.resolve("Case", "OFFICE", case_id, metadata={"demoFlow": "mutation"})
    case_c = r_case["canonicalId"]
    co.link("Application", app_c, "APPLICATION_TO_CASE", "Case", case_c, "OFFICE")
    data["coordinationCaseCanonical"] = case_c
    st.update_payload(case_id, data)
    return {"ok": True, "workflowState": data["workflowState"], "caseCanonicalId": case_c}


@app.post("/api/office/case/{case_id}/approve")
def office_approve(case_id: str, request: Request):
    st, co = _store(request), _coord(request)
    row = st.get(case_id)
    if not row or row["kind"] != "office_case":
        raise HTTPException(status_code=404, detail="Office case not found")
    data = row["data"]
    app_no = data["applicationNumber"]
    app_row = st.get(app_no)
    app_c = app_row["data"]["coordinationApplicationCanonical"] if app_row else None
    data["workflowState"] = "APPROVED"
    data["approvalStatus"] = "APPROVED"
    st.update_payload(case_id, data)
    if app_c:
        co.event(
            "MUTATION_APPROVED",
            "Application",
            app_c,
            app_no,
            "OFFICE",
            "persona:approver",
            "Mutation approved",
        )
    return {"ok": True, "workflowState": data["workflowState"]}


@app.post("/api/office/case/{case_id}/reject")
def office_reject(case_id: str, request: Request):
    st, co = _store(request), _coord(request)
    row = st.get(case_id)
    if not row or row["kind"] != "office_case":
        raise HTTPException(status_code=404, detail="Office case not found")
    data = row["data"]
    app_no = data["applicationNumber"]
    app_row = st.get(app_no)
    app_c = app_row["data"].get("coordinationApplicationCanonical") if app_row else None
    data["workflowState"] = "REJECTED"
    data["approvalStatus"] = "REJECTED"
    st.update_payload(case_id, data)
    if app_c:
        co.trace(
            "Application",
            app_c,
            "REJECTED",
            "persona:approver",
            "OFFICE",
            metadata={"officeCase": case_id},
        )
    return {"ok": True, "workflowState": data["workflowState"]}


@app.get("/api/office/cases")
def office_cases(request: Request):
    return _store(request).list_kind("office_case")


# --- Survey ---


class SurveyRecordIn(BaseModel):
    localParcelRef: str
    villageCode: str
    area: float = 0.0
    fieldNotes: str = ""


@app.post("/api/survey/record")
def survey_record(body: SurveyRecordIn, request: Request):
    d, st = _digit(request), _store(request)
    now = utc_now()
    ref = d.idgen("landdemo.survey.ref")
    payload = {
        "surveyRef": ref,
        "localParcelRef": body.localParcelRef,
        "villageCode": body.villageCode,
        "area": body.area,
        "surveyStatus": "FILED",
        "fieldNotes": body.fieldNotes,
        "createdTime": now,
        "sourceSystem": "SURVEY",
    }
    _, rid = d.registry_create("landdemo.surveyRecord", payload)
    st.upsert(ref, "survey_record", rid, payload)
    return payload


@app.get("/api/survey/records")
def survey_records(request: Request):
    return _store(request).list_kind("survey_record")


# --- GIS ---


class GisRefIn(BaseModel):
    localParcelRef: str
    polygonRef: str = "POLY-DEMO"
    mapSheet: str = "MS-1"
    geometryStatus: str = "DRAFT"


@app.post("/api/gis/reference")
def gis_reference(body: GisRefIn, request: Request):
    d, st = _digit(request), _store(request)
    now = utc_now()
    ref = d.idgen("landdemo.gis.ref")
    payload = {
        "gisRef": ref,
        "localParcelRef": body.localParcelRef,
        "polygonRef": body.polygonRef,
        "mapSheet": body.mapSheet,
        "geometryStatus": body.geometryStatus,
        "createdTime": now,
        "sourceSystem": "GIS",
    }
    _, rid = d.registry_create("landdemo.gisReference", payload)
    st.upsert(ref, "gis_reference", rid, payload)
    return payload


@app.get("/api/gis/references")
def gis_references(request: Request):
    return _store(request).list_kind("gis_reference")


# --- Registration ---


class RegVerifyIn(BaseModel):
    deedRef: str
    applicationNumber: str
    localParcelRef: str
    partyNames: str = "Demo parties"


@app.post("/api/registration/verify")
def registration_verify(body: RegVerifyIn, request: Request):
    d, st, co = _digit(request), _store(request), _coord(request)
    now = utc_now()
    deed = body.deedRef if body.deedRef.startswith("REG-") else d.idgen("landdemo.registration.deed")
    payload = {
        "deedRef": deed,
        "localParcelRef": body.localParcelRef,
        "registrationStatus": "VERIFIED",
        "partyNames": body.partyNames,
        "registrationDate": now[:10],
        "createdTime": now,
        "sourceSystem": "REGISTRATION",
    }
    _, rid = d.registry_create("landdemo.registrationRecord", payload)
    st.upsert(deed, "registration_record", rid, payload)

    app_row = st.get(body.applicationNumber)
    app_c = app_row["data"].get("coordinationApplicationCanonical") if app_row else None
    r_deed = co.resolve("Deed", "REGISTRATION", deed)
    deed_c = r_deed["canonicalId"]
    if app_c:
        co.link("Application", app_c, "APPLICATION_TO_DEED", "Deed", deed_c, "REGISTRATION")
        co.event(
            "DEED_VERIFIED",
            "Application",
            app_c,
            body.applicationNumber,
            "REGISTRATION",
            "persona:registrar",
            f"Deed {deed} verified",
        )
    return {"deedRef": deed, "coordinationDeedCanonical": deed_c, "applicationCanonical": app_c}


@app.get("/api/registration/records")
def registration_records(request: Request):
    return _store(request).list_kind("registration_record")


# --- Payment ---


class PaymentIn(BaseModel):
    applicationNumber: str
    amount: float


@app.post("/api/payment/receive")
def payment_receive(body: PaymentIn, request: Request):
    d, st, co = _digit(request), _store(request), _coord(request)
    now = utc_now()
    pref = d.idgen("landdemo.payment.ref")
    payload = {
        "paymentRef": pref,
        "applicationNumber": body.applicationNumber,
        "amount": body.amount,
        "paymentStatus": "RECEIVED",
        "receiptNumber": f"RCPT-{pref}",
        "createdTime": now,
        "sourceSystem": "PAYMENT",
    }
    _, rid = d.registry_create("landdemo.paymentRecord", payload)
    st.upsert(pref, "payment_record", rid, payload)

    app_row = st.get(body.applicationNumber)
    app_c = app_row["data"].get("coordinationApplicationCanonical") if app_row else None
    r_pay = co.resolve("Payment", "PAYMENT", pref)
    pay_c = r_pay["canonicalId"]
    if app_c:
        co.link("Application", app_c, "APPLICATION_TO_PAYMENT", "Payment", pay_c, "PAYMENT")
        co.event(
            "PAYMENT_RECEIVED",
            "Application",
            app_c,
            body.applicationNumber,
            "PAYMENT",
            "persona:payment-operator",
            f"Amount {body.amount}",
        )
    return {"paymentRef": pref, "paymentCanonical": pay_c}


@app.get("/api/payment/records")
def payment_records(request: Request):
    return _store(request).list_kind("payment_record")


# --- Dispute ---


class DisputeOpenIn(BaseModel):
    localParcelRef: str
    disputeType: str = "BOUNDARY"
    remarks: str = ""


@app.post("/api/dispute/open")
def dispute_open(body: DisputeOpenIn, request: Request):
    d, st, co = _digit(request), _store(request), _coord(request)
    now = utc_now()
    ref = d.idgen("landdemo.dispute.case")
    payload = {
        "disputeRef": ref,
        "localParcelRef": body.localParcelRef,
        "caseStatus": "OPEN",
        "disputeType": body.disputeType,
        "hearingDate": "",
        "remarks": body.remarks,
        "createdTime": now,
        "sourceSystem": "DISPUTE",
    }
    _, rid = d.registry_create("landdemo.disputeCase", payload)
    st.upsert(ref, "dispute_case", rid, payload)

    r_parcel = co.resolve("Parcel", "DISPUTE", body.localParcelRef, metadata={"dispute": ref})
    par_c = r_parcel["canonicalId"]
    r_case = co.resolve("Case", "DISPUTE", ref)
    case_c = r_case["canonicalId"]
    co.link("Parcel", par_c, "PARCEL_TO_CASE", "Case", case_c, "DISPUTE")
    co.event(
        "DISPUTE_OPENED",
        "Case",
        case_c,
        ref,
        "DISPUTE",
        "persona:clerk",
        body.disputeType,
    )
    payload["coordinationCaseCanonical"] = case_c
    st.update_payload(ref, payload)
    return {"disputeRef": ref, "caseCanonicalId": case_c, "parcelCanonicalId": par_c}


@app.post("/api/dispute/{dispute_ref}/close")
def dispute_close(dispute_ref: str, request: Request):
    st, co = _store(request), _coord(request)
    row = st.get(dispute_ref)
    if not row or row["kind"] != "dispute_case":
        raise HTTPException(status_code=404, detail="Dispute not found")
    data = row["data"]
    data["caseStatus"] = "CLOSED"
    st.update_payload(dispute_ref, data)
    case_c = data.get("coordinationCaseCanonical")
    if case_c:
        co.event(
            "CASE_CLOSED",
            "Case",
            case_c,
            dispute_ref,
            "DISPUTE",
            "persona:clerk",
            "Case closed",
        )
    return {"ok": True, "caseStatus": data["caseStatus"]}


@app.get("/api/dispute/cases")
def dispute_cases(request: Request):
    return _store(request).list_kind("dispute_case")


# --- Record update (coordination glue) ---


class RecordUpdateIn(BaseModel):
    applicationNumber: str
    localParcelRef: str


@app.post("/api/record/update")
def record_update(body: RecordUpdateIn, request: Request):
    co, st = _coord(request), _store(request)
    app_row = st.get(body.applicationNumber)
    app_c = app_row["data"].get("coordinationApplicationCanonical") if app_row else None
    local_rec = f"REC-DEMO-{body.applicationNumber}"
    r_rec = co.resolve("Record", "RECORD_OFFICER", local_rec)
    rec_c = r_rec["canonicalId"]
    r_parcel = co.resolve("Parcel", "RECORD_OFFICER", body.localParcelRef)
    par_c = r_parcel["canonicalId"]
    co.link("Parcel", par_c, "PARCEL_TO_RECORD", "Record", rec_c, "RECORD_OFFICER")
    if app_c:
        co.event(
            "RECORD_UPDATED",
            "Application",
            app_c,
            body.applicationNumber,
            "RECORD_OFFICER",
            "persona:record-officer",
            "Record book updated (demo)",
        )
    return {"recordCanonicalId": rec_c, "parcelCanonicalId": par_c}


# --- Coordination proxy (read-only for UI) ---


@app.get("/api/coordination/summary")
def coordination_summary(request: Request):
    try:
        return _coord(request).observability()
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


@app.get("/api/coordination/authority")
def coordination_authority_proxy(
    request: Request,
    factType: str | None = None,
    jurisdiction: str | None = None,
):
    try:
        return _coord(request).resolve_authority(factType, jurisdiction)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


@app.get("/api/coordination/timeline/{entity_type}/{canonical_id}")
def coordination_timeline_proxy(entity_type: str, canonical_id: str, request: Request):
    try:
        return _coord(request).timeline(entity_type, canonical_id)
    except RuntimeError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


# --- Dashboard ---


@app.get("/api/dashboard")
def dashboard(request: Request):
    st = _store(request)
    try:
        obs = _coord(request).observability()
    except RuntimeError:
        obs = {"error": "coordination unavailable"}
    events = obs.get("events") or []
    traces = obs.get("traces") or []
    merged = []
    for e in events:
        merged.append({"type": "event", "at": e.get("occurred_at") or e.get("recorded_at"), "row": e})
    for t in traces:
        merged.append({"type": "trace", "at": t.get("occurred_at"), "row": t})
    merged.sort(key=lambda x: str(x.get("at") or ""), reverse=True)
    return {
        "entityCounts": st.counts(),
        "coordination": obs,
        "timelinePreview": merged[:80],
    }


# --- Seed ---


@app.post("/api/demo/seed")
def demo_seed(request: Request):
    d, st, co = _digit(request), _store(request), _coord(request)
    now = utc_now()
    parcels = [("demo-PCL-001", "Village A"), ("demo-PCL-002", "Village B"), ("demo-PCL-003", "Village C")]
    out: dict[str, Any] = {"parcels": [], "gis": [], "survey": [], "registration": []}
    for pref, vil in parcels:
        r = co.resolve("Parcel", "SEED", pref, metadata={"village": vil})
        out["parcels"].append({"localRef": pref, "canonicalId": r["canonicalId"]})

    for pref, _ in parcels:
        ref = d.idgen("landdemo.gis.ref")
        gp = {
            "gisRef": ref,
            "localParcelRef": pref,
            "polygonRef": f"POLY-{ref}",
            "mapSheet": "SHEET-1",
            "geometryStatus": "FINAL",
            "createdTime": now,
            "sourceSystem": "GIS",
        }
        _, rid = d.registry_create("landdemo.gisReference", gp)
        st.upsert(ref, "gis_reference", rid, gp)
        out["gis"].append(ref)

    for i in range(2):
        pref = parcels[i][0]
        sr = d.idgen("landdemo.survey.ref")
        sp = {
            "surveyRef": sr,
            "localParcelRef": pref,
            "villageCode": "V01",
            "area": 1000.0 + i,
            "surveyStatus": "COMPLETE",
            "fieldNotes": "Seed survey",
            "createdTime": now,
            "sourceSystem": "SURVEY",
        }
        _, rid = d.registry_create("landdemo.surveyRecord", sp)
        st.upsert(sr, "survey_record", rid, sp)
        out["survey"].append(sr)

    for i in range(2):
        deed = d.idgen("landdemo.registration.deed")
        pref = parcels[i][0]
        rp = {
            "deedRef": deed,
            "localParcelRef": pref,
            "registrationStatus": "ACTIVE",
            "partyNames": f"Owner {i}",
            "registrationDate": now[:10],
            "createdTime": now,
            "sourceSystem": "REGISTRATION",
        }
        _, rid = d.registry_create("landdemo.registrationRecord", rp)
        st.upsert(deed, "registration_record", rid, rp)
        out["registration"].append(deed)

    participants = [
        ("SYS-CITIZEN", "SYSTEM", "Citizen Portal"),
        ("SYS-OFFICE", "SYSTEM", "Back Office"),
        ("SYS-SURVEY", "SYSTEM", "Survey Module"),
        ("SYS-GIS", "SYSTEM", "GIS Service"),
        ("DEPT-REG", "DEPARTMENT", "Registration Dept"),
        ("DEPT-PAY", "DEPARTMENT", "Payments"),
        ("DEPT-DISP", "DEPARTMENT", "Dispute Tribunal"),
    ]
    for code, ptype, name in participants:
        try:
            co.register_participant(
                {
                    "participantType": ptype,
                    "participantCode": code,
                    "name": name,
                    "jurisdiction": "DEMO-STATE",
                    "status": "ACTIVE",
                    "effectiveFrom": now,
                    "metadata": {"seed": True},
                }
            )
        except RuntimeError:
            pass

    for fact, auth_part in [
        ("LAND_RECORD", "DEPT-REG"),
        ("PAYMENT_STATUS", "DEPT-PAY"),
        ("CASE_STATUS", "DEPT-DISP"),
    ]:
        try:
            co.register_authority(
                {
                    "factType": fact,
                    "authoritativeParticipantId": auth_part,
                    "jurisdiction": "DEMO-STATE",
                    "effectiveFrom": now,
                    "allowedEmitters": ["DEPT-REG", "SYS-OFFICE"],
                    "allowedApprovers": ["DEPT-REG"],
                    "verificationMode": "SOURCE_ATTESTATION",
                    "status": "ACTIVE",
                    "metadata": {"seed": True},
                }
            )
        except RuntimeError:
            pass

    out["message"] = "Seed complete (participants/authority may warn if PRT-000001 missing)"
    return out
