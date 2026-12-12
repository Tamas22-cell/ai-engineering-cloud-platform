'use client';

export default function PrivacySecurityPanel() {
  const checks = [
    'Email Detection',
    'Phone Detection',
    'IP Detection',
    'API Secret Detection',
    'Data Anonymization',
    'Safe Text Validation',
    'Secure Logging'
  ];

  return (
    <section className="rounded-xl border border-cyan-500/20 bg-white/5 p-5 space-y-4">
      <h3 className="font-semibold text-cyan-300">
        Privacy & Security Lab
      </h3>

      <div className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-lg bg-black/30 p-4">
          <p className="text-sm text-slate-400">Local Tests</p>
          <p className="text-2xl text-emerald-400">7/7</p>
        </div>

        <div className="rounded-lg bg-black/30 p-4">
          <p className="text-sm text-slate-400">Test Pass Rate</p>
          <p className="text-2xl text-emerald-400">100%</p>
        </div>

        <div className="rounded-lg bg-black/30 p-4">
          <p className="text-sm text-slate-400">Unauthorized API Test</p>
          <p className="text-2xl text-cyan-300">401</p>
        </div>
      </div>

      {checks.map(check => (
        <div key={check} className="flex justify-between border-b border-white/10 py-2">
          <span>{check}</span>
          <span className="text-emerald-400">PASS</span>
        </div>
      ))}

      <p className="text-xs text-slate-400">
        Recorded local tests: 2026-12-12.
        Regex-based detection. Not live telemetry or a complete security audit.
      </p>
    </section>
  );
}
