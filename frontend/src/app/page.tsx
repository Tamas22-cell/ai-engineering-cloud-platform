'use client';

import { useEffect, useState } from 'react';
import type { ReactNode } from 'react';
import RagView from './RagView';
import RagTimingChart from './RagTimingChart';
import AgentsView from './AgentsView';
import MonitoringPage from './monitoring/page';
import MlopsView from './MlopsView';
import QuantumView from './QuantumView';
import LiveApiObservability from './LiveApiObservability';
import AdminAgentMonitoring from './AdminAgentMonitoring';
import { CiRunChart, ServiceDependencyChart } from './InfrastructureCharts';
import AuditEventChart from './AuditEventChart';
import SkillsEvidencePanel from './SkillsEvidencePanel';
import ProductionSmokePanel from './ProductionSmokePanel';
import WorkspaceExplorer from './WorkspaceExplorer';
import DataEngineeringView from './DataEngineeringView';
import FinOpsView from './FinOpsView';
import AiSecurityLab from './AiSecurityLab';
import PerformanceView from './PerformanceView';
import { QualityView, RecoveryView, ReadinessView } from './ValidationViews';
import { LlmOpsView, AgentControlView, GovernanceView, AutomationView } from './OperationsViews';

type SharedAuth = { access_token: string; refresh_token: string };

type ApiStatus = 'checking' | 'online' | 'offline';

type HealthResponse = {
  status: string;
  database?: string;
};

type IntegrationHealth = { redis: 'connected' | 'disconnected'; langfuse: 'configured' | 'not_configured' };

const API_URL = (process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000').replace(/\/$/, '');

const navItems = [
  { id: 'overview', label: 'Overview', icon: '◉' },
  { id: 'agents', label: 'Agents', icon: '⚡' },
  { id: 'monitoring', label: 'Agent Monitoring', icon: '📈' },
  { id: 'rag', label: 'RAG', icon: '📚' },
  { id: 'mlops', label: 'MLOps', icon: '🧪' },
  { id: 'quantum', label: 'Quantum AI', icon: '⚛️' },
  { id: 'data', label: 'Data Eng', icon: '🔄' },
  { id: 'devops', label: 'DevOps', icon: '🚀' },
  { id: 'infra', label: 'Infrastructure', icon: '☁️' },
  { id: 'observability', label: 'Observability', icon: '📊' },
  { id: 'finops', label: 'FinOps', icon: '💰' },
  { id: 'security', label: 'Security', icon: '🔒' },
  { id: 'skills', label: 'Skills', icon: '🎯' },
  { id: 'performance', label: 'Performance', icon: '📈' },
  { id: 'quality', label: 'AI Quality', icon: '🧠' },
  { id: 'recovery', label: 'Disaster Recovery', icon: '💾' },
  { id: 'readiness', label: 'Production Readiness', icon: '📋' },
  { id: 'llmops', label: 'LLMOps', icon: '⚙️' },
  { id: 'agent-control', label: 'Agent Control', icon: '🤖' },
  { id: 'governance', label: 'AI Governance', icon: '🛡️' },
  { id: 'automation', label: 'Automation Hub', icon: '🔗' },
];

export default function HomePage() {
  const [active, setActive] = useState('overview');
  const [menuOpen, setMenuOpen] = useState(false);
  function navigate(page: string) {
    if (!navItems.some(item => item.id === page)) return;
    setActive(page);
    setMenuOpen(false);
  }
  const [auth, setAuth] = useState<SharedAuth | null>(null);
  const [authRestored, setAuthRestored] = useState(false);

  useEffect(() => {
    let cancelled = false;
    async function restoreSession() {
      try {
        const saved = window.sessionStorage.getItem('ai-engineering-auth');
        if (!saved) return;
        const parsed: unknown = JSON.parse(saved);
        if (!parsed || typeof parsed !== 'object' ||
            !('access_token' in parsed) || !('refresh_token' in parsed) ||
            typeof parsed.access_token !== 'string' ||
            typeof parsed.refresh_token !== 'string') {
          window.sessionStorage.removeItem('ai-engineering-auth');
          return;
        }
        const tokens: SharedAuth = { access_token: parsed.access_token, refresh_token: parsed.refresh_token };
        // Refresh before mounting protected modules, avoiding stale-token sign-in prompts.
        try {
          const response = await fetch(`${API_URL}/auth/refresh`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: tokens.refresh_token }),
            signal: AbortSignal.timeout(12000),
          });
          if (response.ok) {
            const refreshed = (await response.json()) as SharedAuth;
            if (!cancelled) setAuth(refreshed);
          } else if (response.status === 400 || response.status === 401 || response.status === 403) {
            window.sessionStorage.removeItem('ai-engineering-auth');
          } else if (!cancelled) {
            setAuth(tokens); // Temporary server error: retain the existing session.
          }
        } catch {
          if (!cancelled) setAuth(tokens); // Network outage must not silently log out.
        }
      } catch {
        window.sessionStorage.removeItem('ai-engineering-auth');
      } finally {
        if (!cancelled) setAuthRestored(true);
      }
    }
    void restoreSession();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    if (!authRestored) return;
    try {
      if (auth) window.sessionStorage.setItem('ai-engineering-auth', JSON.stringify(auth));
      else window.sessionStorage.removeItem('ai-engineering-auth');
    } catch {
      // Private browsing can disable session storage; in-memory login still works.
    }
  }, [auth, authRestored]);
  const [ragTelemetry, setRagTelemetry] = useState<{ step_timings_ms?: Record<string, number>; usage?: { model?: string; input_tokens?: number; output_tokens?: number; total_tokens?: number; estimated_cost_usd?: string | null }; verified?: boolean } | null>(null);
  useEffect(() => { setRagTelemetry(null); }, [auth?.access_token]);

  return (
    <div className="flex min-h-screen flex-col md:flex-row">
      {/* Sidebar */}
      <aside className="w-full md:w-64 shrink-0 bg-[#11151C] border-r border-white/5 flex flex-col">
        <div className="p-5 border-b border-white/5">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-cyan-400 to-violet-500 flex items-center justify-center text-sm font-bold">
              AI
            </div>
            <div>
              <div className="font-semibold text-sm">AI Engineering</div>
              <div className="text-[11px] text-[#9AA3AE]">
                Cloud Platform
              </div>
            </div>
          </div>
        </div>

        <button type="button" className="m-3 rounded-lg border border-white/15 p-3 text-left text-sm md:hidden" aria-expanded={menuOpen} aria-controls="workspace-navigation" onClick={() => setMenuOpen(open => !open)}>{menuOpen ? "Hide" : "Show"} dashboards · {navItems.length}</button>
        <nav id="workspace-navigation" aria-label="Workspace dashboards" className={`${menuOpen ? "grid" : "hidden"} flex-1 p-3 grid-cols-2 sm:grid-cols-3 md:block gap-1`}>
          {navItems.map((item) => (
            <button
              key={item.id}
              type="button"
              aria-current={active === item.id ? "page" : undefined}
              onClick={() => navigate(item.id)}
              className={`w-full flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
                active === item.id
                  ? 'bg-white/10 text-white'
                  : 'text-[#9AA3AE] hover:bg-white/5 hover:text-white'
              }`}
            >
              <span className="text-base">{item.icon}</span>
              {item.label}
            </button>
          ))}
        </nav>

        <div className="p-4 border-t border-white/5">
          <div className="flex items-center gap-2 text-xs text-emerald-400">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
            Production frontend · live checks by module
          </div>
        </div>
      </aside>

      {/* Main */}
      <div className="min-w-0 flex-1 flex flex-col">
        <header className="min-h-14 gap-2 border-b border-white/5 flex items-center justify-between px-4 py-2 md:px-6 bg-[#0B0E13]/80 backdrop-blur">
          <h1 className="text-lg font-semibold capitalize">
            {navItems.find(item => item.id === active)?.label ?? 'Overview'}
          </h1>

          <div className="flex items-center gap-4 text-sm text-[#9AA3AE]">
            <span className="hidden sm:inline">AI Engineering workspace</span>
            <div className="w-8 h-8 rounded-full bg-gradient-to-br from-cyan-400 to-violet-500" />
          </div>
        </header>

        <main id="workspace-content" className="min-w-0 flex-1 p-4 md:p-6 overflow-auto">
          {!authRestored && ['agents', 'rag', 'mlops', 'finops', 'agent-control', 'governance'].includes(active) && <p role="status" className="text-sm text-slate-400">Restoring session…</p>}
          {active === 'quantum' && <QuantumView auth={auth} setAuth={setAuth} />}
          {active === 'overview' && <OverviewView onNavigate={navigate} auth={auth} />}
          {active === 'agents' && authRestored && <AgentsView auth={auth} setAuth={setAuth} />}
          {active === 'monitoring' && (authRestored
            ? <MonitoringPage accessToken={auth?.access_token ?? null} />
            : <p role="status" className="text-sm text-slate-400">Restoring session…</p>)}
          {active === 'rag' && authRestored && (
            <RagView onTelemetry={setRagTelemetry} auth={auth} setAuth={setAuth} />
          )}
          {active === 'mlops' && authRestored && (
            <MlopsView auth={auth} setAuth={setAuth} />
          )}
          {active === 'data' && (
            <DataEngineeringView />
          )}
          {active === 'devops' && (
            <DevOpsView />
          )}
          {active === 'infra' && (
            <InfrastructureView auth={auth} />
          )}
          {active === 'observability' && (
            <ObservabilityView key={auth?.access_token ?? 'anonymous'} telemetry={auth ? ragTelemetry : null} auth={auth} />
          )}
          {active === 'finops' && authRestored && (
            <FinOpsView key={auth?.access_token ?? "anonymous"} auth={auth} onNavigate={navigate} />
          )}
          {active === 'security' && (
            <SecurityView key={auth?.access_token ?? 'anonymous'} auth={auth} setAuth={setAuth} />
          )}
          {active === 'skills' && <SkillsView onNavigate={navigate} auth={auth} />}
          {active === 'performance' && <PerformanceView />}
          {active === 'quality' && <QualityView />}
          {active === 'recovery' && <RecoveryView />}
          {active === 'readiness' && <ReadinessView />}
          {active === 'llmops' && <LlmOpsView onNavigate={navigate} />}
          {active === 'agent-control' && authRestored && <AgentControlView auth={auth} onNavigate={navigate} />}
          {active === 'governance' && authRestored && <GovernanceView auth={auth} onNavigate={navigate} />}
          {active === 'automation' && <AutomationView onNavigate={navigate} />}
        </main>
      </div>
    </div>
  );
}

