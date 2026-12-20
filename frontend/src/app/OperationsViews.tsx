'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import type { ReactNode } from 'react';
import LLMBenchmarkPanel from './LLMBenchmarkPanel';
import VllmInferencePanel from './VllmInferencePanel';
import HumanApprovalPanel from './HumanApprovalPanel';
import PromptManagementPanel from './PromptManagementPanel';
import AiSecurityLab from './AiSecurityLab';
import DependencyHistoryPanel from './DependencyHistoryPanel';
import {appendDependencySample,type DependencySample} from './dependencyHistory.mjs';
import report from './llm_benchmark_report.json';

type Auth = { access_token: string; refresh_token: string };
type Props = { auth: Auth | null; onNavigate: (page: string) => void };

function Heading({ title, description }: { title: string; description: string }) {
  return <div className="rounded-2xl border border-cyan-400/20 bg-[#11151C] p-5"><h2 className="text-2xl font-bold">{title}</h2><p className="mt-2 text-sm text-[#9AA3AE]">{description}</p></div>;
}
function Section({ title, children }: { title: string; children: ReactNode }) {
  return <section className="space-y-3 rounded-xl border border-white/10 bg-[#11151C] p-5"><h3 className="text-lg font-semibold">{title}</h3>{children}</section>;
}
function Navigate({ page, onNavigate, children }: { page: string; onNavigate: (page: string) => void; children: ReactNode }) {
  return <button type="button" onClick={() => onNavigate(page)} className="rounded-lg border border-cyan-500/30 px-3 py-2 text-sm text-cyan-300 hover:bg-cyan-500/10">{children}</button>;
}
function signedRequest(auth: Auth | null, path: string, options: RequestInit = {}) {
  if (!auth) throw new Error('Sign in through Agents or RAG first.');
  const headers = new Headers(options.headers);
  headers.set('Authorization', 'Bearer ' + auth.access_token);
  return fetch('/backend' + path, { ...options, headers, cache: 'no-store', signal: options.signal ? AbortSignal.any([options.signal, AbortSignal.timeout(120000)]) : AbortSignal.timeout(120000) });
}
function SignIn({ onNavigate }: { onNavigate: Props['onNavigate'] }) {
  return <Section title="Authentication required"><p className="text-sm text-slate-400">Sign in to access your own records. Server-side role and ownership checks remain enforced.</p><Navigate page="agents" onNavigate={onNavigate}>Open Agents to sign in</Navigate></Section>;
}

export function LlmOpsView({ onNavigate }: Pick<Props, 'onNavigate'>) {
  return <div className="space-y-5">
    <Heading title="LLMOps" description="Existing recorded GPU inference and concurrency benchmark results, not live model telemetry." />
    <LLMBenchmarkPanel report={report} />
    <p className="text-xs text-slate-400">The GPU lab below contains a historical single-run snapshot, not a current cloud GPU health check.</p>
    <VllmInferencePanel />
    <Section title="Connected workspaces"><div className="flex flex-wrap gap-2"><Navigate page="mlops" onNavigate={onNavigate}>Model registry and experiments</Navigate><Navigate page="finops" onNavigate={onNavigate}>Cost estimates</Navigate><Navigate page="governance" onNavigate={onNavigate}>Prompt management</Navigate></div></Section>
  </div>;
}

export function AgentControlView({ auth, onNavigate }: Props) {
  const request = useCallback(async (path: string, options?: RequestInit) => {
    const response = await signedRequest(auth, path, options);
    if (!response.ok) throw new Error(response.status === 401 ? 'Session expired. Sign in again through Agents.' : 'Request failed: HTTP ' + response.status);
    return response.json();
  }, [auth]);
  return <div className="space-y-5">
    <Heading title="Agent Control Center" description="Existing server-enforced approval workflow. Requests, decisions and executions are scoped to the signed-in user; this is not independent multi-party approval." />
    {auth ? <HumanApprovalPanel key={auth.access_token} request={request} /> : <SignIn onNavigate={onNavigate} />}
    <Section title="Agent operations"><div className="flex flex-wrap gap-2"><Navigate page="agents" onNavigate={onNavigate}>Agent chat and saved runs</Navigate><Navigate page="observability" onNavigate={onNavigate}>Execution monitoring</Navigate></div><p className="text-sm text-slate-400">No workflow is executed automatically by opening this dashboard. Approval and execution remain explicit user actions.</p></Section>
  </div>;
}

