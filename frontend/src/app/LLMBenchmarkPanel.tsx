import LlmMetricChart from './LlmMetricChart';
import { scalingMetrics } from './operationalMetrics.mjs';

type BenchmarkResult = {
  concurrency: number;
  requests: number;
  successful: number;
  failed: number;
  error_rate_percent: number;
  latency_p50: number | null;
  latency_p95: number | null;
  latency_p99: number | null;
  average_ttft_ms: number | null;
  throughput_tokens_per_second: number;
};

type BenchmarkReport = {
  timestamp: string;
  model: string;
  engine: string;
  results: BenchmarkResult[];
};

export default function LLMBenchmarkPanel({
  report,
}: {
  report: BenchmarkReport;
}) {
  const results = report.results;
  const baseline = results.find(r => r.concurrency === 1)?.throughput_tokens_per_second ?? 0;

  const peak = Math.max(
    0,
    ...results.map(r => r.throughput_tokens_per_second)
  );

  const total = results.reduce((s, r) => s + r.requests, 0);
  const successful = results.reduce((s, r) => s + r.successful, 0);
  const failed = results.reduce((s, r) => s + r.failed, 0);

  const format = (value: number | null) =>
    value === null ? "N/A" : value.toFixed(2);

  return (
    <section className="rounded-xl border border-cyan-500/30 bg-white/5 p-6 space-y-6">

      <div>
        <h3 className="text-xl font-semibold text-cyan-300">
          LLM Performance Benchmark Lab
        </h3>
        <p className="text-sm text-slate-400">
          NVIDIA RTX 3060 · {report.engine} · {report.model}
        </p>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        {[
          { label: "Peak Throughput", value: `${peak.toFixed(2)} tok/s` },
          { label: "Successful Requests", value: `${successful}/${total}` },
          { label: "Error Rate", value: total ? `${(failed / total * 100).toFixed(2)}%` : "N/A" },
        ].map(metric => (
          <div key={metric.label} className="rounded-lg bg-black/30 p-4">
            <p className="text-xs text-slate-400">{metric.label}</p>
            <p className="text-2xl font-bold text-emerald-400">
              {metric.value}
            </p>
          </div>
        ))}
      </div>

      <div className="space-y-4">
        <h4 className="font-semibold text-cyan-300">
          Concurrency Scaling
        </h4>

        {results.map(r => (
          <div key={r.concurrency} className="space-y-2">
            <div className="flex justify-between text-sm">
              <span>{r.concurrency} concurrent requests</span>
              <span className="text-emerald-400">
                {r.throughput_tokens_per_second.toFixed(2)} tok/s
              </span>
            </div>

            <div className="h-3 rounded-full bg-slate-800">
              <div
                className="h-3 rounded-full bg-cyan-500"
                style={{
                  width: `${peak ? r.throughput_tokens_per_second / peak * 100 : 0}%`,
                }}
              />
            </div>
          </div>
        ))}
      </div>

      <LlmMetricChart results={results} />

      <div className="overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="text-cyan-300">
            <tr>
              {["Concurrency", "P50 (s)", "P95 (s)", "P99 (s)", "TTFT (ms)", "Speedup", "Efficiency", "Success"].map(h => (
                <th key={h} className="p-3">{h}</th>
              ))}
            </tr>
          </thead>

          <tbody>
            {results.map(r => (
              <tr key={r.concurrency} className="border-t border-slate-700">
                <td className="p-3">{r.concurrency}</td>
                <td className="p-3">{format(r.latency_p50)}</td>
                <td className="p-3">{format(r.latency_p95)}</td>
                <td className="p-3">{format(r.latency_p99)}</td>
                <td className="p-3">{format(r.average_ttft_ms)}</td>
                <td className="p-3">{format(scalingMetrics(r.throughput_tokens_per_second, baseline, r.concurrency).speedup)}×</td>
                <td className="p-3">{format(scalingMetrics(r.throughput_tokens_per_second, baseline, r.concurrency).efficiency)}%</td>
                <td className="p-3 text-emerald-400">
                  {r.successful}/{r.requests}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <p className="text-xs text-slate-400">
        Recorded benchmark: {report.timestamp}.
        Local GPU measurements, not live cloud telemetry. Speedup = throughput / concurrency-1 throughput. Efficiency = speedup / concurrency × 100; it is not GPU utilization.
      </p>
    </section>
  );
}

