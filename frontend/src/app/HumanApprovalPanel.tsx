
"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { approvalBreakdown } from "./governanceChart.mjs";
import { parseApprovalRecords } from "./approvalRecords.mjs";
import { ApprovalChart } from "./GovernanceCharts";

type Approval = {
  approval_id: string;
  task: string;
  risk_level: string;
  status: string;
  created_at: string;
  expires_at: string;
  consumed_at?: string | null;
};

type Props = {
  request: (
    path: string,
    options?: RequestInit
  ) => Promise<any>;
};

export default function HumanApprovalPanel({ request }: Props) {
  const [task, setTask] = useState("");
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [output, setOutput] = useState("");
  const [outcome, setOutcome] = useState<"success" | "degraded" | "unknown">("unknown");
  const [loaded, setLoaded] = useState(false);
  const [checkedAt, setCheckedAt] = useState(0);
  const inFlight = useRef(false);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    setLoaded(false);
    setApprovals([]);
    setCheckedAt(0);
    const response = parseApprovalRecords(await request("/approvals/list", { signal }));
    if (signal?.aborted) return;
    setApprovals(response);
    setCheckedAt(Date.now());
    setLoaded(true);
  }, [request]);

  useEffect(() => {
    const controller = new AbortController();
    inFlight.current = true;
    setBusy(true);
    setError("");
    void refresh(controller.signal).catch(err => {
      if (!controller.signal.aborted) setError(err instanceof Error ? err.message : "Unable to load approvals");
    }).finally(() => {
      if (!controller.signal.aborted) {
        inFlight.current = false;
        setBusy(false);
      }
    });
    return () => { controller.abort(); inFlight.current = false; };
  }, [refresh]);

  const counts = approvalBreakdown(approvals, checkedAt);

  async function action(
    path: string,
    body?: object
  ) {
    if (inFlight.current) return;
    inFlight.current = true;
    setBusy(true);
    setError("");
    if (path === "/approvals/execute") { setOutput(""); setOutcome("unknown"); }

    try {
      const response = await request(path, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(body),
      });

      const result = response;

      if (path === "/approvals/execute") {
        const status = result.workflow?.execution_status;
        setOutcome(status === "success" || status === "degraded" ? status : "unknown");
        setOutput(
          result.workflow?.final_answer ||
          JSON.stringify(result, null, 2)
        );
      }

      if (path === "/approvals/request") {
        setTask("");
      }

      await refresh();

    } catch (err) {
      if (path === "/approvals/execute") {
        // Execution failure may still have consumed the single-use approval.
        try { await refresh(); } catch { /* refresh clears stale records */ }
      }
      setError(
        err instanceof Error
          ? err.message
          : "Request failed"
      );
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  function riskColor(risk: string) {
    if (risk === "CRITICAL" || risk === "HIGH")
      return "text-red-400";

    if (risk === "MEDIUM")
      return "text-amber-400";

    return "text-emerald-400";
  }

  return (
    <section className="rounded-xl border border-amber-500/30 bg-white/5 p-6 space-y-5">

      <div>
        <h3 className="text-xl font-bold text-amber-300">
          Human-in-the-Loop Control Center
        </h3>
        <p className="text-sm text-slate-400">
          Human Oversight · Approval Gate · PostgreSQL Audit
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        {["PENDING", "APPROVED", "REJECTED"].map(status => (
          <div
            key={status}
            className="rounded-lg bg-black/30 p-4"
          >
            <p className="text-xs text-slate-400">
              {status}
            </p>
            <p className="text-2xl font-bold text-cyan-300">
              {loaded ? counts.find(row => row.label === status)?.count ?? 0 : "—"}
            </p>
          </div>
        ))}
      </div>

      <p className="text-xs text-slate-400">Counts and chart use the same lifecycle classification for the latest 50 records. Expired and consumed records are separate.</p>
      {loaded ? <p role="status" className="text-sm text-slate-400">{approvals.length ? `${approvals.length} records loaded` : "No approval requests yet."} · Updated {new Date(checkedAt).toLocaleTimeString()}</p> : <p role="status" className="text-sm text-slate-400">{busy ? "Loading approval records…" : error ? "Approval records unavailable. Use Refresh to retry." : "Approval records not loaded."}</p>}
      {loaded && <ApprovalChart records={approvals} loaded={loaded} checkedAt={checkedAt} />}
      <textarea
        aria-label="Agent task"
        value={task}
        onChange={e => setTask(e.target.value)}
        disabled={busy}
        maxLength={4000}
        placeholder="Enter an AI agent task..."
        className="w-full rounded-lg border border-slate-700 bg-black/30 p-3 text-white"
        rows={3}
      />

      <div className="flex flex-wrap gap-3">
        <button
          disabled={busy || !task.trim()}
          onClick={() =>
            action("/approvals/request", { task })
          }
          className="rounded-lg bg-amber-600 px-4 py-2 text-white disabled:opacity-40"
        >
          Request Approval
        </button>

        <button
          disabled={busy}
          onClick={async () => {
            if (inFlight.current) return;
            inFlight.current = true;
            setBusy(true);
            setError("");

            try {
              await refresh();
            } catch (err) {
              setError(String(err));
            } finally {
              inFlight.current = false;
              setBusy(false);
            }
          }}
          className="rounded-lg bg-slate-700 px-4 py-2 text-white disabled:opacity-40"
        >
          {busy ? "Working…" : "Refresh"}
        </button>
      </div>

      {busy && (
        <p className="text-sm text-cyan-300">
          Processing request...
        </p>
      )}

      {error && (
        <div role="alert" className="rounded-lg bg-red-500/10 p-3 text-red-400">
          {error}
        </div>
      )}

      <div className="space-y-3">
        {approvals.map(item => {
          const expired =
            Date.now() >= Date.parse(item.expires_at);

          return (
            <div
              key={item.approval_id}
              className="rounded-lg border border-slate-700 bg-black/30 p-4 space-y-3"
            >
              <p className="font-semibold text-white whitespace-pre-wrap">
                {item.task}
              </p>

              <div className="flex flex-wrap gap-4 text-sm">
                <span className={riskColor(item.risk_level)}>
                  Risk: {item.risk_level}
                </span>

                <span className="text-cyan-300">
                  {item.consumed_at
                    ? "CONSUMED"
                    : expired
                      ? "EXPIRED"
                      : item.status}
                </span>
              </div>

              <p className="text-xs text-slate-400">
                Expires: {new Date(item.expires_at).toLocaleString()}
              </p>

              <div className="flex flex-wrap gap-2">
                {item.status === "PENDING" && !item.consumed_at && !expired && (
                  <>
                    <button
                      disabled={busy}
                      onClick={() =>
                        action("/approvals/decide", {
                          approval_id: item.approval_id,
                          approved: true,
                          reason: "Human approved via dashboard",
                        })
                      }
                      className="rounded-lg bg-emerald-700 px-4 py-2 text-white disabled:opacity-40"
                    >
                      Approve
                    </button>

                    <button
                      disabled={busy}
                      onClick={() =>
                        action("/approvals/decide", {
                          approval_id: item.approval_id,
                          approved: false,
                          reason: "Human rejected via dashboard",
                        })
                      }
                      className="rounded-lg bg-red-700 px-4 py-2 text-white disabled:opacity-40"
                    >
                      Reject
                    </button>
                  </>
                )}

                {item.status === "APPROVED" &&
                  !item.consumed_at &&
                  !expired && (
                    <button
                      disabled={busy}
                      onClick={() => {
                        if (window.confirm("Execute this approved task? The approval is single-use.")) {
                          void action("/approvals/execute", { approval_id: item.approval_id });
                        }
                      }}
                      className="rounded-lg bg-cyan-700 px-4 py-2 text-white disabled:opacity-40"
                    >
                      Execute Approved Workflow
                    </button>
                  )}
              </div>
            </div>
          );
        })}
      </div>

      {output && (
        <div className={`rounded-lg border bg-black/30 p-4 ${outcome === "success" ? "border-emerald-500/30" : "border-amber-500/30"}`}>
          <h4 className={`mb-3 font-semibold ${outcome === "success" ? "text-emerald-400" : "text-amber-400"}`}>
            Agent Execution Result · {outcome === "success" ? "SUCCESS" : outcome === "degraded" ? "DEGRADED — partial or fallback result" : "Outcome unverified"}
          </h4>
          <div className="whitespace-pre-wrap text-sm text-slate-200">
            {output}
          </div>
        </div>
      )}

      <p className="text-xs text-slate-400">
        Server-enforced approval · Single-use authorization ·
        User isolation · Expiration control
      </p>

    </section>
  );
}
