"use client";

import { useEffect, useState } from "react";
import DriftMeasurementForm from "./DriftMeasurementForm";
import PerformanceDriftImport from "./PerformanceDriftImport";
import DriftHistoryChart from "./DriftHistoryChart";

type Metric = {
  metric: string;
  baseline: number;
  current: number;
  degradation: number;
  threshold: number;
  status: string;
  unit: string;
};

type Report = {
  timestamp: string;
  status: string;
  drift_score: number;
  alert_count: number;
  metrics: Metric[];
  alerts: {
    metric: string;
    severity: string;
    message: string;
  }[];
};

type History = {
  id: number;
  model_name: string;
  created_at: string;
  report: Report;
};

type Props = {
  authorizedGet: (path: string, options?:RequestInit) => Promise<Response>;
};

export default function ModelDriftPanel({
  authorizedGet
}: Props) {

  const [model, setModel] = useState(
    "Qwen/Qwen2.5-0.5B-Instruct"
  );
  const [appliedModel,setAppliedModel]=useState(model);
  const [revision,setRevision]=useState(0);
  const [loaded,setLoaded]=useState(false);
  const [history, setHistory] = useState<History[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const report = history[0]?.report;

  function statusColor(status: string) {
    if (status === "CRITICAL") return "text-red-400";
    if (status === "WARNING") return "text-amber-400";
    return status === "STABLE" ? "text-emerald-400" : "text-slate-400";
  }

  useEffect(()=>{
    let cancelled=false;
    setBusy(true);setError('');setHistory([]);setLoaded(false);
    async function load(){
      try{
        const response=await authorizedGet('/model-drift/history?model_name='+encodeURIComponent(appliedModel)+'&limit=50');
        if(!response.ok)throw Error('Drift history HTTP '+response.status);
        const data=await response.json();
        if(!Array.isArray(data))throw Error('Invalid history response');
        if(!cancelled){setHistory(data);setLoaded(true);}
      }catch(e){if(!cancelled)setError(e instanceof Error?e.message:'Request failed');}
      finally{if(!cancelled)setBusy(false);}
    }
    void load();
    return ()=>{cancelled=true;};
  },[authorizedGet,appliedModel,revision]);

  function refresh(){
    if(!model.trim()||model.trim().length>200)return;
    setAppliedModel(model.trim());setRevision(n=>n+1);
  }

  return (
    <section className="rounded-xl border border-cyan-500/30 bg-white/5 p-5 space-y-5">

      <div>
        <h2 className="text-xl font-bold text-cyan-300">
          Model Drift Monitoring
        </h2>
        <p className="text-sm text-slate-400">
          Model Quality · Performance · Drift Detection
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <input
          value={model}
          disabled={busy}
          onChange={e => {
            setModel(e.target.value);
            setHistory([]);setLoaded(false);setError('');
          }}
          className="flex-1 rounded-lg bg-black/30 border border-slate-700 p-3 text-white"
          placeholder="Model name"
        />

        <button
          disabled={busy || !model.trim() || model.trim().length>200}
          onClick={refresh}
          className="rounded-lg bg-cyan-700 px-4 py-2 text-white disabled:opacity-40"
        >
          {busy ? "Loading..." : "Refresh Metrics"}
        </button>
      </div>

      {error && (
        <p className="text-red-400 text-sm">{error}</p>
      )}

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg bg-black/30 p-4">
          <p className="text-xs text-slate-400">
            Drift Score
          </p>
          <p className="text-3xl font-bold text-cyan-300">
            {report?.drift_score ?? "—"}
          </p>
        </div>

        <div className="rounded-lg bg-black/30 p-4">
          <p className="text-xs text-slate-400">
            Model Status
          </p>
          <p className={`text-xl font-bold ${
            report ? statusColor(report.status) : "text-slate-400"
          }`}>
            {report?.status ?? (busy ? "LOADING" : error ? "UNAVAILABLE" : loaded ? "NO RECORDS" : "NOT LOADED")}
          </p>
        </div>

        <div className="rounded-lg bg-black/30 p-4">
          <p className="text-xs text-slate-400">
            Active Report Alerts
          </p>
          <p className="text-3xl font-bold text-amber-400">
            {report?.alert_count ?? "—"}
          </p>
        </div>
      </div>

      {!report && (
        <p className="text-sm text-slate-400">
          {error ? 'History unavailable; no health conclusion can be drawn.' : loaded ? 'No stored measurements for this model and account. Record measured baseline and current values below.' : busy ? 'Loading stored drift history…' : 'Refresh to load measurements for the selected model.'}
        </p>
      )}

      {report?.metrics.map(metric => (
        <div
          key={metric.metric}
          className="rounded-lg border border-slate-700 p-4 space-y-2"
        >
          <div className="flex justify-between">
            <span className="text-sm font-semibold text-white">
              {metric.metric.replaceAll("_", " ")}
            </span>
            <span className={statusColor(metric.status)}>
              {metric.status}
            </span>
          </div>

          <div className="grid grid-cols-2 gap-3 text-sm text-slate-400">
            <span>Baseline: {metric.baseline.toFixed(3)}</span>
            <span>Current: {metric.current.toFixed(3)}</span>
          </div>

          <div className="h-2 bg-slate-800 rounded-full overflow-hidden">
            <div
              className={
                metric.status === "CRITICAL"
                  ? "h-full bg-red-500"
                  : metric.status === "WARNING"
                    ? "h-full bg-amber-500"
                    : "h-full bg-emerald-500"
              }
              style={{
                width: `${Math.min(
                  100,
                  metric.degradation / metric.threshold * 50
                )}%`
              }}
            />
          </div>

          <p className="text-xs text-slate-400">
            Degradation: {metric.degradation.toFixed(2)}
            {metric.unit === "percentage_points" ? " pp" : "%"}
          </p>
        </div>
      ))}

      {report?.alerts.map(alert => (
        <div
          key={alert.metric}
          className="rounded-lg border border-amber-500/30 p-3"
        >
          <span className={statusColor(alert.severity)}>
            {alert.severity}: {alert.message}
          </span>
        </div>
      ))}

      <PerformanceDriftImport key={`performance:${model.trim()}`} model={model} />
      <DriftMeasurementForm key={`measurement:${model.trim()}`} model={model} request={authorizedGet} disabled={busy} onSaved={refresh} />
      <DriftHistoryChart history={history} />

      <h3 className="font-semibold text-cyan-300">
        Drift History
      </h3>

      <div className="space-y-2">
        {history.map(item => (
          <div
            key={item.id}
            className="flex flex-wrap justify-between rounded-lg bg-black/30 p-3 text-sm"
          >
            <span className="text-slate-400">
              {new Date(item.created_at).toLocaleString()}
            </span>
            <span className={statusColor(item.report.status)}>
              {item.report.status}
            </span>
            <span>
              Score: {item.report.drift_score}
            </span>
          </div>
        ))}
      </div>

      <p className="text-xs text-slate-500">
        PostgreSQL History · JWT Protection ·
        Threshold-based Drift Detection
      </p>

    </section>
  );
}
