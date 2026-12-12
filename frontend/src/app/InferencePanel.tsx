'use client';

export default function InferencePanel() {
  const metrics = [
    ['Generation speed', '30.75 tok/s'],
    ['First token latency', '164 ms'],
    ['Average response time', '2.83 s'],
    ['Successful requests', '3/3'],
    ['Generated tokens', '249'],
    ['Failed requests', '0'],
  ];

  return (
    <section className="rounded-xl border border-cyan-500/20 bg-white/5 p-5 space-y-4">
      <h3 className="font-semibold text-cyan-300">
        vLLM GPU Inference Lab
      </h3>
      <p className="text-sm text-slate-400">
        RTX 3060 12GB | Qwen2.5-0.5B | FP16 | vLLM 0.35.0
      </p>
      <div className="grid gap-3 sm:grid-cols-3">
        {metrics.map(([name, value]) => (
          <div key={name} className="rounded-lg bg-black/30 p-4">
            <p className="text-xs text-slate-400">{name}</p>
            <p className="text-2xl font-semibold text-emerald-400">
              {value}
            </p>
          </div>
        ))}
      </div>
      <p className="text-xs text-slate-400">
        Recorded local benchmark: 2026-12-12.
        Generation speed estimated from inter-token latency.
        Three requests only. Not live telemetry.
      </p>
    </section>
  );
}
