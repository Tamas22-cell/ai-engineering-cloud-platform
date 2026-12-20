import PerformanceChartPanel from './PerformanceChartPanel';
export default function PerformanceView() {
  const tests = [
    { name: 'Baseline', duration: '3 min', vus: 50, requests: '8,244', throughput: '45.56', p95: '6.31 ms', p99: '171.28 ms', limit: '500 ms / 1,000 ms' },
    { name: 'Stress', duration: '5 min', vus: 200, requests: '55,785', throughput: '185.45', p95: '1.15 s', p99: '1.38 s', limit: '1.5 s / 3 s' },
  ];
  return (
    <section className="space-y-5">
      <div className="rounded-2xl border border-cyan-400/20 bg-[#11151C] p-5">
        <p className="text-xs font-semibold tracking-widest text-cyan-300">PERFORMANCE & RESILIENCE</p>
        <h2 className="mt-2 text-2xl font-bold">Load testing results</h2>
        <p className="mt-2 text-sm text-[#9AA3AE]">Recorded local k6 health-endpoint tests · December 20, 2026. Historical measurements reported by the project owner, not live production telemetry or AI inference load.</p>
      </div>
      <div className="grid gap-3 sm:grid-cols-3">
        {[
          ['Total requests', '64,029'],
          ['Failed requests', '0'],
          ['Peak virtual users', '200'],
        ].map(([label, value]) => (
          <div key={label} className="rounded-xl border border-white/10 bg-[#11151C] p-4">
            <p className="text-sm text-[#9AA3AE]">{label}</p>
            <p className="mt-1 text-2xl font-semibold text-emerald-300">{value}</p>
          </div>
        ))}
      </div>
      <PerformanceChartPanel />
      <div className="grid gap-4 lg:grid-cols-2">
        {tests.map(test => (
          <article key={test.name} className="rounded-xl border border-white/10 bg-[#11151C] p-5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-lg font-semibold">{test.name}</h3>
              <span className="text-sm text-emerald-300">Thresholds passed</span>
            </div>
            <dl className="mt-4 grid grid-cols-2 gap-3 text-sm">
              {[
                ['Duration', test.duration], ['Peak VUs', test.vus],
                ['Requests', test.requests], ['Requests/s', test.throughput],
                ['P95', test.p95], ['P99', test.p99],
              ].map(([label, value]) => (
                <div key={label} className="rounded-lg bg-white/5 p-3">
                  <dt className="text-[#9AA3AE]">{label}</dt><dd className="mt-1 font-semibold">{value}</dd>
                </div>
              ))}
            </dl>
            <p className="mt-3 text-xs text-[#9AA3AE]">P95 / P99 thresholds: {test.limit}. HTTP request failure rate: 0%.</p>
          </article>
        ))}
      </div>
      <div className="rounded-xl border border-white/10 bg-[#11151C] p-5">
        <h3 className="text-lg font-semibold">Resilience validation</h3>
        <div className="mt-3 space-y-3 text-sm">
          <p><span className="text-emerald-300">Observed locally:</span> PostgreSQL outage simulation returned liveness HTTP 200 and readiness HTTP 503; database readiness recovered after restart.</p>
          <p><span className="text-cyan-300">Implemented:</span> retry policies, provider timeouts and circuit breakers.</p>
          <p><span className="text-amber-300">Not fully verified:</span> Redis outage recovery, production performance baseline and AI inference load testing.</p>
        </div>
        <a className="mt-4 inline-block text-sm text-cyan-300 underline" href="https://github.com/Tamas22-cell/ai-engineering-cloud-platform/tree/main/load-tests" target="_blank" rel="noopener noreferrer">k6 and chaos test scripts</a>
      </div>
    </section>
  );
}
