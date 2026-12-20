'use client';

import { useState } from 'react';
import { PromptVersionChart } from './GovernanceCharts';

type PromptVersion = {
  name: string;
  version: number;
  template: string;
  checksum: string;
  is_active: boolean;
};

type Props = {
  authorizedGet: (
    path: string,
    options?: RequestInit
  ) => Promise<Response>;
};

export default function PromptManagementPanel({ authorizedGet }: Props) {
  const [name, setName] = useState('research_agent');
  const [template, setTemplate] = useState('Role: {role}\nTask: {task}');
  const [versions, setVersions] = useState<PromptVersion[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const [versionA, setVersionA] = useState(1);
  const [versionB, setVersionB] = useState(2);
  const [task, setTask] = useState('Analyze Bitcoin');
  const [comparison, setComparison] = useState<unknown>(null);

  async function request(path: string, payload?: object) {
    const response = await authorizedGet(path, payload ? {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    } : {});

    if (!response.ok) {
      throw new Error(await response.text());
    }

    return response.json();
  }

  async function refresh() {
    const data = await request(
      `/prompts/versions?name=${encodeURIComponent(name)}`
    );
    setVersions(data);
  }

  async function execute(action: () => Promise<void>) {
    setBusy(true);
    setError('');
    try {
      await action();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="rounded-2xl border border-slate-700 bg-slate-900 p-6 text-slate-100 space-y-4">
      <h2 className="text-xl font-bold text-cyan-400">
        Prompt Version Management
      </h2>

      <p className="text-sm text-slate-400">
        Version control, activation, rollback and SHA-256 integrity.
      </p>

      <select
        className="w-full rounded bg-slate-800 p-3"
        value={name}
        disabled={busy}
        onChange={e => {
          setName(e.target.value);
          setVersions([]);
        }}
      >
        <option value="research_agent">Research Agent</option>
        <option value="coding_agent">Coding Agent</option>
        <option value="security_agent">Security Agent</option>
      </select>

      <textarea
        className="w-full rounded bg-slate-800 p-3 font-mono"
        rows={5}
        disabled={busy}
        value={template}
        onChange={e => setTemplate(e.target.value)}
      />

      <div className="flex flex-wrap gap-3">
        <button
          disabled={busy}
          className="rounded bg-cyan-700 px-4 py-2"
          onClick={() => execute(async () => {
            await request('/prompts/register', { name, template });
            await refresh();
          })}
        >
          Create Version
        </button>

        <button
          disabled={busy}
          className="rounded bg-slate-700 px-4 py-2"
          onClick={() => execute(refresh)}
        >
          Load Versions
        </button>
      </div>

      {error && <p className="text-red-400">{error}</p>}
      {busy && <p className="text-cyan-400">Processing...</p>}

      <PromptVersionChart versions={versions} />
      {versions.map(v => (
        <div key={v.version} className="rounded-xl border border-slate-700 p-4">
          <div className="flex justify-between">
            <strong>Version {v.version}</strong>
            <span className={v.is_active ? 'text-green-400' : 'text-slate-400'}>
              {v.is_active ? 'ACTIVE' : 'INACTIVE'}
            </span>
          </div>

          <pre className="my-3 whitespace-pre-wrap text-sm">
            {v.template}
          </pre>

          <p className="break-all text-xs text-slate-400">
            SHA-256: {v.checksum}
          </p>

          <div className="mt-3 flex gap-2">
            <button
              disabled={busy || v.is_active}
              className="rounded bg-indigo-700 px-3 py-2"
              onClick={() => execute(async () => {
                await request('/prompts/activate', {
                  name,
                  version: v.version
                });
                await refresh();
              })}
            >
              Activate / Rollback
            </button>

            <button
              disabled={busy}
              className="rounded bg-slate-700 px-3 py-2"
              onClick={() => setTemplate(v.template)}
            >
              Edit as New Version
            </button>
          </div>
        </div>
      ))}
      <div className="rounded-xl border border-cyan-800 p-4 space-y-3">
        <h3 className="text-lg font-bold text-cyan-400">
          Prompt A/B Testing
        </h3>

        <div className="grid grid-cols-2 gap-3">
          <input type="number" min={1}
            aria-label="Version A"
            className="rounded bg-slate-800 p-3"
            value={versionA}
            onChange={e => setVersionA(Number(e.target.value))}
          />

          <input type="number" min={1}
            aria-label="Version B"
            className="rounded bg-slate-800 p-3"
            value={versionB}
            onChange={e => setVersionB(Number(e.target.value))}
          />
        </div>

        <textarea
          className="w-full rounded bg-slate-800 p-3"
          value={task}
          onChange={e => setTask(e.target.value)}
          rows={3}
        />

        <button
          disabled={busy || versionA === versionB || !task.trim()}
          className="rounded bg-cyan-700 px-4 py-2"
          onClick={() => execute(async () => {
            setComparison(null);
            const result = await request('/prompts/compare', {
              name,
              version_a: versionA,
              version_b: versionB,
              role: name,
              task
            });
            setComparison(result);
          })}
        >
          Run A/B Comparison
        </button>

        {comparison !== null && (
          <pre className="overflow-auto rounded bg-slate-950 p-4 text-sm">
            {JSON.stringify(comparison, null, 2)}
          </pre>
        )}
      </div>
    </section>
  );
}