export function GovernanceView({ auth, onNavigate }: Props) {
  return <div className="space-y-5">
    <Heading title="AI Governance" description="Existing prompt lifecycle controls, human oversight and security screening. Not a compliance certification." />
    {auth ? <PromptManagementPanel key={auth.access_token} authorizedGet={(path, options) => signedRequest(auth, path, options)} /> : <SignIn onNavigate={onNavigate} />}
    <AiSecurityLab />
    <Section title="Audit and policy"><p className="text-sm text-slate-400">Prompt creation, activation, comparison and approval actions are recorded by existing backend audit functions. Audit access remains restricted by server roles.</p><div className="flex flex-wrap gap-2"><Navigate page="security" onNavigate={onNavigate}>Security and audit logs</Navigate><Navigate page="agent-control" onNavigate={onNavigate}>Human approvals</Navigate><Navigate page="quality" onNavigate={onNavigate}>Quality controls</Navigate></div></Section>
  </div>;
}

function IntegrationCheck() {
  const [history,setHistory]=useState<DependencySample[]>([]);
  const [result, setResult] = useState<{ redis: string; langfuse: string; checkedAt: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const pending = useRef<AbortController | null>(null);
  useEffect(() => () => { const request = pending.current; pending.current = null; request?.abort(); }, []);
  async function check() {
    if (pending.current) return;
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true); setError(''); setResult(null);
    const start=performance.now();
    const timeout = setTimeout(() => controller.abort(), 20000);
    try {
      const response = await fetch('/backend/health/integrations', { cache: 'no-store', signal: controller.signal });
      if (!response.ok) throw new Error('HTTP ' + response.status);
      const data = await response.json();
      if (!['connected', 'disconnected'].includes(data.redis) || !['configured', 'not_configured'].includes(data.langfuse)) throw new Error('Unexpected health response');
      if (pending.current === controller) {
        const at=new Date().toISOString();
        setResult({redis:data.redis,langfuse:data.langfuse,checkedAt:at});
        setHistory(old=>appendDependencySample(old,{at,ms:performance.now()-start,ok:true,redis:data.redis,langfuse:data.langfuse}));
      }
    } catch (err) {
      if (pending.current === controller) {
        setError(err instanceof Error ? err.message : 'Integration check unavailable');
        const sample={at:new Date().toISOString(),ms:performance.now()-start,ok:false};
        setHistory(old=>appendDependencySample(old,sample));
      }
    } finally {
      clearTimeout(timeout);
      if (pending.current === controller) { pending.current = null; setBusy(false); }
    }
  }
  return <Section title="Live dependency check">
    <p className="text-sm text-slate-400">Read-only backend dependency check. Redis connectivity and Langfuse configuration are distinct from n8n/MCP connectivity and trace delivery.</p>
    <button type="button" disabled={busy} onClick={() => void check()} className="rounded-lg border border-cyan-500/30 px-3 py-2 text-sm text-cyan-300 disabled:opacity-50">{busy ? 'Checking…' : 'Check dependencies'}</button>
    {error && <p role="alert" className="text-sm text-amber-300">Check unavailable: {error}</p>}
    {result && <div role="status" className="grid gap-2 sm:grid-cols-2 text-sm">
      <div className="rounded-lg bg-white/5 p-3">Redis: {result.redis}</div>
      <div className="rounded-lg bg-white/5 p-3">Langfuse: {result.langfuse.replace('_', ' ')}</div>
      <p className="sm:col-span-2 text-xs text-slate-400">Checked: {new Date(result.checkedAt).toLocaleString()} · Langfuse delivery not tested.</p>
    </div>}
    <DependencyHistoryPanel history={history} disabled={busy} onClear={()=>setHistory([])} />
  </Section>;
}

export function AutomationView({ onNavigate }: Pick<Props, 'onNavigate'>) {
  return <div className="space-y-5">
    <Heading title="Automation Hub" description="Integration inventory and recorded verification. No external automation is started, scheduled or modified from this dashboard." />
    <IntegrationCheck />
    <Section title="n8n integration"><p className="text-sm text-slate-300">Previously verified chat-triggered MCP workflow (November 24, 2026), with platform MCP status OK. Historical evidence, not a current connection check. No scheduled workflow was configured in that verification.</p></Section>
    <Section title="Blockchain MCP"><p className="text-sm text-slate-300">Existing MCP server and agent adapter; tool discovery and a Bitcoin block lookup were previously verified. Current service availability is not asserted here.</p><a className="block text-sm text-cyan-300 underline" href="https://github.com/Tamas22-cell/ai-engineering-cloud-platform/blob/main/docker-compose.mcp.yml" target="_blank" rel="noopener noreferrer">MCP deployment configuration</a><Navigate page="agents" onNavigate={onNavigate}>Open existing tool-calling agent</Navigate></Section>
    <Section title="Integration documentation"><a className="text-sm text-cyan-300 underline" href="https://github.com/Tamas22-cell/ai-engineering-cloud-platform#verified-project-status--2026-11-25" target="_blank" rel="noopener noreferrer">Recorded verification in project README</a><p className="text-sm text-slate-400">Live n8n run history and remote workflow administration are not connected to this dashboard.</p></Section>
  </div>;
}
