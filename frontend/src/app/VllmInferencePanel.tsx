export default function VllmInferencePanel() {
  const metrics = [
    { label: 'Throughput', value: '30.72 token/s' },
    { label: 'Latency', value: '4.17 s' },
    { label: 'Generated Tokens', value: '128' },
    { label: 'GPU Memory', value: '12 GB' },
    { label: 'Inference Engine', value: 'vLLM 0.35.0' },
    { label: 'API Test', value: 'PASS' }
  ];

  return (
    <section className="rounded-xl border border-cyan-500/20 bg-white/5 p-5 space-y-4">
      <h3 className="text-lg font-semibold text-cyan-300">
        GPU Inference Engineering Lab
      </h3>

      <p className="text-sm text-slate-400">
        NVIDIA RTX 3060 | Qwen2.5-0.5B-Instruct
      </p>

      <div className="grid gap-3 sm:grid-cols-3">
        {metrics.map(metric => (
          <div key={metric.label} className="rounded-lg bg-black/30 p-4">
            <p className="text-xs text-slate-400">{metric.label}</p>
            <p className="text-xl font-semibold text-emerald-400">
              {metric.value}
            </p>
          </div>
        ))}
      </div>

      <p className="text-xs text-slate-400">
        Recorded local benchmark: 2026-12-12.
        Single API request, FP16, WSL2, eager mode.
        Not live telemetry or a concurrency benchmark.
      </p>
    </section>
  );
}
