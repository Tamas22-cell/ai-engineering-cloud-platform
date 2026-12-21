'use client';

import AdminAgentMonitoring from '../AdminAgentMonitoring';

export default function MonitoringPage({ accessToken }: { accessToken?: string | null }) {
  return (
    <main className="mx-auto max-w-6xl space-y-4 text-white">
      {accessToken ? (
        <AdminAgentMonitoring accessToken={accessToken} />
      ) : (
        <section className="mx-auto max-w-xl space-y-3 rounded-xl border border-white/10 bg-white/5 p-6">
          <h1 className="text-xl font-semibold">Agent Monitoring</h1>
          <p role="status" className="text-slate-300">
            Sign in with an administrator account in Agents to view global agent metrics.
          </p>
          <a href="/" className="text-cyan-300 underline">Open dashboard</a>
        </section>
      )}
    </main>
  );
}
