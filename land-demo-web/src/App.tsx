import { useCallback, useEffect, useMemo, useState } from "react";

type Tab =
  | "journey"
  | "citizen"
  | "office"
  | "survey"
  | "gis"
  | "registration"
  | "payment"
  | "dispute"
  | "coordination"
  | "dashboard";

const PERSONAS = [
  "citizen",
  "verifier",
  "approver",
  "record-officer",
  "registrar",
  "payment-operator",
  "coordination-admin",
] as const;

type ViewMode = "business" | "technical";

type ApiCall = {
  id: string;
  ts: number;
  method: string;
  url: string;
  path: string;
  requestBodyText?: string;
  status?: number;
  ok?: boolean;
  durationMs?: number;
  responseText?: string;
  error?: string;
};

/** Dev: use Vite proxy (relative /api → land-demo-api). Preview/build: default direct to :8170 unless VITE_API_BASE is set. */
function apiUrl(path: string): string {
  const envBase = import.meta.env.VITE_API_BASE as string | undefined;
  const base = (envBase?.replace(/\/$/, "") ??
    (import.meta.env.DEV ? "" : "http://127.0.0.1:8170")) as string;
  const p = path.startsWith("/") ? path : `/${path}`;
  return `${base}${p}`;
}

export default function App() {
  const [viewMode, setViewMode] = useState<ViewMode>("business");
  const [tab, setTab] = useState<Tab>("journey");
  const [persona, setPersona] = useState<string>(PERSONAS[0]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [apiCalls, setApiCalls] = useState<ApiCall[]>([]);
  const [apiPanelOpen, setApiPanelOpen] = useState(false);
  const [apiFilter, setApiFilter] = useState("");

  const [apps, setApps] = useState<unknown[]>([]);
  const [cases, setCases] = useState<unknown[]>([]);
  const [surveys, setSurveys] = useState<unknown[]>([]);
  const [gis, setGis] = useState<unknown[]>([]);
  const [regs, setRegs] = useState<unknown[]>([]);
  const [pays, setPays] = useState<unknown[]>([]);
  const [disputes, setDisputes] = useState<unknown[]>([]);
  const [coord, setCoord] = useState<unknown>(null);
  const [dash, setDash] = useState<unknown>(null);
  const [coordEntityType, setCoordEntityType] = useState<string>("Application");
  const [coordCanonicalId, setCoordCanonicalId] = useState<string>("");
  const [coordTimeline, setCoordTimeline] = useState<unknown>(null);

  const [selApp, setSelApp] = useState<Record<string, unknown> | null>(null);
  const [selCase, setSelCase] = useState<Record<string, unknown> | null>(null);

  const [mutName, setMutName] = useState("Demo Citizen");
  const [mutParcel, setMutParcel] = useState("demo-PCL-001");
  const [nocName, setNocName] = useState("NOC Applicant");
  const [nocParcel, setNocParcel] = useState("demo-PCL-002");
  const [regDeed, setRegDeed] = useState("");
  const [regApp, setRegApp] = useState("");
  const [regParcel, setRegParcel] = useState("demo-PCL-001");
  const [payApp, setPayApp] = useState("");
  const [payAmt, setPayAmt] = useState("500");
  const [dispParcel, setDispParcel] = useState("demo-PCL-003");
  const [recApp, setRecApp] = useState("");
  const [recParcel, setRecParcel] = useState("demo-PCL-001");

  const api = useCallback(
    async (path: string, init?: RequestInit) => {
      const headers: Record<string, string> = {
        "Content-Type": "application/json",
        Authorization: "Bearer dev-local",
        ...(init?.headers as Record<string, string>),
      };
      const method = (init?.method || "GET").toUpperCase();
      const url = apiUrl(path);
      const requestBodyText =
        typeof init?.body === "string" ? init.body : init?.body ? String(init.body) : undefined;

      const id = `${Date.now()}-${Math.random().toString(16).slice(2)}`;
      const started = performance.now();
      const baseCall: ApiCall = { id, ts: Date.now(), method, url, path, requestBodyText };
      setApiCalls((prev) => [baseCall, ...prev].slice(0, 200));

      let r: Response;
      try {
        r = await fetch(url, { ...init, headers });
      } catch (e) {
        const msg = e instanceof Error ? e.message : String(e);
        setApiCalls((prev) =>
          prev.map((c) =>
            c.id === id
              ? {
                  ...c,
                  durationMs: Math.round(performance.now() - started),
                  error: msg,
                }
              : c,
          ),
        );
        throw new Error(
          [
            `Network error (Failed to fetch) (${url})`,
            msg,
            "Check: land-demo-api is running on :8170 (or VITE_API_BASE), and if using Vite dev server, /api proxy is active.",
            "If the page is https://, calling http:// upstreams will be blocked (mixed content) — use http:// or set up https.",
          ].join(" — "),
        );
      }

      const text = await r.text();
      const durationMs = Math.round(performance.now() - started);
      setApiCalls((prev) =>
        prev.map((c) =>
          c.id === id
            ? { ...c, status: r.status, ok: r.ok, durationMs, responseText: text }
            : c,
        ),
      );

      let data: unknown = null;
      try {
        data = text ? JSON.parse(text) : null;
      } catch {
        data = text;
      }
      if (!r.ok) {
        const detail =
          typeof data === "object" && data && "detail" in data
            ? String((data as { detail: unknown }).detail)
            : r.statusText;
        throw new Error(`${r.status} ${detail} (${url})`);
      }
      return data;
    },
    [setApiCalls],
  );

  const refresh = useCallback(async () => {
    setErr(null);
    try {
      const [a, o, s, g, r, p, d, c, db] = await Promise.all([
        api("/api/citizen/applications").catch(() => []),
        api("/api/office/cases").catch(() => []),
        api("/api/survey/records").catch(() => []),
        api("/api/gis/references").catch(() => []),
        api("/api/registration/records").catch(() => []),
        api("/api/payment/records").catch(() => []),
        api("/api/dispute/cases").catch(() => []),
        api("/api/coordination/summary").catch(() => null),
        api("/api/dashboard").catch(() => null),
      ]);
      setApps(Array.isArray(a) ? a : []);
      setCases(Array.isArray(o) ? o : []);
      setSurveys(Array.isArray(s) ? s : []);
      setGis(Array.isArray(g) ? g : []);
      setRegs(Array.isArray(r) ? r : []);
      setPays(Array.isArray(p) ? p : []);
      setDisputes(Array.isArray(d) ? d : []);
      setCoord(c);
      setDash(db);
    } catch (e) {
      setErr(String(e));
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  // Default the coordination timeline selector to the newest Application canonical id.
  useEffect(() => {
    const c = asObj(coord);
    const mappings = c && Array.isArray(c.mappings) ? (c.mappings as unknown[]) : [];
    const apps = mappings
      .map(asObj)
      .filter(Boolean)
      .filter((m) => (m?.entity_type ?? m?.entityType) === "Application") as Record<string, unknown>[];
    const first = apps[0];
    const cid = first && typeof first.canonical_id === "string" ? first.canonical_id : "";
    if (!coordCanonicalId && cid) setCoordCanonicalId(cid);
  }, [coord, coordCanonicalId]);

  useEffect(() => {
    if (!coordCanonicalId) return;
    api(`/api/coordination/timeline/${encodeURIComponent(coordEntityType)}/${encodeURIComponent(coordCanonicalId)}`)
      .then(setCoordTimeline)
      .catch((e) => setCoordTimeline({ error: String(e) }));
  }, [api, coordEntityType, coordCanonicalId]);

  const run = async (fn: () => Promise<void>) => {
    setBusy(true);
    setErr(null);
    try {
      await fn();
      await refresh();
    } catch (e) {
      setErr(String(e));
    } finally {
      setBusy(false);
    }
  };

  const can = (roles: string[]) => roles.includes(persona) || persona === "coordination-admin";

  const filteredCalls = useMemo(() => {
    const q = apiFilter.trim().toLowerCase();
    if (!q) return apiCalls;
    return apiCalls.filter((c) => {
      const hay = `${c.method} ${c.path} ${c.url} ${c.status ?? ""} ${c.error ?? ""}`.toLowerCase();
      return hay.includes(q);
    });
  }, [apiCalls, apiFilter]);

  const selectedBusinessAppNo = useMemo(() => {
    const appNo = selApp?.applicationNumber ? String(selApp.applicationNumber) : "";
    return appNo || regApp || payApp || recApp;
  }, [selApp, regApp, payApp, recApp]);

  const latestOfficeCaseNo = useMemo(() => {
    const row = cases[0] as { data?: { officeCaseNumber?: unknown } } | undefined;
    const v = row?.data?.officeCaseNumber;
    return v != null ? String(v) : "";
  }, [cases]);

  const activeOfficeCaseNo = useMemo(() => {
    const v = selCase?.officeCaseNumber != null ? String(selCase.officeCaseNumber) : "";
    return v || latestOfficeCaseNo;
  }, [selCase, latestOfficeCaseNo]);

  return (
    <>
      <header className="demo-header">
        <h1>Land Systems Coordination Demo</h1>
        <span className="muted">
          Business view for walkthrough. Technical view shows API calls + payloads.
        </span>
        <div className="persona" style={{ gap: 8 }}>
          <label>View</label>
          <select value={viewMode} onChange={(e) => setViewMode(e.target.value as ViewMode)}>
            <option value="business">Business</option>
            <option value="technical">Technical</option>
          </select>
          <button type="button" className="action" onClick={() => setApiPanelOpen((v) => !v)} disabled={busy}>
            {apiPanelOpen ? "Hide" : "Show"} API log
          </button>
        </div>
        <div className="persona">
          <label>Persona</label>
          <select value={persona} onChange={(e) => setPersona(e.target.value)}>
            {PERSONAS.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </div>
      </header>
      <nav className="tabs">
        {(
          [
            "journey",
            "citizen",
            "office",
            "survey",
            "gis",
            "registration",
            "payment",
            "dispute",
            "coordination",
            "dashboard",
          ] as Tab[]
        ).map((t) => (
          <button key={t} type="button" className={tab === t ? "active" : ""} onClick={() => setTab(t)}>
            {t === "journey" ? "Mutation journey" : t[0].toUpperCase() + t.slice(1)}
          </button>
        ))}
        <button type="button" onClick={() => refresh()} disabled={busy}>
          Refresh
        </button>
      </nav>
      <main>
        {err && (
          <div className="panel" style={{ borderColor: "#f87171", background: "#fef2f2" }}>
            {err}
          </div>
        )}

        {tab === "journey" && (
          <div className="panel">
            <h2>Mutation journey (business view)</h2>
            <p className="muted">
              This walkthrough simulates a typical mutation across departments. Use “Show API log” to explain the exact
              calls to technical teams.
            </p>
            <div className="row">
              <div style={{ flex: 2, minWidth: 320 }}>
                <h3>Step 0 — Prepare demo data</h3>
                <button
                  type="button"
                  className="action"
                  disabled={busy}
                  onClick={() =>
                    run(async () => {
                      await api("/api/demo/seed", { method: "POST" });
                    })
                  }
                >
                  Seed demo parcels & reference data
                </button>
                <div className="muted">
                  Suggested parcel refs after seed: <code>demo-PCL-001</code>, <code>demo-PCL-002</code>,{" "}
                  <code>demo-PCL-003</code>
                </div>

                <h3 style={{ marginTop: 16 }}>Step 1 — Citizen submits mutation request</h3>
                <div>
                  <input placeholder="Applicant name" value={mutName} onChange={(e) => setMutName(e.target.value)} />
                  <input placeholder="Parcel ref" value={mutParcel} onChange={(e) => setMutParcel(e.target.value)} />
                </div>
                <button
                  type="button"
                  className="action"
                  disabled={busy || !can(["citizen", "coordination-admin"])}
                  onClick={() =>
                    run(async () => {
                      const out = (await api("/api/citizen/mutation/submit", {
                        method: "POST",
                        body: JSON.stringify({
                          applicantName: mutName,
                          localParcelRef: mutParcel,
                          serviceType: "MUTATION",
                        }),
                      })) as { applicationNumber?: string; officeCaseNumber?: string };
                      if (out?.applicationNumber) setRegApp(String(out.applicationNumber));
                      if (out?.applicationNumber) setPayApp(String(out.applicationNumber));
                      if (out?.applicationNumber) setRecApp(String(out.applicationNumber));
                    })
                  }
                >
                  Submit mutation request
                </button>

                <h3 style={{ marginTop: 16 }}>Step 2 — Office verifies & approves</h3>
                <div className="muted">
                  Active case: <code>{activeOfficeCaseNo || "—"}</code>{" "}
                  {!activeOfficeCaseNo && "(submit a mutation first to create a case)"}
                </div>
                <div className="row">
                  <button
                    type="button"
                    className="action"
                    disabled={busy || !activeOfficeCaseNo || !can(["verifier", "coordination-admin"])}
                    onClick={() =>
                      run(async () => {
                        await api(`/api/office/case/${activeOfficeCaseNo}/start-verification`, { method: "POST" });
                      })
                    }
                  >
                    Start verification
                  </button>
                  <button
                    type="button"
                    className="action"
                    disabled={busy || !activeOfficeCaseNo || !can(["approver", "coordination-admin"])}
                    onClick={() =>
                      run(async () => {
                        await api(`/api/office/case/${activeOfficeCaseNo}/approve`, { method: "POST" });
                      })
                    }
                  >
                    Approve
                  </button>
                </div>
                <div className="muted" style={{ marginTop: 6 }}>
                  Tip: you can still open the Office tab to select a specific case; otherwise the newest case is used.
                </div>

                <h3 style={{ marginTop: 16 }}>Step 3 — Registration confirms deed</h3>
                <div>
                  <input placeholder="Application # (CAP-...)" value={regApp} onChange={(e) => setRegApp(e.target.value)} />
                  <input placeholder="Parcel ref" value={regParcel} onChange={(e) => setRegParcel(e.target.value)} />
                </div>
                <button
                  type="button"
                  className="action"
                  disabled={busy || !regApp || !can(["registrar", "coordination-admin"])}
                  onClick={() =>
                    run(async () => {
                      await api("/api/registration/verify", {
                        method: "POST",
                        body: JSON.stringify({ applicationNumber: regApp, deedRef: "new", localParcelRef: regParcel }),
                      });
                    })
                  }
                >
                  Verify deed
                </button>

                <h3 style={{ marginTop: 16 }}>Step 4 — Record is updated</h3>
                <div>
                  <input placeholder="Application # (CAP-...)" value={recApp} onChange={(e) => setRecApp(e.target.value)} />
                  <input placeholder="Parcel ref" value={recParcel} onChange={(e) => setRecParcel(e.target.value)} />
                </div>
                <button
                  type="button"
                  className="action"
                  disabled={busy || !recApp || !can(["record-officer", "coordination-admin"])}
                  onClick={() =>
                    run(async () => {
                      await api("/api/record/update", {
                        method: "POST",
                        body: JSON.stringify({ applicationNumber: recApp, localParcelRef: recParcel }),
                      });
                    })
                  }
                >
                  Update land record
                </button>
              </div>

              <div style={{ flex: 1, minWidth: 280 }}>
                <h3>What to show a business user</h3>
                <ul>
                  <li>Each step is a different department action.</li>
                  <li>IDs like CAP/OFC are generated automatically.</li>
                  <li>Coordination connects events/links across systems (see Coordination tab).</li>
                </ul>
                <h3>Helpful shortcuts</h3>
                <div className="muted">Selected app: <code>{selectedBusinessAppNo || "—"}</code></div>
                <div className="muted" style={{ marginTop: 8 }}>
                  If buttons are disabled, switch Persona to the matching role.
                </div>
                {viewMode === "technical" && (
                  <div className="panel" style={{ marginTop: 12, background: "#f8fafc" }}>
                    <strong>Tip:</strong> Open the API log and click a call to see request/response bodies.
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

        {tab === "citizen" && (
          <div className="panel">
            <h2>Citizen — applications</h2>
            <div className="row">
              <div style={{ flex: 1, minWidth: 220 }}>
                <ul className="list">
                  {apps.map((row) => {
                    const r = row as { id: string; data: Record<string, unknown> };
                    return (
                      <li
                        key={r.id}
                        className={selApp?.applicationNumber === r.data.applicationNumber ? "selected" : ""}
                        onClick={() => setSelApp(r.data as Record<string, unknown>)}
                      >
                        <strong>{String(r.data.applicationNumber)}</strong> — {String(r.data.serviceType)} —{" "}
                        {String(r.data.status)}
                      </li>
                    );
                  })}
                </ul>
              </div>
              <div style={{ flex: 2, minWidth: 280 }}>
                <h3>Submit mutation</h3>
                <input placeholder="Applicant name" value={mutName} onChange={(e) => setMutName(e.target.value)} />
                <input placeholder="Local parcel ref" value={mutParcel} onChange={(e) => setMutParcel(e.target.value)} />
                <button
                  type="button"
                  className="action"
                  disabled={busy || !can(["citizen", "coordination-admin"])}
                  onClick={() =>
                    run(async () => {
                      await api("/api/citizen/mutation/submit", {
                        method: "POST",
                        body: JSON.stringify({
                          applicantName: mutName,
                          localParcelRef: mutParcel,
                          serviceType: "MUTATION",
                        }),
                      });
                    })
                  }
                >
                  Submit mutation
                </button>
                <h3>Submit NOC</h3>
                <input placeholder="Applicant" value={nocName} onChange={(e) => setNocName(e.target.value)} />
                <input placeholder="Parcel ref" value={nocParcel} onChange={(e) => setNocParcel(e.target.value)} />
                <button
                  type="button"
                  className="action"
                  disabled={busy || !can(["citizen", "coordination-admin"])}
                  onClick={() =>
                    run(async () => {
                      await api("/api/citizen/noc/submit", {
                        method: "POST",
                        body: JSON.stringify({ applicantName: nocName, localParcelRef: nocParcel }),
                      });
                    })
                  }
                >
                  Submit NOC
                </button>
                {selApp && (
                  <>
                    <h3>Selected application</h3>
                    <pre className="json">{JSON.stringify(selApp, null, 2)}</pre>
                  </>
                )}
              </div>
            </div>
          </div>
        )}

        {tab === "office" && (
          <div className="panel">
            <h2>Office — cases</h2>
            <ul className="list">
              {cases.map((row) => {
                const r = row as { id: string; data: Record<string, unknown> };
                return (
                  <li
                    key={r.id}
                    className={selCase?.officeCaseNumber === r.data.officeCaseNumber ? "selected" : ""}
                    onClick={() => setSelCase(r.data as Record<string, unknown>)}
                  >
                    <strong>{String(r.data.officeCaseNumber)}</strong> app {String(r.data.applicationNumber)} —{" "}
                    {String(r.data.workflowState)}
                  </li>
                );
              })}
            </ul>
            {selCase && (
              <div>
                <pre className="json">{JSON.stringify(selCase, null, 2)}</pre>
                <button
                  type="button"
                  className="action"
                  disabled={busy || !can(["verifier", "coordination-admin"])}
                  onClick={() =>
                    run(async () => {
                      await api(`/api/office/case/${selCase.officeCaseNumber}/start-verification`, {
                        method: "POST",
                      });
                    })
                  }
                >
                  Start verification
                </button>
                <button
                  type="button"
                  className="action"
                  disabled={busy || !can(["approver", "coordination-admin"])}
                  onClick={() =>
                    run(async () => {
                      await api(`/api/office/case/${selCase.officeCaseNumber}/approve`, { method: "POST" });
                    })
                  }
                >
                  Approve
                </button>
                <button
                  type="button"
                  className="action"
                  disabled={busy || !can(["approver", "coordination-admin"])}
                  onClick={() =>
                    run(async () => {
                      await api(`/api/office/case/${selCase.officeCaseNumber}/reject`, { method: "POST" });
                    })
                  }
                >
                  Reject
                </button>
                <button
                  type="button"
                  className="action"
                  disabled={busy || !can(["record-officer", "coordination-admin"])}
                  onClick={() =>
                    run(async () => {
                      const appNo = String(selCase.applicationNumber);
                      const parcel = (apps.find((x) => (x as { data: { applicationNumber: string } }).data.applicationNumber === appNo) as { data: { localParcelRef?: string } } | undefined)?.data?.localParcelRef || mutParcel;
                      await api("/api/record/update", {
                        method: "POST",
                        body: JSON.stringify({ applicationNumber: appNo, localParcelRef: parcel }),
                      });
                    })
                  }
                >
                  Simulate record update
                </button>
              </div>
            )}
          </div>
        )}

        {tab === "survey" && (
          <div className="panel">
            <h2>Survey records</h2>
            <button
              type="button"
              className="action"
              disabled={busy}
              onClick={() =>
                run(async () => {
                  await api("/api/survey/record", {
                    method: "POST",
                    body: JSON.stringify({
                      localParcelRef: mutParcel,
                      villageCode: "V99",
                      area: 1200,
                      fieldNotes: "Demo survey",
                    }),
                  });
                })
              }
            >
              Add survey record
            </button>
            <pre className="json">{JSON.stringify(surveys, null, 2)}</pre>
          </div>
        )}

        {tab === "gis" && (
          <div className="panel">
            <h2>GIS references</h2>
            <button
              type="button"
              className="action"
              disabled={busy}
              onClick={() =>
                run(async () => {
                  await api("/api/gis/reference", {
                    method: "POST",
                    body: JSON.stringify({ localParcelRef: mutParcel, geometryStatus: "FINAL" }),
                  });
                })
              }
            >
              Add GIS reference
            </button>
            <pre className="json">{JSON.stringify(gis, null, 2)}</pre>
          </div>
        )}

        {tab === "registration" && (
          <div className="panel">
            <h2>Registration — verify deed</h2>
            <input placeholder="Application # (CAP-...)" value={regApp} onChange={(e) => setRegApp(e.target.value)} />
            <input placeholder="Deed ref (optional REG-...)" value={regDeed} onChange={(e) => setRegDeed(e.target.value)} />
            <input placeholder="Parcel ref" value={regParcel} onChange={(e) => setRegParcel(e.target.value)} />
            <button
              type="button"
              className="action"
              disabled={busy || !regApp || !can(["registrar", "coordination-admin"])}
              onClick={() =>
                run(async () => {
                  await api("/api/registration/verify", {
                    method: "POST",
                    body: JSON.stringify({
                      applicationNumber: regApp,
                      deedRef: regDeed || "new",
                      localParcelRef: regParcel,
                    }),
                  });
                })
              }
            >
              Verify deed
            </button>
            <pre className="json">{JSON.stringify(regs, null, 2)}</pre>
          </div>
        )}

        {tab === "payment" && (
          <div className="panel">
            <h2>Payment</h2>
            <input placeholder="Application #" value={payApp} onChange={(e) => setPayApp(e.target.value)} />
            <input placeholder="Amount" value={payAmt} onChange={(e) => setPayAmt(e.target.value)} />
            <button
              type="button"
              className="action"
              disabled={busy || !payApp || !can(["payment-operator", "coordination-admin"])}
              onClick={() =>
                run(async () => {
                  await api("/api/payment/receive", {
                    method: "POST",
                    body: JSON.stringify({ applicationNumber: payApp, amount: Number(payAmt) }),
                  });
                })
              }
            >
              Receive payment
            </button>
            <pre className="json">{JSON.stringify(pays, null, 2)}</pre>
          </div>
        )}

        {tab === "dispute" && (
          <div className="panel">
            <h2>Dispute</h2>
            <input placeholder="Parcel ref" value={dispParcel} onChange={(e) => setDispParcel(e.target.value)} />
            <button
              type="button"
              className="action"
              disabled={busy}
              onClick={() =>
                run(async () => {
                  await api("/api/dispute/open", {
                    method: "POST",
                    body: JSON.stringify({ localParcelRef: dispParcel, disputeType: "BOUNDARY" }),
                  });
                })
              }
            >
              Open dispute
            </button>
            <ul className="list">
              {disputes.map((row) => {
                const r = row as { id: string; data: { disputeRef: string; caseStatus: string } };
                return (
                  <li key={r.id}>
                    {r.data.disputeRef} — {r.data.caseStatus}{" "}
                    {r.data.caseStatus === "OPEN" && (
                      <button
                        type="button"
                        className="action"
                        disabled={busy}
                        onClick={() =>
                          run(async () => {
                            await api(`/api/dispute/${r.data.disputeRef}/close`, { method: "POST" });
                          })
                        }
                      >
                        Close
                      </button>
                    )}
                  </li>
                );
              })}
            </ul>
          </div>
        )}

        {tab === "coordination" && (
          <div className="panel">
            <h2>Coordination layer (glue only)</h2>
            {viewMode === "business" ? (
              <>
                <p className="muted">
                  The coordination layer is the <strong>cross-system glue</strong>. It does not replace the land systems—
                  it assigns <strong>canonical IDs</strong>, records <strong>links</strong> between entities, and emits an{" "}
                  <strong>audit-style timeline</strong> (events + traces) that explains how a case moved across departments.
                </p>
              </>
            ) : (
              <p className="muted">
                Technical view: raw observability from coordination-service (`/api/coordination/observability/summary`).
              </p>
            )}
            <button
              type="button"
              className="action"
              disabled={busy}
              onClick={() =>
                run(async () => {
                  await api("/api/demo/seed", { method: "POST" });
                })
              }
            >
              Run seed (parcels, GIS, survey, registration, participants)
            </button>
            {viewMode === "business" ? (
              (() => {
                const c = asObj(coord) || {};
                const mappings = Array.isArray(c.mappings) ? (c.mappings as unknown[]) : [];
                const links = Array.isArray(c.links) ? (c.links as unknown[]) : [];
                const events = Array.isArray(c.events) ? (c.events as unknown[]) : [];
                const traces = Array.isArray(c.traces) ? (c.traces as unknown[]) : [];
                const participants = Array.isArray(c.participants) ? (c.participants as unknown[]) : [];

                const appOptions = mappings
                  .map(asObj)
                  .filter(Boolean)
                  .filter((m) => (m?.entity_type ?? m?.entityType) === "Application")
                  .slice(0, 50) as Record<string, unknown>[];

                const prettyEventRows = (() => {
                  const tl = asObj(coordTimeline) || {};
                  const ev = Array.isArray(tl.events) ? (tl.events as unknown[]) : [];
                  const rows = ev
                    .map(asObj)
                    .filter(notNull)
                    .slice(0, 12)
                    .map((e) => ({
                      at: (typeof e.occurred_at === "string" && e.occurred_at) || "",
                      type: (typeof e.event_type === "string" && e.event_type) || "",
                      actor: (typeof e.actor === "string" && e.actor) || "",
                      source: (typeof e.source_system === "string" && e.source_system) || "",
                      summary: (() => {
                        const pj = typeof e.payload_json === "string" ? e.payload_json : "";
                        try {
                          const o = JSON.parse(pj) as { payloadSummary?: string };
                          return o?.payloadSummary || "";
                        } catch {
                          return "";
                        }
                      })(),
                    }));
                  return rows as Array<{ at: string; type: string; actor: string; source: string; summary: string }>;
                })();

                return (
                  <>
                    <div className="kpi-grid">
                      <div className="kpi">
                        <div className="label">Canonical IDs mapped</div>
                        <div className="value">{mappings.length}</div>
                      </div>
                      <div className="kpi">
                        <div className="label">Cross-system links</div>
                        <div className="value">{links.length}</div>
                      </div>
                      <div className="kpi">
                        <div className="label">Events</div>
                        <div className="value">{events.length}</div>
                      </div>
                      <div className="kpi">
                        <div className="label">Traces (audit)</div>
                        <div className="value">{traces.length}</div>
                      </div>
                      <div className="kpi">
                        <div className="label">Participants</div>
                        <div className="value">{participants.length}</div>
                      </div>
                    </div>

                    <h3>Explain one application end-to-end</h3>
                    <div className="muted" style={{ marginBottom: 8 }}>
                      Pick a canonical application ID and show its timeline. This is what most business users mean by “audit log”
                      in the demo.
                    </div>
                    <div className="row" style={{ alignItems: "center" }}>
                      <label className="muted">Entity</label>
                      <select value={coordEntityType} onChange={(e) => setCoordEntityType(e.target.value)}>
                        <option value="Application">Application</option>
                        <option value="Parcel">Parcel</option>
                        <option value="Case">Case</option>
                        <option value="Deed">Deed</option>
                        <option value="Payment">Payment</option>
                        <option value="Record">Record</option>
                      </select>
                      <label className="muted">Canonical ID</label>
                      {coordEntityType === "Application" && appOptions.length > 0 ? (
                        <select value={coordCanonicalId} onChange={(e) => setCoordCanonicalId(e.target.value)}>
                          {appOptions.map((m) => (
                            <option key={String(m.mapping_key)} value={String(m.canonical_id)}>
                              {String(m.canonical_id)} (local {String(m.local_id)})
                            </option>
                          ))}
                        </select>
                      ) : (
                        <input
                          placeholder="e.g. APP-000001"
                          value={coordCanonicalId}
                          onChange={(e) => setCoordCanonicalId(e.target.value)}
                        />
                      )}
                    </div>

                    <h3 style={{ marginTop: 12 }}>Timeline (events)</h3>
                    <div className="activity">
                      {prettyEventRows.length === 0 ? (
                        <div className="row">
                          <span className="muted">No events found for this entity (or timeline fetch failed).</span>
                        </div>
                      ) : (
                        prettyEventRows.map((e, idx) => (
                          <div key={`${e.at}-${idx}`} className="row">
                            <span className="pill">Event</span>
                            <strong>{e.type || "—"}</strong>
                            <span className="muted" style={{ marginLeft: "auto" }}>
                              {e.at}
                            </span>
                            <div style={{ flexBasis: "100%", marginTop: 4 }} className="muted">
                              {[e.source && `from ${e.source}`, e.actor && `by ${e.actor}`, e.summary].filter(Boolean).join(" — ") || "—"}
                            </div>
                          </div>
                        ))
                      )}
                    </div>

                    <h3 style={{ marginTop: 12 }}>Authority (who is authoritative?)</h3>
                    <AuthorityPanel api={api} mode="business" />
                  </>
                );
              })()
            ) : (
              <>
                <h3>Observability summary</h3>
                <pre className="json">{JSON.stringify(coord, null, 2)}</pre>
                <h3>Timeline (raw)</h3>
                <pre className="json">{JSON.stringify(coordTimeline, null, 2)}</pre>
                <h3>Authority (raw)</h3>
                <AuthorityPanel api={api} mode="technical" />
              </>
            )}
          </div>
        )}

        {tab === "dashboard" && (
          <div className="panel">
            <h2>Dashboard</h2>
            {viewMode === "business" ? (
              (() => {
                const d = asObj(dash) || {};
                const counts = asObj(d.entityCounts) || {};
                const timeline = Array.isArray(d.timelinePreview) ? d.timelinePreview : [];
                const recent = timeline
                  .map(fmtActivity)
                  .filter(Boolean)
                  .slice(0, 12) as { when: string; kind: string; title: string; detail: string }[];
                const sum = (k: string) => (typeof counts[k] === "number" ? (counts[k] as number) : 0);
                return (
                  <>
                    <p className="muted">
                      This is a **business summary** of what’s happening in the demo. It is built from two sources:
                      domain record counts (demo tenant) + coordination activity (events/traces).
                    </p>
                    <div className="kpi-grid">
                      <div className="kpi">
                        <div className="label">Citizen applications</div>
                        <div className="value">{sum("citizen_application")}</div>
                      </div>
                      <div className="kpi">
                        <div className="label">Office cases</div>
                        <div className="value">{sum("office_case")}</div>
                      </div>
                      <div className="kpi">
                        <div className="label">Registrations (deed verifications)</div>
                        <div className="value">{sum("registration_record")}</div>
                      </div>
                      <div className="kpi">
                        <div className="label">Payments received</div>
                        <div className="value">{sum("payment_record")}</div>
                      </div>
                      <div className="kpi">
                        <div className="label">Survey records</div>
                        <div className="value">{sum("survey_record")}</div>
                      </div>
                      <div className="kpi">
                        <div className="label">GIS references</div>
                        <div className="value">{sum("gis_reference")}</div>
                      </div>
                    </div>

                    <h3>Recent activity (audit-style timeline)</h3>
                    <div className="muted" style={{ marginBottom: 8 }}>
                      This is **not** the full operational “audit log” of every field change. It’s the coordination layer’s
                      trail of key events and traces that connect systems (who did what, to which canonical entity, and why).
                      Switch to Technical view to see the raw timeline rows.
                    </div>
                    <div className="activity">
                      {recent.length === 0 ? (
                        <div className="row">
                          <span className="muted">No activity yet. Run the Mutation journey to generate events.</span>
                        </div>
                      ) : (
                        recent.map((a, idx) => (
                          <div key={`${a.when}-${idx}`} className="row">
                            <span className="pill">{a.kind}</span>
                            <strong>{a.title}</strong>
                            <span className="muted" style={{ marginLeft: "auto" }}>
                              {a.when}
                            </span>
                            <div style={{ flexBasis: "100%", marginTop: 4 }} className="muted">
                              {a.detail || "—"}
                            </div>
                          </div>
                        ))
                      )}
                    </div>
                  </>
                );
              })()
            ) : (
              <>
                <p className="muted">Technical view: raw `/api/dashboard` payload.</p>
                <pre className="json">{JSON.stringify(dash, null, 2)}</pre>
              </>
            )}
          </div>
        )}
      </main>

      {apiPanelOpen && (
        <div className="api-drawer">
          <div className="api-drawer-header">
            <strong>API log</strong>
            <span className="muted">Most recent first. Click to expand.</span>
            <input
              placeholder="Filter (e.g. mutation, 502, /api/office)"
              value={apiFilter}
              onChange={(e) => setApiFilter(e.target.value)}
              style={{ marginLeft: "auto", minWidth: 280 }}
            />
            <button type="button" className="action" onClick={() => setApiCalls([])}>
              Clear
            </button>
          </div>
          <div className="api-drawer-body">
            {filteredCalls.length === 0 ? (
              <div className="muted">No calls yet.</div>
            ) : (
              filteredCalls.map((c) => (
                <details key={c.id} className="api-call">
                  <summary>
                    <span className={`badge ${c.ok ? "ok" : c.status ? "bad" : c.error ? "bad" : ""}`}>
                      {c.error ? "ERR" : c.status ?? "…"}
                    </span>
                    <code style={{ marginLeft: 8 }}>
                      {c.method} {c.path}
                    </code>
                    <span className="muted" style={{ marginLeft: 8 }}>
                      {c.durationMs != null ? `${c.durationMs}ms` : ""}
                    </span>
                    <span className="muted" style={{ marginLeft: "auto" }}>
                      {new Date(c.ts).toLocaleTimeString()}
                    </span>
                  </summary>
                  <div className="api-call-body">
                    <div className="muted" style={{ marginBottom: 8 }}>
                      URL: <code>{c.url}</code>
                    </div>
                    {c.requestBodyText && (
                      <>
                        <div className="muted">Request body</div>
                        <pre className="json">{prettyJsonOrText(c.requestBodyText)}</pre>
                      </>
                    )}
                    {c.responseText != null && (
                      <>
                        <div className="muted">Response</div>
                        <pre className="json">{prettyJsonOrText(c.responseText)}</pre>
                      </>
                    )}
                    {c.error && (
                      <>
                        <div className="muted">Error</div>
                        <pre className="json">{c.error}</pre>
                      </>
                    )}
                  </div>
                </details>
              ))
            )}
          </div>
        </div>
      )}
    </>
  );
}

function prettyJsonOrText(text: string) {
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text;
  }
}

function asObj(v: unknown): Record<string, unknown> | null {
  return v && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, unknown>) : null;
}

function notNull<T>(v: T | null | undefined): v is T {
  return v != null;
}

function fmtActivity(it: unknown): { when: string; kind: string; title: string; detail: string } | null {
  const o = asObj(it);
  if (!o) return null;
  const type = o.type === "trace" ? "Trace" : o.type === "event" ? "Event" : "Activity";
  const at = typeof o.at === "string" ? o.at : "";
  const row = asObj(o.row);
  const eventType = row && typeof row.event_type === "string" ? row.event_type : row && typeof row.eventType === "string" ? row.eventType : "";
  const action = row && typeof row.action === "string" ? row.action : "";
  const subjectType =
    row && typeof row.subject_entity_type === "string"
      ? row.subject_entity_type
      : row && typeof row.entity_type === "string"
        ? row.entity_type
        : "";
  const actor = row && typeof row.actor === "string" ? row.actor : "";
  const summary =
    row && typeof row.payload_summary === "string"
      ? row.payload_summary
      : row && typeof row.payloadSummary === "string"
        ? row.payloadSummary
        : "";
  const title = eventType || action || type;
  const detail = [subjectType, actor && `by ${actor}`, summary].filter(Boolean).join(" — ");
  return { when: at || "", kind: type, title, detail };
}

function AuthorityPanel({
  api,
  mode,
}: {
  api: (path: string, init?: RequestInit) => Promise<unknown>;
  mode: "business" | "technical";
}) {
  const [data, setData] = useState<unknown>(null);
  useEffect(() => {
    api("/api/coordination/authority?jurisdiction=DEMO-STATE")
      .then(setData)
      .catch(() => setData({ error: "failed" }));
  }, []);
  if (mode === "technical") return <pre className="json">{JSON.stringify(data, null, 2)}</pre>;
  const d = asObj(data) || {};
  const rules = Array.isArray(d.rules) ? (d.rules as unknown[]) : [];
  return (
    <div className="activity">
      {rules.length === 0 ? (
        <div className="row">
          <span className="muted">No authority rules loaded for DEMO-STATE.</span>
        </div>
      ) : (
        rules.slice(0, 12).map((r, idx) => {
          const o = asObj(r) || {};
          const fact = typeof o.factType === "string" ? o.factType : "";
          const auth = typeof o.authoritativeParticipantId === "string" ? o.authoritativeParticipantId : "";
          const jur = typeof o.jurisdiction === "string" ? o.jurisdiction : "";
          return (
            <div key={`${fact}-${idx}`} className="row">
              <span className="pill">Rule</span>
              <strong>{fact || "—"}</strong>
              <span className="muted" style={{ marginLeft: "auto" }}>
                {jur || ""}
              </span>
              <div style={{ flexBasis: "100%", marginTop: 4 }} className="muted">
                Authoritative participant: <code>{auth || "—"}</code>
              </div>
            </div>
          );
        })
      )}
    </div>
  );
}
