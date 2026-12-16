'use client';

import { useState } from 'react';
import type { Dispatch, SetStateAction } from 'react';

type Auth = {
  access_token: string;
  refresh_token: string;
};

const algorithms = [
  { id: 'simulate', name: 'Quantum Simulator', icon: '⚛️', description: 'Bell state and measurements' },
  { id: 'portfolio', name: 'QAOA Portfolio', icon: '📈', description: 'Risk-return optimization' },
  { id: 'qaoa', name: 'QAOA Max-Cut', icon: '🔗', description: 'Combinatorial optimization' },
  { id: 'vqe', name: 'VQE Energy', icon: '⚡', description: 'Ground state estimation' },
  { id: 'qml', name: 'Quantum ML', icon: '🧠', description: 'Variational classifier' },
  { id: 'teleportation', name: 'Teleportation', icon: '🌐', description: 'Quantum state transfer' },
  { id: 'noise', name: 'Noise Analyzer', icon: '📊', description: 'Depolarizing noise simulation' },
];

export default function QuantumView({ auth, setAuth }: {
  auth: Auth | null;
  setAuth: Dispatch<SetStateAction<Auth | null>>;
}) {
  const [results, setResults] = useState<Record<string, Record<string, unknown>>>({});
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [shots, setShots] = useState(1024);
  const [noise, setNoise] = useState(0.05);
  const [task, setTask] = useState('Calculate the ground state energy.');

  async function run(id: string) {
    if (!auth || busy) return;
    setBusy(id);
    setError('');

    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 180000);

    try {
      const query = id === 'simulate' ? `?shots=${shots}` :
        id === 'noise' ? `?error_rate=${noise}` : '';

      const request = (token: string) =>
        fetch(`/backend/quantum/${id}${query}`, {
          method: id === 'agent' ? 'POST' : 'GET',
          headers: {
            Authorization: `Bearer ${token}`,
            'Content-Type': 'application/json',
          },
          body: id === 'agent' ? JSON.stringify({ task }) : undefined,
          cache: 'no-store',
          signal: controller.signal,
        });

      let response = await request(auth.access_token);

      if (response.status === 401) {
        const refresh = await fetch('/backend/auth/refresh', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: auth.refresh_token }),
          signal: controller.signal,
        });

        if (!refresh.ok) {
          setAuth(previous =>
            previous?.refresh_token === auth.refresh_token ? null : previous
          );
          throw new Error('Session expired. Please sign in.');
        }

        const tokens = await refresh.json() as Auth;
        setAuth(tokens);
        response = await request(tokens.access_token);
      }

      if (!response.ok) throw new Error(`API HTTP ${response.status}`);

      const data = await response.json();
      setResults(previous => ({ ...previous, [id]: data }));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      clearTimeout(timeout);
      setBusy('');
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-violet-500/30 bg-[#141827] p-6">
        <p className="text-xs tracking-widest text-violet-400">QUANTUM INTELLIGENCE PLATFORM</p>
        <h2 className="mt-2 text-3xl font-bold text-white">Quantum AI Lab</h2>
        <p className="mt-2 text-sm text-gray-400">
          Qiskit Aer | Hybrid AI | LangGraph | Qwen3 8B
        </p>
        <p className="mt-2 text-xs text-gray-400">
          Simulation environment - synthetic financial and ML data
        </p>
      </div>

      {!auth && <p className="text-amber-400">Sign in through Agents or RAG to run simulations.</p>}
      {error && <p className="rounded-lg border border-red-500/40 p-3 text-red-400">{error}</p>}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {algorithms.map(item => {
          const result = results[item.id];
          const counts = result?.counts as Record<string, number> | undefined;
          const total = counts ? Object.values(counts).reduce((a,b) => a+b, 0) : 0;

          return (
            <section key={item.id} className="rounded-xl border border-[#303747] bg-[#141827] p-5">
              <div className="text-2xl">{item.icon}</div>
              <h3 className="mt-2 font-semibold text-white">{item.name}</h3>
              <p className="mb-4 text-xs text-gray-400">{item.description}</p>

              {item.id === 'simulate' && (
                <select value={shots} onChange={e => setShots(Number(e.target.value))}
                  className="mb-3 w-full rounded bg-[#202638] p-2 text-white">
                  {[512,1024,2048,4096,8192].map(n => <option key={n} value={n}>{n} shots</option>)}
                </select>
              )}

              {item.id === 'noise' && (
                <div className="mb-3 text-sm text-gray-300">
                  Noise: {(noise*100).toFixed(0)}%
                  <input type="range" min="0" max="0.3" step="0.01"
                    value={noise} onChange={e => setNoise(Number(e.target.value))}
                    className="w-full accent-violet-500" />
                </div>
              )}

              <button disabled={!auth || !!busy} onClick={() => run(item.id)}
                className="w-full rounded-lg bg-violet-600 p-2 text-sm font-medium text-white disabled:opacity-40">
                {busy === item.id ? 'Running...' : 'Run algorithm'}
              </button>

              {counts && total > 0 && (
                <div className="mt-4 space-y-2">
                  {Object.entries(counts).sort().map(([state,count]) => (
                    <div key={state}>
                      <div className="flex justify-between text-xs text-gray-300">
                        <span>|{state}&#10217;</span><span>{count}</span>
                      </div>
                      <div className="h-2 rounded bg-[#252c3b]">
                        <div className="h-2 rounded bg-violet-500"
                          style={{width: `${count/total*100}%`}} />
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {result && (
                <pre className="mt-4 max-h-64 overflow-auto rounded bg-[#0d1117] p-3 text-xs text-emerald-400">
                  {JSON.stringify(result,null,2)}
                </pre>
              )}
            </section>
          );
        })}
      </div>

      <section className="rounded-xl border border-violet-500/30 bg-[#141827] p-5">
        <h3 className="text-xl font-semibold text-white">Hybrid Quantum AI Agent</h3>
        <p className="mb-4 text-sm text-gray-400">Autonomous algorithm selection with Qwen3 and LangGraph.</p>

        <textarea value={task} maxLength={1000}
          onChange={e => setTask(e.target.value)}
          className="min-h-24 w-full rounded-lg border border-[#303747] bg-[#0d1117] p-3 text-white" />

        <button disabled={!auth || !!busy || task.trim().length < 3}
          onClick={() => run('agent')}
          className="mt-3 rounded-lg bg-violet-600 px-5 py-2 text-white disabled:opacity-40">
          {busy === 'agent' ? 'Agent running...' : 'Execute Quantum Agent'}
        </button>

        {results.agent && (
          <div className="mt-4 rounded-lg bg-[#0d1117] p-4">
            <p className="mb-3 text-xs text-violet-400">
              Tools: {String(results.agent.tools_used)}
            </p>
            <div className="whitespace-pre-wrap break-words text-sm text-gray-200">
              {String(results.agent.answer)}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