function OverviewView({ onNavigate, auth }: { onNavigate: (page: string) => void; auth: SharedAuth | null }) {
  const [apiStatus, setApiStatus] = useState<ApiStatus>('checking');
  const [databaseStatus, setDatabaseStatus] = useState('Unknown');
  const [integrationStatus, setIntegrationStatus] = useState<IntegrationHealth | null>(null);

  useEffect(() => {
    let active = true;
    let checking = false;
    async function checkBackend() {
      if (!active || checking || document.hidden) return;
      checking = true;
      try {
      try {
        const live = await fetch('/backend/health/live', { cache: 'no-store', signal: AbortSignal.timeout(20000) });
        if (!active) return;
        if (!live.ok) throw new Error(`HTTP ${live.status}`);
        setApiStatus('online');
      } catch {
        if (!active) return;
        setApiStatus('offline');
        setDatabaseStatus('Unavailable');
        setIntegrationStatus(null);
        return;
      }

      try {
        const ready = await fetch('/backend/health/ready', { cache: 'no-store', signal: AbortSignal.timeout(20000) });
        if (!active) return;
        const data: HealthResponse = await ready.json();
        setDatabaseStatus(ready.ok && data.status === 'ready' && data.database === 'connected' ? 'Connected' : 'Not ready');
      } catch {
        if (active) setDatabaseStatus('Unavailable');
      }

      try {
        const integrations = await fetch('/backend/health/integrations', { cache: 'no-store', signal: AbortSignal.timeout(20000) });
        if (!integrations.ok) throw new Error(`HTTP ${integrations.status}`);
        const result = await integrations.json() as IntegrationHealth;
        if (active) setIntegrationStatus(result);
      } catch {
        if (active) setIntegrationStatus(null);
      }
      } finally { checking = false; }
    }

    void checkBackend();
    const interval = window.setInterval(() => void checkBackend(), 15000);
    return () => { active = false; window.clearInterval(interval); };
  }, []);

  const modules = [
    {
      title: 'AI Agent Orchestration',
      detail: 'Authenticated chat modes and saved workflow runs; availability is shown in Agents.',
      state: auth ? 'Available in Agents · signed in' : 'Available in Agents · sign-in required',
    },
    {
      title: 'RAG & Knowledge Retrieval',
      detail: 'PDF upload, indexing and source-linked retrieval; account required.',
      state: auth ? 'Available in RAG · signed in' : 'Available in RAG · sign-in required',
    },
    {
      title: 'MLOps',
      detail: 'Synthetic training, verified artifact versions, active inference, rollback preflight and aggregate input-drift signals.',
      state: 'Available in MLOps · activation admin-only',
    },
    {
      title: 'Data Engineering · CSV Quality Profiler',
      detail: 'Live CSV upload, schema inspection, missing values, unique values and duplicate-row checks. Browser-only processing.',
      state: 'Implemented · Open Data Eng to run a local CSV analysis',
    },
    {
      title: 'Cloud & CI/CD',
      detail: 'GitHub CI, Docker Compose and Kubernetes checks passed; local Terraform apply succeeded on December 20. Managed production Kubernetes remains unverified.',
      state: 'CI checks passed · open DevOps for details',
    },
    {
      title: 'Observability',
      detail: 'RAG timings and saved Agent runs; Langfuse OTLP export is configured with an authenticated delivery probe.',
      state: 'FastAPI request spans · Langfuse export state in Observability',
    },
    {
      title: 'Security & Access',
      detail: 'JWT, RBAC, rate limiting, CORS and automated scanning implemented. Independent production security assessment remains open.',
      state: 'JWT/RBAC implemented · privileged actions role-gated',
    },
    {
      title: 'FinOps',
      detail: 'Per-user measured RAG token usage and optional cost estimate; provider cloud billing is not connected.',
      state: auth ? 'Available in FinOps · signed in' : 'Available in FinOps · sign-in required',
    },
  ];

  const platformValue =
    apiStatus === 'checking'
      ? 'Checking...'
      : apiStatus === 'online'
        ? 'Online'
        : 'Offline';

  const platformDetail =
    apiStatus === 'online'
      ? `FastAPI reachable · PostgreSQL: ${databaseStatus}`
      : apiStatus === 'checking'
        ? 'Connecting to backend...'
        : 'FastAPI unreachable from this browser';

  return (
    <div className="space-y-6 max-w-7xl">
      <div className="rounded-2xl border border-cyan-500/25 bg-gradient-to-r from-cyan-500/10 to-violet-500/10 p-6">
        <span className="text-xs uppercase tracking-widest text-cyan-300">
          Live engineering workspace
        </span>

        <h2 className="text-3xl font-semibold mt-3">
          AI Engineering Cloud Platform
        </h2>

        <p className="text-[#B8C6D6] mt-3 leading-relaxed">
          Use this workspace for agent workflows, private PDF RAG, model training and versioning, and CSV quality analysis. Each module shows its own API and account status; sample data is never presented as production telemetry.
        </p>

        <a
          className="inline-block mt-4 text-cyan-300 underline"
          href="https://quantum-ai-showcase.vercel.app/"
          target="_blank"
          rel="noopener noreferrer"
        >
          View my Showcase
        </a>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <MetricCard
          label="Platform status"
          value={platformValue}
          detail={platformDetail}
          accent={apiStatus === 'online' ? 'emerald' : 'cyan'}
        />

        <MetricCard
          label="Live AI agents"
          value="Code available"
          detail={apiStatus === 'online' ? 'Backend reachable · agent requests not verified' : 'Agent API implemented · backend offline'}
          accent="violet"
        />

        <MetricCard
          label="Langfuse traces"
          value={integrationStatus ? integrationStatus.langfuse === 'configured' ? 'Configured' : 'Not configured' : 'Checking...'}
          detail={integrationStatus?.langfuse === 'configured' ? 'FastAPI OTLP export enabled · trace delivery not yet confirmed' : 'Live integration health is checked by the backend'}
          accent={integrationStatus?.langfuse === 'configured' ? 'cyan' : 'amber'}
        />

        <MetricCard
          label="Authorization / RBAC"
          value="Implemented"
          detail="JWT/RBAC in code · production access unverified"
          accent="amber"
        />
      </div>

      <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/5 p-5">
        <div className="text-xs uppercase tracking-widest text-cyan-300">New working module</div>
        <h3 className="mt-2 text-xl font-semibold">Data Engineering · CSV Quality Profiler</h3>
        <p className="mt-2 text-sm text-[#B8C6D6]">Analyze a real CSV in your browser: missing values, duplicate rows, column uniqueness and sample values. No backend upload required.</p>
        <button type="button" onClick={() => onNavigate('data')} className="mt-4 rounded-lg bg-cyan-500 px-4 py-2 text-sm font-semibold text-slate-950 hover:bg-cyan-400">Open Data Engineering</button>
      </div>

      <div className="rounded-2xl border border-white/10 bg-[#11151C] p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xl font-semibold">Engineering validation & operations</h3>
          <span className="text-xs text-cyan-300">{navItems.length} workspace views</span>
        </div>
        <p className="text-sm text-[#9AA3AE]">Recorded results and existing operational tools. Local measurements are separate from live service status.</p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { id: 'performance', label: 'Performance', detail: '64,029 local health requests' },
            { id: 'quality', label: 'AI Quality', detail: '24-query retrieval benchmark' },
            { id: 'recovery', label: 'Disaster Recovery', detail: '18-table local restore' },
            { id: 'readiness', label: 'Production Readiness', detail: 'Release candidate evidence' },
            { id: 'llmops', label: 'LLMOps', detail: 'Recorded GPU benchmark' },
            { id: 'agent-control', label: 'Agent Control', detail: 'Human approval workflow' },
            { id: 'governance', label: 'AI Governance', detail: 'Prompt versions and security' },
            { id: 'automation', label: 'Automation Hub', detail: 'Integration inventory' },
          ].map(item => (
            <button type="button" key={item.id} onClick={() => onNavigate(item.id)} className="rounded-xl border border-white/10 bg-white/5 p-3 text-left hover:border-cyan-400/40">
              <span className="block text-sm font-semibold text-cyan-300">{item.label}</span>
              <span className="mt-1 block text-xs text-[#9AA3AE]">{item.detail}</span>
            </button>
          ))}
        </div>
      </div>

      <WorkspaceExplorer items={navItems} onNavigate={onNavigate} />
      <h3 className="text-lg font-semibold">Engineering modules</h3>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {modules.map((module) => (
          <Card key={module.title} title={module.title}>
            <p className="text-[#9AA3AE] text-sm min-h-10">
              {module.detail}
            </p>
            <div className={`mt-3 text-xs ${module.state.startsWith('Partly') ? 'text-amber-300' : module.state.startsWith('CI checks passed') || module.state.startsWith('Implemented') || module.state.startsWith('JWT/RBAC') ? 'text-emerald-300' : 'text-slate-300'}`}>
              {module.state}
            </div>
          </Card>
        ))}
      </div>

      <div className="rounded-xl border border-white/10 bg-white/[0.03] p-4 text-sm text-slate-400">
        Verification policy: only successful real tests and authenticated
        integrations can change a module to Verified. Demo data is never
        presented as production telemetry.
      </div>
    </div>
  );
}

