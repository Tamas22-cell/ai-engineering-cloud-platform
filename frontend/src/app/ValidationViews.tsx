import RecoveryHistoryPanel from './RecoveryHistoryPanel';
import ReadinessChecklistPanel from './ReadinessChecklistPanel';
import CurrentReleaseChecksPanel from './CurrentReleaseChecksPanel';
import type { ReactNode } from 'react';
import QualityChartPanel from './QualityChartPanel';

const repo = 'https://github.com/Tamas22-cell/ai-engineering-cloud-platform';

function Header({ title, description }: { title: string; description: string }) {
  return <div className="rounded-2xl border border-cyan-400/20 bg-[#11151C] p-5"><p className="text-xs font-semibold tracking-widest text-cyan-300">ENGINEERING VALIDATION</p><h2 className="mt-2 text-2xl font-bold">{title}</h2><p className="mt-2 text-sm text-[#9AA3AE]">{description}</p></div>;
}
function Metrics({ items }: { items: [string, string][] }) {
  return <div className="grid gap-3 sm:grid-cols-3">{items.map(([label, value]) => <div key={label} className="rounded-xl border border-white/10 bg-[#11151C] p-4"><p className="text-sm text-[#9AA3AE]">{label}</p><p className="mt-1 text-2xl font-semibold text-emerald-300">{value}</p></div>)}</div>;
}
function Section({ title, children }: { title: string; children: ReactNode }) {
  return <section className="rounded-xl border border-white/10 bg-[#11151C] p-5"><h3 className="mb-3 text-lg font-semibold">{title}</h3><div className="space-y-3 text-sm">{children}</div></section>;
}
function Source({ path, children }: { path: string; children: ReactNode }) {
  return <a className="text-cyan-300 underline" href={repo + path} target="_blank" rel="noopener noreferrer">{children}</a>;
}

export function QualityView() {
  return <div className="space-y-5">
    <Header title="AI Quality Assurance" description="Recorded local retrieval benchmark · December 20, 2026. Project-owner terminal results, not live inference telemetry." />
    <Metrics items={ [['Recall@3', '100%'], ['MRR@3', '100%'], ['Questions', '24']] } />
    <QualityChartPanel />
    <Section title="Retrieval benchmark">
      <p>Dataset: platform-rag-semantic-retrieval-v2 · 6 passages · top-k 3.</p>
      <p>Provider: Ollama · nomic-embed-text · 1,536 dimensions (zero-padded to the storage dimension).</p>
      <p className="text-emerald-300">Recall threshold 80% and MRR threshold 70% passed on this dataset.</p>
      <p>Executed in batches of five after an initial request timeout. These scores do not establish answer faithfulness or general retrieval accuracy.</p>
      <p className="break-all text-xs text-[#9AA3AE]">Dataset SHA-256: b005b26a64e9bd5f93e4202ff158638fd60ad918ae6b7fad70bdcebbed489455</p>
      <Source path="/blob/main/backend/evaluate_rag_embeddings.py">Benchmark implementation</Source>
    </Section>
    <Section title="Quality controls">
      <p className="text-cyan-300">Implemented: evaluation gate, dataset integrity, regression comparison and automated CI tests.</p>
      <p className="text-amber-300">Open validation: expanded generative RAGAS evaluation, larger LoRA/QLoRA datasets, production drift calibration and model promotion enforcement.</p>
      <Source path="/blob/main/docs/PRODUCTION_READINESS.md">Quality and release criteria</Source>
    </Section>
  </div>;
}

export function RecoveryView() {
  return <div className="space-y-5">
    <Header title="Disaster Recovery" description="Recorded local PostgreSQL restore drill · December 20, 2026. No live backup schedule or recovery guarantee is implied." />
    <Metrics items={ [['Restored public tables', '18'], ['Backup', 'Passed'], ['Restore', 'Passed']] } />
    <RecoveryHistoryPanel />
    <Section title="Recovery drill">
      <p>PostgreSQL custom-format pg_dump completed; archive copied from the container to local storage.</p>
      <p>pg_restore --exit-on-error completed in a separate temporary database. SQL verification returned 18 public tables. Original database was not replaced.</p>
      <p>Historical comparison: 14 public tables restored on November 25, 2026.</p>
      <p className="text-[#9AA3AE]">Table count verifies schema recovery, not exhaustive row-by-row data integrity.</p>
    </Section>
    <Section title="Local recovery automation">
      <p>Backup script creates a custom-format archive and SHA-256 sidecar. Restore verification checks the checksum before restoring into a randomly named temporary database, verifies public tables, and reports elapsed time.</p>
      <p className="text-amber-300">Script available; actual execution on the local workstation is not yet verified.</p>
      <p><Source path="/blob/main/scripts/backup-postgres.ps1">Backup script</Source></p>
      <p><Source path="/blob/main/scripts/verify-postgres-restore.ps1">Isolated restore verification script</Source></p>
    </Section>
    <Section title="Production recovery controls">
      <p className="text-amber-300">Not verified: scheduled encrypted off-site backups, production restore, measured RPO and RTO.</p>
      <p>Proposed objectives: RPO 24 hours, RTO 4 hours. These are targets, not measured results.</p>
      <Source path="/blob/main/docs/DISASTER_RECOVERY.md">Disaster recovery runbook</Source>
    </Section>
  </div>;
}

export function ReadinessView() {
  const phases = [
    ['Monitoring', 'Local metrics and five alert rules verified; external delivery and production calibration open.'],
    ['Security', 'JWT, RBAC, rate limiting, CORS and automated scanning implemented; final production audit and pentest open.'],
    ['Performance', '64,029 local health requests, no failures; Redis recovery and production baseline open.'],
    ['Infrastructure', 'Local Terraform apply passed; actual HPA scaling, rollback and managed cluster validation open.'],
    ['AI quality', '24-question retrieval benchmark passed; expanded generation evaluation and promotion enforcement open.'],
    ['Documentation and recovery', 'Runbooks and ADRs merged; local restore of 18 tables passed; production recovery open.'],
  ];
  return <div className="space-y-5">
    <Header title="Production Readiness" description="Engineering evidence snapshot · December 20, 2026. Release candidate, not a production certification." />
    <Metrics items={ [['Published release', 'v1.0.0-rc.1'], ['Historical PR #106 checks', '11/11'], ['Local restore', '18 tables']] } />
    <CurrentReleaseChecksPanel />
    <ReadinessChecklistPanel />
    <Section title="Six-phase validation">
      {phases.map(([name, detail]) => <div key={name} className="border-b border-white/10 pb-3 last:border-0"><p className="font-semibold">{name}</p><p className="mt-1 text-[#9AA3AE]">{detail}</p></div>)}
    </Section>
    <Section title="Release decision">
      <p className="text-amber-300">Stable v1.0.0 has not been approved. The historical results and current GitHub checks do not establish deployment status or operational readiness.</p>
      <p><Source path="/releases/tag/v1.0.0-rc.1">Published release candidate</Source></p>
      <p><Source path="/blob/main/docs/PRODUCTION_READINESS.md">Production readiness checklist</Source></p>
      <p><Source path="/actions">Current GitHub Actions runs</Source></p>
    </Section>
  </div>;
}
