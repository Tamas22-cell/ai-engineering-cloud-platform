export default function MonitoringPage() {
  return <main className="mx-auto max-w-xl space-y-4 p-6">
    <h1 className="text-xl font-semibold">Agent Monitoring</h1>
    <p>Global metrics require administrator access. Sign in through Agents, then open Observability in the main dashboard.</p>
    <a href="/" className="text-cyan-300 underline">Open dashboard</a>
  </main>;
}
