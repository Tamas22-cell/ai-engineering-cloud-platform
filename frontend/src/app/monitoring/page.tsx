"use client";

import { useEffect, useState } from "react";

type Run = {
  timestamp: number;
  duration_ms: number;
  tools_used: string[];
  success: boolean;
};

type Metrics = {
  total_runs: number;
  successful_runs: number;
  failed_runs: number;
  success_rate: number;
  average_duration_ms: number;
  recent_runs: Run[];
};

export default function MonitoringPage() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  async function refresh() {
    try {
      const response = await fetch("/api/agent-metrics", {
        cache: "no-store",
      });

      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }

      setMetrics(await response.json());
      setError("");
    } catch (err) {
      setMetrics(null);
      setError(err instanceof Error ? err.message : "Connection failed");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void refresh();
    const timer = setInterval(() => void refresh(), 30000);
    return () => clearInterval(timer);
  }, []);

  const cards = [
    ["Total runs", metrics?.total_runs ?? "—"],
    ["Successful", metrics?.successful_runs ?? "—"],
    ["Failed", metrics?.failed_runs ?? "—"],
    ["Success rate", metrics ? `${metrics.success_rate}%` : "—"],
    ["Average latency", metrics ? `${metrics.average_duration_ms} ms` : "—"],
  ];

  return (
    <section className="text-white">
      <div className="mx-auto max-w-6xl space-y-8">
        <header className="space-y-2">
          <h1 className="text-3xl font-bold">AI Agent Monitoring</h1>
          <p className="text-slate-400">
            LangGraph / Qwen3 / Quantum / Blockchain MCP
          </p>
          <button
            onClick={() => void refresh()}
            className="rounded-lg bg-cyan-600 px-4 py-2"
          >
            Refresh metrics
          </button>
        </header>

        {loading && <p>Loading metrics...</p>}
        {error && <p className="text-red-400">API error: {error}</p>}

        <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          {cards.map(([label, value]) => (
            <div
              key={label}
              className="rounded-xl border border-white/10 bg-white/5 p-5"
            >
              <p className="text-sm text-slate-400">{label}</p>
              <p className="mt-2 text-2xl font-bold">{value}</p>
            </div>
          ))}
        </section>

        <section className="rounded-xl border border-white/10 bg-white/5 p-5">
          <h2 className="mb-4 text-xl font-semibold">Recent Agent Runs</h2>

          <div className="space-y-3">
            {metrics?.recent_runs.map((run, index) => (
              <div
                key={`${run.timestamp}-${index}`}
                className="flex flex-wrap justify-between gap-3 rounded-lg border border-white/10 p-3"
              >
                <div>
                  <p className="font-medium">
                    {run.tools_used.join(", ") || "No tools"}
                  </p>
                  <p className="text-xs text-slate-400">
                    {new Date(run.timestamp * 1000).toLocaleString()}
                  </p>
                </div>
                <div className="text-right">
                  <p>{run.duration_ms.toFixed(0)} ms</p>
                  <p className={run.success ? "text-green-400" : "text-red-400"}>
                    {run.success ? "Success" : "Failed"}
                  </p>
                </div>
              </div>
            ))}

            {metrics?.recent_runs.length === 0 && (
              <p className="text-slate-400">No Agent runs recorded yet.</p>
            )}
          </div>
        </section>
      </div>
    </section>
  );
}