function MetricCard({
  label,
  value,
  detail,
  accent,
}: {
  label: string;
  value: string;
  detail: string;
  accent: string;
}) {
  const accents: Record<string, string> = {
    emerald: 'border-emerald-500/30 bg-emerald-500/5',
    cyan: 'border-cyan-500/30 bg-cyan-500/5',
    violet: 'border-violet-500/30 bg-violet-500/5',
    amber: 'border-amber-500/30 bg-amber-500/5',
  };

  return (
    <div className={`rounded-xl border p-4 ${accents[accent]}`}>
      <div className="text-xs text-[#9AA3AE]">{label}</div>
      <div className="text-2xl font-semibold mt-1">{value}</div>
      <div className="text-[11px] text-[#9AA3AE] mt-1">{detail}</div>
    </div>
  );
}

function Card({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="rounded-xl border border-white/5 bg-[#11151C] p-4">
      <h3 className="text-sm font-medium mb-3">{title}</h3>
      {children}
    </div>
  );
}

function MiniChart({ color }: { color: string }) {
  const bars = [45, 62, 48, 78, 55, 68, 52];
  const bg = color === 'cyan' ? 'bg-cyan-400/70' : 'bg-violet-400/70';

  return (
    <div className="h-32 flex items-end gap-1.5 px-1">
      {bars.map((height, index) => (
        <div
          key={index}
          className={`flex-1 ${bg} rounded-t-sm`}
          style={{ height: `${height}%` }}
        />
      ))}
    </div>
  );
}

function Placeholder({
  title,
  phase,
}: {
  title: string;
  phase: string;
}) {
  return (
    <div className="rounded-xl border border-white/5 bg-[#11151C] p-8 text-center max-w-2xl">
      <h2 className="text-xl font-semibold">{title}</h2>
      <p className="text-[#9AA3AE] mt-2">
        This module will be implemented in {phase}.
      </p>
      <p className="text-xs text-[#9AA3AE] mt-4">
        No fake metrics are shown. Integration status: Not Connected
      </p>
    </div>
  );
}

