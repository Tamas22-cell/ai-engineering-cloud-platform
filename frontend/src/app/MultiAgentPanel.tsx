
export default function MultiAgentPanel() {
  const agents = [
    {
      name: "Research Agent",
      role: "Technical Analysis",
      icon: "🔍",
    },
    {
      name: "Coding Agent",
      role: "Software Engineering",
      icon: "💻",
    },
    {
      name: "Security Agent",
      role: "Security Analysis",
      icon: "🛡️",
    },
  ];

  const metrics = [
    { label: "Workflow Duration", value: "48.69 s" },
    { label: "Synthesis Duration", value: "28.50 s" },
    { label: "Regression Tests", value: "8/8 PASS" },
    { label: "API Security", value: "2/2 PASS" },
    { label: "PostgreSQL Persistence", value: "PASS" },
    { label: "External LLM Cost", value: "$0" },
  ];

  return (
    <section className="rounded-xl border border-cyan-500/30 bg-white/5 p-6 space-y-6">

      <div>
        <h3 className="text-xl font-semibold text-cyan-300">
          Multi-Agent Orchestration Lab
        </h3>
        <p className="text-sm text-slate-400">
          LangGraph · vLLM · NVIDIA RTX 3060 · PostgreSQL
        </p>
      </div>

      <div className="rounded-xl bg-black/30 p-5 space-y-4">

        <div className="text-center rounded-lg border border-cyan-500/40 bg-cyan-500/10 p-4">
          <div className="text-2xl">🧠</div>
          <div className="font-bold text-cyan-300">
            Supervisor Agent
          </div>
          <div className="text-xs text-slate-400">
            Dynamic Task Routing
          </div>
        </div>

        <div className="text-center text-cyan-400 text-xl">
          ↓
        </div>

        <div className="text-center text-xs text-cyan-300">
          PARALLEL EXECUTION
        </div>

        <div className="grid gap-3 sm:grid-cols-3">
          {agents.map(agent => (
            <div
              key={agent.name}
              className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-4 text-center"
            >
              <div className="text-2xl">{agent.icon}</div>
              <div className="font-semibold text-emerald-400">
                {agent.name}
              </div>
              <div className="text-xs text-slate-400">
                {agent.role}
              </div>
            </div>
          ))}
        </div>

        <div className="text-center text-cyan-400 text-xl">
          ↓
        </div>

        <div className="rounded-lg border border-purple-500/30 bg-purple-500/10 p-4 text-center">
          <div className="font-bold text-purple-300">
            Synthesis Agent
          </div>
          <div className="text-xs text-slate-400">
            Result Aggregation
          </div>
        </div>

        <div className="text-center text-cyan-400 text-xl">
          ↓
        </div>

        <div className="rounded-lg bg-slate-800 p-4 text-center">
          <div className="font-semibold text-cyan-300">
            PostgreSQL Persistence
          </div>
          <div className="text-xs text-slate-400">
            Run Metadata · Timing · User Isolation
          </div>
        </div>

      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        {metrics.map(metric => (
          <div
            key={metric.label}
            className="rounded-lg bg-black/30 p-4"
          >
            <p className="text-xs text-slate-400">
              {metric.label}
            </p>
            <p className="text-xl font-bold text-emerald-400">
              {metric.value}
            </p>
          </div>
        ))}
      </div>

      <div className="flex flex-wrap gap-2">
        {[
          "Dynamic Routing",
          "Parallel Execution",
          "Shared State",
          "Fault Tolerance",
          "Execution Tracing",
          "JWT Authentication",
          "Redis Rate Limiting",
          "GPU Inference",
        ].map(feature => (
          <span
            key={feature}
            className="rounded-full border border-cyan-500/20 bg-cyan-500/10 px-3 py-1 text-xs text-cyan-300"
          >
            {feature}
          </span>
        ))}
      </div>

      <p className="text-xs text-slate-400">
        Recorded local engineering validation: 2026-12-13.
        Architecture visualization and recorded test metrics,
        not live cloud telemetry.
        Full authenticated workflow persistence and model
        quality validation are pending.
      </p>

    </section>
  );
}