function SkillsView({ onNavigate, auth }: { onNavigate: (page: string) => void; auth: SharedAuth | null }) {
  const [cloudStatus, setCloudStatus] = useState('Checking...');
  type Evidence = { ci: string; infrastructure: string; audit: string; secretScanning: string; releaseChecks: string; commit: string; completedAt: string | null; checkedAt: string; url: string };
  const [ciEvidence, setCiEvidence] = useState<Evidence | null | undefined>(undefined);
  const [securityStatus, setSecurityStatus] = useState('Checking JWT...');

  useEffect(() => {
    let cancelled = false;
    async function verifyCi() {
      try {
        const response = await fetch('/api/readiness-ci', { cache: 'no-store', signal: AbortSignal.timeout(24000) });
        if (!response.ok) throw new Error('CI evidence unavailable');
        const result = await response.json() as Evidence;
        if (!cancelled) setCiEvidence(result);
      } catch {
        if (!cancelled) setCiEvidence(null);
      }
    }
    void verifyCi();
    return () => { cancelled = true; };
  }, []);

  useEffect(() => {
    let cancelled = false;
    const accessToken = auth?.access_token;
    if (!accessToken) { setSecurityStatus('Sign-in required'); return; }
    async function verifySecurity() {
      setSecurityStatus('Checking JWT...');
      try {
        const response = await fetch('/backend/auth/me', { headers: { Authorization: `Bearer ${accessToken}` }, cache: 'no-store', signal: AbortSignal.timeout(12000) });
        if (!cancelled) setSecurityStatus(response.ok ? 'JWT verified' : 'JWT verification failed');
      } catch {
        if (!cancelled) setSecurityStatus('JWT verification unavailable');
      }
    }
    void verifySecurity();
    return () => { cancelled = true; };
  }, [auth?.access_token]);

  useEffect(() => {
    let cancelled = false;

    async function checkCloud() {
      try {
        const [live, ready, integrations] = await Promise.all([
          fetch('/backend/health/live', { cache: 'no-store' }),
          fetch('/backend/health/ready', { cache: 'no-store' }),
          fetch('/backend/health/integrations', { cache: 'no-store' }),
        ]);

        if (!live.ok || !ready.ok || !integrations.ok) {
          throw new Error('Health check failed');
        }

        const data = await integrations.json() as IntegrationHealth;
        if (!cancelled) {
          setCloudStatus(data.redis === 'connected' && data.langfuse === 'configured'
            ? 'Core services online'
            : 'Partially operational');
        }
      } catch {
        if (!cancelled) setCloudStatus('Health check failed');
      }
    }

    void checkCloud();
    return () => { cancelled = true; };
  }, []);
  const ciPending = ciEvidence === undefined ? 'Checking CI...' : 'CI status unavailable';
  const kubernetesStatus = !ciEvidence ? ciPending : ciEvidence.infrastructure === 'passed' ? 'Docker/K8s CI passed'
    : ciEvidence.infrastructure === 'failed' ? 'Docker/K8s CI failed' : 'CI validation not verified';
  const ciStatus = !ciEvidence ? ciPending : ciEvidence.ci === 'passed' ? 'Main CI passed'
    : ciEvidence.ci === 'failed' ? 'Main CI failed' : ciEvidence.ci === 'pending' ? 'Main CI pending' : 'Main CI not verified';
  const auditStatus = ciEvidence?.audit === 'passed' ? 'Dependency audit passed'
    : ciEvidence?.audit === 'failed' ? 'Dependency audit failed' : securityStatus;
  const skills = [
    { name: 'Python Backend', detail: 'FastAPI service, authentication and live health checks.', status: cloudStatus === 'Core services online' ? 'Core services online' : cloudStatus, page: 'overview' },
    { name: 'Cloud Infrastructure', detail: 'Vercel frontend, Render API and PostgreSQL health checks.', status: cloudStatus, page: 'infra' },
    { name: 'Docker / Kubernetes', detail: 'CI checks Docker Compose, Kubernetes manifests and Terraform; no live cluster deployment verified.', status: kubernetesStatus, page: 'devops' },
    { name: 'CI/CD', detail: 'CI evidence tied to the observed main commit, not a production release approval.', status: ciStatus, page: 'devops' },
    { name: 'AI Agent Development', detail: 'Agent chat and saved workflow history.', status: auth ? 'Signed in' : 'Sign-in required', page: 'agents' },
    { name: 'RAG Engineering', detail: 'PDF upload, indexing, Q&A and source citations.', status: auth ? 'Signed in' : 'Sign-in required', page: 'rag' },
    { name: 'MLOps', detail: 'Training, artifact versions, active prediction and verified rollback.', status: 'Admin activation', page: 'mlops' },
    { name: 'Security & Access', detail: `JWT session: ${securityStatus}. ${ciEvidence?.audit === 'passed' ? 'CI dependency audit passed.' : ciEvidence?.audit === 'failed' ? 'CI dependency audit failed.' : 'CI dependency audit not verified.'} This is not a penetration test.`, status: auditStatus, page: 'security' },
  ];

  return (
    <section className="max-w-4xl space-y-4">
      <div>
        <h2 className="text-xl font-semibold">Platform features and readiness</h2>
        <p className="mt-1 text-sm text-[#9AA3AE]">This list shows the application's current capabilities. Features requiring sign-in or external integrations are labeled separately.</p>
      </div>
      <SkillsEvidencePanel items={skills} onNavigate={onNavigate} />
      {ciEvidence ? (
        <a className="inline-block text-xs text-cyan-300 underline" href={ciEvidence.url} target="_blank" rel="noopener noreferrer">
          GitHub CI evidence · {ciEvidence.commit.slice(0, 7)} · checked {new Date(ciEvidence.checkedAt).toLocaleString('hu-HU')}
        </a>
      ) : ciEvidence === null ? (
        <a className="inline-block text-xs text-cyan-300 underline" href="https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/workflows/ci.yml" target="_blank" rel="noopener noreferrer">Check CI evidence on GitHub</a>
      ) : null}

      <div className="rounded-xl border border-white/5 bg-[#11151C] divide-y divide-white/5">
        {skills.map(skill => (
          <div key={skill.name} className="flex flex-col gap-3 px-4 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="min-w-0">
              <div className="font-medium">{skill.name}</div>
              <div className="mt-1 text-xs text-[#9AA3AE]">{skill.detail}</div>
            </div>
            <div className="flex shrink-0 items-center gap-3">
              <span className={`text-xs px-2 py-1 rounded ${skill.status === 'Live runs' || ['API live', 'Live runs', 'Core services online', 'Signed in', 'Docker/K8s CI passed', 'Main CI passed', 'Dependency audit passed', 'JWT verified'].includes(skill.status) ? 'bg-emerald-500/15 text-emerald-300' : skill.status === 'Sign-in required' || skill.status === 'Admin activation' ? 'bg-cyan-500/15 text-cyan-200' : 'bg-amber-500/15 text-amber-300'}`}>{skill.status}</span>
              <button type="button" onClick={() => onNavigate(skill.page)} className="rounded border border-white/15 px-3 py-1.5 text-xs text-slate-200 hover:bg-white/5">Open</button>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
type AgentRunMonitor = { id: string; task: string; status: string; duration_ms: number; created_at: string; step_timings: Record<string, number> };
function ObservabilityView({ telemetry, auth }: { telemetry: { step_timings_ms?: Record<string, number>; usage?: { model?: string; input_tokens?: number; output_tokens?: number; total_tokens?: number; estimated_cost_usd?: string | null }; verified?: boolean } | null; auth: SharedAuth | null }) {
  const [agentRuns, setAgentRuns] = useState<AgentRunMonitor[]>([]);
  const [monitorStatus, setMonitorStatus] = useState('Sign in to view Agent Monitoring history.');
  const [traceExportStatus, setTraceExportStatus] = useState('Checking...');
  const [traceProbeBusy, setTraceProbeBusy] = useState(false);
  useEffect(() => {
    if (!auth) { setAgentRuns([]); setMonitorStatus('Sign in to view Agent Monitoring history.'); return; }
    let cancelled = false;
    async function refresh() {
      try {
        const response = await fetch(`${API_URL}/agents/workflow/runs`, { headers: { Authorization: `Bearer ${auth!.access_token}` }, cache: 'no-store' });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json() as AgentRunMonitor[];
        if (!cancelled) { setAgentRuns(data); setMonitorStatus(data.length ? '' : 'No saved Agent workflow runs yet.'); }
      } catch (error) {
        if (!cancelled) setMonitorStatus(error instanceof Error ? `Agent Monitoring unavailable: ${error.message}` : 'Agent Monitoring unavailable.');
      }
    }
    void refresh();
    const interval = window.setInterval(() => void refresh(), 30000);
    return () => { cancelled = true; window.clearInterval(interval); };
  }, [auth]);
  useEffect(() => {
    let cancelled = false;
    async function checkTraceExport() {
      try {
        const response = await fetch('/backend/health/integrations', { cache: 'no-store', signal: AbortSignal.timeout(8000) });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json() as IntegrationHealth;
        if (!cancelled) setTraceExportStatus(data.langfuse === 'configured' ? 'Keys configured · delivery not yet verified' : 'Not configured');
      } catch {
        if (!cancelled) setTraceExportStatus('Status unavailable');
      }
    }
    void checkTraceExport();
    return () => { cancelled = true; };
  }, []);
  async function verifyLangfuseDelivery() {
    if (!auth || traceProbeBusy) return;
    setTraceProbeBusy(true);
    try {
      const response = await fetch('/backend/health/integrations/langfuse-probe', {
        method: 'POST',
        headers: { Authorization: `Bearer ${auth.access_token}` },
        cache: 'no-store',
        signal: AbortSignal.timeout(15000),
      });
      const result = await response.json() as { status?: string; checked_at?: string; detail?: string };
      if (!response.ok) {
        const message = response.status === 401 ? 'Session expired · sign in again'
          : response.status === 403 ? 'Admin or developer role required'
          : result.detail ?? `Langfuse probe failed (HTTP ${response.status})`;
        setTraceExportStatus(message);
        return;
      }
      setTraceExportStatus(result.status === 'delivered'
        ? `Tesztspan fogadva · ${result.checked_at ? new Date(result.checked_at).toLocaleTimeString('hu-HU') : 'most'}`
        : 'A Langfuse nem igazolta vissza a tesztspant');
    } catch {
      setTraceExportStatus('Langfuse probe could not reach the API');
    } finally {
      setTraceProbeBusy(false);
    }
  }

  const steps = ['planner', 'retriever', 'synthesizer', 'reviewer'];
  return <section className="max-w-5xl space-y-5">
    <div className="rounded-xl border border-cyan-500/20 bg-white/5 p-5"><h2 className="text-xl font-semibold">Multi-Agent RAG Observability</h2><p className="mt-2 text-sm text-slate-400">Live LangGraph execution metrics from the latest RAG question in this browser session. No simulated telemetry.</p></div>
    <LiveApiObservability />
    {auth && <AdminAgentMonitoring key={auth.access_token} accessToken={auth.access_token} />}
    <div className="rounded-xl border border-white/10 bg-white/5 p-5">
      <h3 className="font-semibold">Langfuse trace export</h3>
      <p className="mt-2 text-sm text-cyan-200" role="status">{traceExportStatus}</p>
      <p className="mt-1 text-xs text-slate-400">The probe sends only a technical span; no question, token or document content is included.</p>
      {auth ? <button type="button" onClick={() => void verifyLangfuseDelivery()} disabled={traceProbeBusy} className="mt-3 rounded border border-cyan-400/40 px-3 py-2 text-sm text-cyan-200 disabled:opacity-50">{traceProbeBusy ? 'Sending test span…' : 'Verify Langfuse delivery'}</button> : <p className="mt-3 text-xs text-amber-200">Sign in with an admin or developer account to run this probe.</p>}
    </div>
    <div className="rounded-xl border border-white/10 bg-white/5 p-5 space-y-3">
      <h3 className="font-semibold">Agent Monitoring · saved workflow runs</h3>
      <p className="text-xs text-slate-400">Real user-scoped PostgreSQL run history · auto-refresh every 30 seconds.</p>
      {monitorStatus && <p className="text-sm text-amber-200">{monitorStatus}</p>}
      {agentRuns.length > 0 && <>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
          <div className="rounded-lg bg-white/5 p-3"><p className="text-xs text-slate-400">Runs</p><strong>{agentRuns.length}</strong></div>
          <div className="rounded-lg bg-white/5 p-3"><p className="text-xs text-slate-400">Successful</p><strong>{agentRuns.filter(r => r.status === 'success').length}</strong></div>
          <div className="rounded-lg bg-white/5 p-3"><p className="text-xs text-slate-400">Average duration</p><strong>{(agentRuns.reduce((n, r) => n + r.duration_ms, 0) / agentRuns.length).toFixed(0)} ms</strong></div>
        </div>
        <details className="rounded-lg border border-white/10 p-3">
          <summary className="cursor-pointer text-sm text-cyan-300">Workflow history ({agentRuns.length})</summary>
          <div className="mt-3 max-h-72 space-y-2 overflow-y-auto">
            {agentRuns.map(run => <div key={run.id} className="rounded border border-white/10 p-2 text-xs">
              <p className="font-medium">{run.status} · {run.duration_ms.toFixed(0)} ms · {new Date(run.created_at).toLocaleString('hu-HU')}</p>
              <p className="mt-1 break-words text-slate-400">{run.task}</p>
              <p className="mt-1 text-slate-400">{Object.entries(run.step_timings || {}).map(([name, ms]) => `${name}: ${ms.toFixed(0)} ms`).join(' · ')}</p>
            </div>)}
          </div>
        </details>
      </>}
    </div>
    {!telemetry?.step_timings_ms ? <div className="rounded-xl border border-amber-500/20 p-5 text-amber-200">No measured runs in this session. Open RAG, sign in and ask a question about an uploaded PDF.</div> : <>
      <RagTimingChart timings={telemetry.step_timings_ms} usage={telemetry.usage} verified={telemetry.verified} />
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">{steps.map(step => <div key={step} className="rounded-xl border border-white/10 bg-white/5 p-4"><p className="text-sm capitalize text-slate-300">{step}</p><p className="mt-2 text-2xl font-semibold">{telemetry.step_timings_ms?.[step] == null ? 'Nincs adat' : `${telemetry.step_timings_ms[step].toFixed(1)} ms`}</p></div>)}</div>
      <div className="rounded-xl border border-white/10 bg-white/5 p-5 space-y-2"><h3 className="font-semibold">Latest question summary</h3><p>Source verification: {telemetry.verified ? 'Successful' : 'Unverified'}</p><p>LLM modell: {telemetry.usage?.model ?? 'Not reported'}</p><p>LLM tokenek: {telemetry.usage?.total_tokens ?? 'Not reported'}</p><p>Estimated LLM cost: {telemetry.usage?.estimated_cost_usd == null ? 'Not configured' : `$${telemetry.usage.estimated_cost_usd}`}</p><p className="text-xs text-slate-400">Token costs do not automatically include embeddings or infrastructure. Data resets on page refresh.</p></div>
    </>}
  </section>;
}

function DevOpsView() {
  const [status, setStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const [database, setDatabase] = useState('Checking...');
  const [integrations, setIntegrations] = useState<IntegrationHealth | null>(null);
  const [checkedAt, setCheckedAt] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [ciRuns, setCiRuns] = useState<CiRun[]>([]);
  const [ciStatus, setCiStatus] = useState<'loading' | 'available' | 'unavailable'>('loading');

  useEffect(() => {
    let cancelled = false;
    async function check() {
      setStatus('checking');
      try {
        const live = await fetch('/backend/health/live', { cache: 'no-store', signal: AbortSignal.timeout(20000) });
        if (!live.ok) throw new Error('Backend unavailable');
        if (cancelled) return;
        setStatus('online');
        try {
          const ready = await fetch('/backend/health/ready', { cache: 'no-store', signal: AbortSignal.timeout(20000) });
          const result = await ready.json() as HealthResponse;
          if (!cancelled) setDatabase(ready.ok && result.status === 'ready' && result.database === 'connected' ? 'Connected' : 'Not ready');
        } catch {
          if (!cancelled) setDatabase('Unavailable');
        }
        try {
          const response = await fetch('/backend/health/integrations', { cache: 'no-store', signal: AbortSignal.timeout(20000) });
          if (!response.ok) throw new Error('Integration health unavailable');
          const result = await response.json() as IntegrationHealth;
          if (!cancelled) setIntegrations(result);
        } catch {
          if (!cancelled) setIntegrations(null);
        }
      } catch {
        if (!cancelled) { setStatus('offline'); setDatabase('Unavailable'); setIntegrations(null); }
      } finally {
        if (!cancelled) setCheckedAt(new Date().toLocaleTimeString());
      }
    }
    void check();
    return () => { cancelled = true; };
  }, [refresh]);

  useEffect(() => {
    let cancelled = false;
    setCiStatus('loading');
    async function loadCiRuns() {
      try {
        const response = await fetch('https://api.github.com/repos/Tamas22-cell/ai-engineering-cloud-platform/actions/runs?per_page=5', {
          headers: { Accept: 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28' },
          cache: 'no-store',
          signal: AbortSignal.timeout(12000),
        });
        if (!response.ok) throw new Error(`GitHub API HTTP ${response.status}`);
        const data = await response.json() as CiRunsResponse;
        if (!cancelled) { setCiRuns(data.workflow_runs ?? []); setCiStatus('available'); }
      } catch {
        if (!cancelled) { setCiRuns([]); setCiStatus('unavailable'); }
      }
    }
    void loadCiRuns();
    return () => { cancelled = true; };
  }, [refresh]);

  return (
    <section className="max-w-4xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="text-xl font-semibold">DevOps & CI/CD</h2><p className="text-sm text-slate-400">Live backend and database checks; CI/CD status at providers.</p></div>
        <button type="button" onClick={() => setRefresh(n => n + 1)} className="rounded-lg border border-cyan-400/40 px-3 py-2 text-sm text-cyan-200">Refresh status</button>
      </div>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="text-sm text-slate-400">FastAPI / Render</h3><p className="mt-2 text-xl font-semibold" role="status">{status === 'checking' ? 'Checking...' : status === 'online' ? 'Online' : 'Offline / unreachable'}</p><p className="mt-2 text-xs text-slate-400">/backend/health/live</p></div>
        <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="text-sm text-slate-400">PostgreSQL readiness</h3><p className="mt-2 text-xl font-semibold" role="status">{database}</p><p className="mt-2 text-xs text-slate-400">/backend/health/ready</p></div>
        <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="text-sm text-slate-400">Redis</h3><p className="mt-2 text-xl font-semibold" role="status">{integrations ? integrations.redis === 'connected' ? 'Connected' : 'Disconnected' : status === 'offline' ? 'Unavailable' : 'Checking...'}</p><p className="mt-2 text-xs text-slate-400">/backend/health/integrations · live ping</p></div>
        <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="text-sm text-slate-400">Langfuse</h3><p className="mt-2 text-xl font-semibold" role="status">{integrations ? integrations.langfuse === 'configured' ? 'Configured' : 'Not configured' : status === 'offline' ? 'Unavailable' : 'Checking...'}</p><p className="mt-2 text-xs text-slate-400">Keys configured; trace delivery requires separate verification.</p></div>
      </div>
      <p className="text-xs text-slate-400">{checkedAt ? `Last checked: ${checkedAt}` : 'Checking in progress'}. A network error does not prove that the service is down.</p>
      <ProductionSmokePanel refresh={refresh} />
      <div className="rounded-xl border border-white/10 bg-white/5 p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="font-semibold">GitHub Actions · latest build runs</h3>
          <a className="text-sm text-cyan-300 underline" href="https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions" target="_blank" rel="noopener noreferrer">View all runs</a>
        </div>
        <p className="text-xs text-slate-400" role="status">{ciStatus === 'loading' ? 'Loading CI status…' : ciStatus === 'available' ? 'Live workflow data fetched from GitHub.' : 'GitHub Actions status is currently unavailable.'}</p>
        {ciStatus === 'available' && ciRuns.length > 0 && (
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4" aria-label="GitHub Actions run summary">
            {[
              { label: 'Fetched runs', value: ciRuns.length, tone: 'text-slate-100' },
              { label: 'Successful', value: ciRuns.filter(run => run.status === 'completed' && run.conclusion === 'success').length, tone: 'text-emerald-300' },
              { label: 'Failed', value: ciRuns.filter(run => run.status === 'completed' && run.conclusion === 'failure').length, tone: 'text-rose-300' },
              { label: 'Folyamatban', value: ciRuns.filter(run => run.status !== 'completed').length, tone: 'text-cyan-300' },
            ].map(item => (
              <div key={item.label} className="rounded-lg border border-white/10 bg-black/20 p-3">
                <div className="text-xs text-slate-400">{item.label}</div>
                <div className={`mt-1 text-2xl font-semibold ${item.tone}`}>{item.value}</div>
              </div>
            ))}
          </div>
        )}
        {ciStatus === 'available' && <CiRunChart runs={ciRuns} />}
        <p className="text-xs text-slate-500">Summary covers only the latest five runs returned by the GitHub API, not the entire history.</p>
        {ciRuns.length > 0 && <div className="divide-y divide-white/10 rounded-lg border border-white/10">
          {ciRuns.map(run => {
            const label = run.status === 'completed' ? (run.conclusion === 'success' ? 'Successful' : run.conclusion === 'failure' ? 'Failed' : run.conclusion ?? 'Completed') : run.status === 'in_progress' ? 'Running' : run.status;
            const tone = run.status !== 'completed' ? 'text-cyan-200' : run.conclusion === 'success' ? 'text-emerald-300' : 'text-amber-300';
            return <a key={run.id} href={run.html_url} target="_blank" rel="noopener noreferrer" className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm hover:bg-white/5">
              <span><span className="font-medium">{run.name}</span><span className="ml-2 text-xs text-slate-400">{run.head_sha.slice(0, 7)} · {new Date(run.created_at).toLocaleString('hu-HU')}</span></span>
              <span className={`text-xs ${tone}`}>{label}</span>
            </a>;
          })}
        </div>}
        {ciStatus === 'available' && ciRuns.length === 0 && <p className="text-sm text-slate-400">No workflow runs to display yet.</p>}
        <div className="flex flex-wrap gap-4 border-t border-white/10 pt-3 text-sm">
          <a className="text-cyan-300 underline" href="https://vercel.com/dashboard" target="_blank" rel="noopener noreferrer">Vercel deployments</a>
          <a className="text-cyan-300 underline" href="https://dashboard.render.com/" target="_blank" rel="noopener noreferrer">Render dashboard</a>
        </div>
      </div>
    </section>
  );
}

function InfrastructureView({ auth }: { auth: SharedAuth | null }) {
  const [api, setApi] = useState<'checking' | 'online' | 'unreachable'>('checking');
  const [db, setDb] = useState('Checking...');
  const [redis, setRedis] = useState('Checking...');
  const [langfuse, setLangfuse] = useState('Checking...');
  const [langfuseProbeBusy, setLangfuseProbeBusy] = useState(false);
  const [checkedAt, setCheckedAt] = useState('');
  const [refresh, setRefresh] = useState(0);

  useEffect(() => {
    let cancelled = false;
    async function check() {
      setApi('checking');
      setDb('Checking...');
      try {
        const live = await fetch('/backend/health/live', { cache: 'no-store', signal: AbortSignal.timeout(20000) });
        if (!live.ok) throw new Error('Backend health check failed');
        if (cancelled) return;
        setApi('online');
        try {
          const ready = await fetch('/backend/health/ready', { cache: 'no-store', signal: AbortSignal.timeout(20000) });
          const result = await ready.json() as HealthResponse;
          if (!cancelled) setDb(ready.ok && result.status === 'ready' && result.database === 'connected' ? 'Connected' : 'Not ready');
        } catch {
          if (!cancelled) setDb('Unavailable');
        }
      } catch {
        if (!cancelled) { setApi('unreachable'); setDb('Unavailable'); }
      } finally {
        if (!cancelled) setCheckedAt(new Date().toLocaleTimeString());
      }
    }
    async function checkIntegrations() {
      try {
        const response = await fetch('/backend/health/integrations', { cache: 'no-store', signal: AbortSignal.timeout(8000) });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const data = await response.json() as IntegrationHealth;
        if (!cancelled) {
          setRedis(data.redis === 'connected' ? 'Connected' : 'Disconnected');
          setLangfuse(data.langfuse === 'configured' ? 'Keys configured · export not verified' : 'Not configured');
        }
      } catch {
        if (!cancelled) { setRedis('Unavailable'); setLangfuse('Status unavailable'); }
      }
    }
    void check();
    void checkIntegrations();
    return () => { cancelled = true; };
  }, [refresh]);

  async function verifyInfrastructureLangfuse() {
    if (!auth || langfuseProbeBusy) return;
    setLangfuseProbeBusy(true);
    setLangfuse('Checking trace delivery...');
    try {
      const response = await fetch('/backend/health/integrations/langfuse-probe', {
        method: 'POST',
        headers: { Authorization: `Bearer ${auth.access_token}` },
        cache: 'no-store',
        signal: AbortSignal.timeout(15000),
      });
      const result = await response.json() as { status?: string; checked_at?: string; detail?: string };
      if (!response.ok) {
        setLangfuse(response.status === 401 ? 'Session expired · sign in again' : response.status === 403 ? 'Admin or developer role required' : result.detail ?? `Verification failed (HTTP ${response.status})`);
        return;
      }
      setLangfuse(result.status === 'delivered' ? `Verified · ${result.checked_at ? new Date(result.checked_at).toLocaleTimeString('hu-HU') : 'just now'}` : 'Trace delivery not confirmed');
    } catch {
      setLangfuse('Verification request failed');
    } finally {
      setLangfuseProbeBusy(false);
    }
  }

  return (
    <section className="max-w-4xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="text-xl font-semibold">Cloud Infrastructure</h2><p className="text-sm text-slate-400">Verifiable service status through public health endpoints.</p></div>
        <button type="button" onClick={() => setRefresh(n => n + 1)} className="rounded-lg border border-cyan-400/40 px-3 py-2 text-sm text-cyan-200">Refresh status</button>
      </div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="text-sm text-slate-400">Vercel / Frontend</h3><p className="mt-2 text-xl font-semibold">Page loaded</p><p className="mt-2 text-xs text-slate-400">This confirms the current page loaded, not deployment status.</p></div>
        <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="text-sm text-slate-400">Render / FastAPI</h3><p className="mt-2 text-xl font-semibold" role="status">{api === 'checking' ? 'Checking...' : api === 'online' ? 'Online' : 'Unreachable'}</p><p className="mt-2 text-xs text-slate-400">/backend/health/live</p></div>
        <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="text-sm text-slate-400">PostgreSQL</h3><p className="mt-2 text-xl font-semibold" role="status">{db}</p><p className="mt-2 text-xs text-slate-400">/backend/health/ready</p></div>
        <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="text-sm text-slate-400">Redis</h3><p className="mt-2 text-xl font-semibold" role="status">{redis}</p><p className="mt-2 text-xs text-slate-400">Real PING from the backend; connection details are never sent to the browser.</p></div>
        <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="text-sm text-slate-400">Langfuse exporter</h3><p className="mt-2 text-xl font-semibold" role="status">{langfuse}</p><p className="mt-2 text-xs text-slate-400">Configured keys alone do not verify trace delivery.</p><button type="button" onClick={() => void verifyInfrastructureLangfuse()} disabled={!auth || langfuseProbeBusy} className="mt-3 rounded border border-cyan-400/40 px-3 py-2 text-sm text-cyan-200 disabled:opacity-50">{langfuseProbeBusy ? 'Checking…' : 'Verify Langfuse delivery'}</button>{!auth && <p className="mt-2 text-xs text-amber-200">Sign in with an admin or developer account.</p>}</div>
      </div>
      <ServiceDependencyChart api={api} db={db} redis={redis} langfuse={langfuse} />
      <p className="text-xs text-slate-400">{checkedAt ? `Last checked: ${checkedAt}` : 'Checking in progress'}. A network error alone does not prove an outage.</p>
      <div className="rounded-xl border border-white/10 bg-white/5 p-5 space-y-3">
        <h3 className="font-semibold">Provider dashboards</h3>
        <p className="text-sm text-slate-400">Deployment status and infrastructure settings can be checked at providers. Secret API keys are never exposed in the browser.</p>
        <div className="flex flex-wrap gap-4 text-sm">
          <a className="text-cyan-300 underline" href="https://vercel.com/dashboard" target="_blank" rel="noopener noreferrer">Vercel</a>
          <a className="text-cyan-300 underline" href="https://dashboard.render.com/web/srv-dbi7tqafngtc73ciacu0" target="_blank" rel="noopener noreferrer">Render API</a>
          <a className="text-cyan-300 underline" href="https://dashboard.render.com/" target="_blank" rel="noopener noreferrer">Render databases</a>
        </div>
      </div>
    </section>
  );
}

type SecurityAccount = { id: string; email: string; role: string; is_active: boolean };
type SecurityAuditEvent = { id: string; event_type: string; user_id: string | null; ip_address: string | null; created_at: string };
type CiRun = { event?: string; head_branch?: string; id: number; name: string; status: string; conclusion: string | null; html_url: string; head_sha: string; created_at: string };
type CiRunsResponse = { workflow_runs?: CiRun[] };

function SecurityView({ auth, setAuth }: { auth: SharedAuth | null; setAuth: (value: SharedAuth | null) => void }) {
  const [account, setAccount] = useState<SecurityAccount | null>(null);
  const [state, setState] = useState<'loading' | 'signed-out' | 'verified' | 'error'>('loading');
  const [message, setMessage] = useState('');
  const [refresh, setRefresh] = useState(0);
  const [publicHealth, setPublicHealth] = useState('Checking...');
  const [auditEvents, setAuditEvents] = useState<SecurityAuditEvent[]>([]);
  const [auditState, setAuditState] = useState<'hidden' | 'loading' | 'ready' | 'error'>('hidden');

  useEffect(() => {
    let cancelled = false;
    setPublicHealth('Checking...');
    async function check() {
      try {
        const res = await fetch('/backend/health/live', { cache: 'no-store', signal: AbortSignal.timeout(20000) });
        if (!cancelled) setPublicHealth(res.ok ? 'Online' : 'Unreachable');
      } catch {
        if (!cancelled) setPublicHealth('Unreachable');
      }
    }
    void check();
    return () => { cancelled = true; };
  }, [refresh]);

  useEffect(() => {
    let cancelled = false;
    if (!auth) { setAccount(null); setAuditEvents([]); setAuditState('hidden'); setState('signed-out'); return; }
    const initialAuth = auth;
    async function load() {
      setState('loading');
      setMessage('');
      try {
        let current = initialAuth;
        let res = await fetch('/backend/auth/me', { headers: { Authorization: `Bearer ${current.access_token}` }, cache: 'no-store' });
        if (res.status === 401 && current.refresh_token) {
          const rotated = await fetch('/backend/auth/refresh', {
            method: 'POST', headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ refresh_token: current.refresh_token }),
          });
          if (rotated.ok) {
            const tokens = await rotated.json() as SharedAuth;
            current = tokens;
            if (!cancelled) setAuth(tokens);
            res = await fetch('/backend/auth/me', { headers: { Authorization: `Bearer ${tokens.access_token}` }, cache: 'no-store' });
          } else if (rotated.status === 401) {
            if (!cancelled) { setAuth(null); setAccount(null); setState('signed-out'); }
            return;
          } else {
            throw new Error('Session refresh unavailable');
          }
        }
        if (res.status === 401) {
          if (!cancelled) { setAuth(null); setAccount(null); setState('signed-out'); }
          return;
        }
        if (!res.ok) throw new Error(`Account verification failed (HTTP ${res.status})`);
        const user = await res.json() as SecurityAccount;
        if (cancelled) return;
        setAccount(user);
        setState('verified');
        if (user.role === 'admin') {
          setAuditState('loading');
          try {
            const audit = await fetch('/backend/admin/audit-logs?limit=50', {
              headers: { Authorization: 'Bearer ' + current.access_token },
              cache: 'no-store',
            });
            if (!audit.ok) throw new Error('Audit log request failed');
            const payload = await audit.json() as { items?: SecurityAuditEvent[] };
            if (!cancelled) {
              setAuditEvents(Array.isArray(payload.items) ? payload.items : []);
              setAuditState('ready');
            }
          } catch {
            if (!cancelled) setAuditState('error');
          }
        } else {
          setAuditEvents([]);
          setAuditState('hidden');
        }
      } catch (err) {
        if (!cancelled) { setAccount(null); setState('error'); setMessage(err instanceof Error ? err.message : 'Network error'); }
      }
    }
    void load();
    return () => { cancelled = true; };
  }, [auth, refresh, setAuth]);

  return (
    <section className="max-w-4xl space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div><h2 className="text-xl font-semibold">Security & Access</h2><p className="text-sm text-slate-400">Public status without login; personal permissions require authentication.</p></div>
        <button type="button" onClick={() => setRefresh(n => n + 1)} className="rounded-lg border border-cyan-400/40 px-3 py-2 text-sm text-cyan-200">Recheck</button>
      </div>
      <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="text-sm text-slate-400">Public backend health</h3><p className="mt-2 text-xl font-semibold" role="status">{publicHealth}</p><p className="mt-2 text-xs text-slate-400">/backend/health/live – this is not a JWT/RBAC security test.</p></div>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="rounded-xl border border-white/10 bg-white/5 p-5">
          <h3 className="text-sm text-slate-400">Authentication / JWT</h3>
          <p className="mt-2 text-xl font-semibold" role="status">{state === 'loading' ? 'Checking...' : state === 'verified' ? 'Verified' : state === 'signed-out' ? 'Optional account check' : 'Verification unavailable'}</p>
          <p className="mt-2 text-xs text-slate-400">Account authentication is verified through /backend/auth/me, not by decoding tokens in the browser.</p>
        </div>
        <div className="rounded-xl border border-white/10 bg-white/5 p-5">
          <h3 className="text-sm text-slate-400">Role-based access (RBAC)</h3>
          <p className="mt-2 text-xl font-semibold">{account ? account.role : 'Login required for role'}</p>
          <p className="mt-2 text-xs text-slate-400">Roles are returned and enforced by the backend.</p>
        </div>
      </div>
      {account && <div className="rounded-xl border border-white/10 bg-white/5 p-5 space-y-2"><h3 className="font-semibold">Authenticated account</h3><p className="text-sm text-slate-300">Email: {account.email}</p><p className="text-sm text-slate-300">Account: {account.is_active ? 'Active' : 'Disabled'}</p></div>}
      {account?.role === 'admin' && <div className="rounded-xl border border-white/10 bg-white/5 p-5 space-y-3">
        <div><h3 className="font-semibold">Security audit log</h3><p className="text-xs text-slate-400">Latest 50 events · admin access only</p></div>
        {auditState === 'loading' && <p role="status" className="text-sm text-slate-400">Loading audit events...</p>}
        {auditState === 'error' && <p role="alert" className="text-sm text-amber-300">Audit events could not be loaded.</p>}
        {state === 'verified' && auditState === 'ready' && <AuditEventChart events={auditEvents} />}
        {state === 'verified' && auditState === 'ready' && (auditEvents.length === 0
          ? <p className="text-sm text-slate-400">No audit events recorded yet.</p>
          : <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr className="text-slate-400"><th className="py-2 pr-4">Time</th><th className="py-2 pr-4">Event</th><th className="py-2">Account ID</th></tr></thead><tbody>
            {auditEvents.map(event => <tr key={event.id} className="border-t border-white/10"><td className="py-2 pr-4 whitespace-nowrap">{new Date(event.created_at).toLocaleString()}</td><td className="py-2 pr-4">{event.event_type}</td><td className="py-2 font-mono text-xs">{event.user_id || '—'}</td></tr>)}
          </tbody></table></div>)}
      </div>}
      {state === 'signed-out' && <p className="text-sm text-amber-200">Public status works without login. Sign in to check your role.</p>}
      {state === 'error' && <p className="text-sm text-amber-200">{message}. This does not mean the account is invalid.</p>}
      <AiSecurityLab />
      <div className="rounded-xl border border-white/10 bg-white/5 p-5"><h3 className="font-semibold">Security scope</h3><p className="mt-2 text-sm text-slate-400">The UI does not display passwords or access/refresh tokens. Sign-in audit logs are available to admins; MFA and penetration testing are not yet configured or verified.</p></div>
    </section>
  );
}



