'use client';
import { useState } from 'react';
import { FixtureChart } from './GovernanceCharts';
import { scanPrompt, runFixtures } from './securityScanner.mjs';

export default function AiSecurityLab() {
  const [prompt, setPrompt] = useState('');
  const [findings, setFindings] = useState<ReturnType<typeof scanPrompt> | null>(null);
  const [results, setResults] = useState<ReturnType<typeof runFixtures> | null>(null);
  return <section className="rounded-xl border border-cyan-500/20 bg-white/5 p-5 space-y-3">
    <h3 className="font-semibold text-cyan-300">AI Security Lab</h3>
    <p className="text-sm text-slate-400">Local heuristic screening for prompt injection, jailbreak and secret-request signals. No LLM call, network transfer or production blocking. Not a penetration test or a security guarantee.</p>
    <label className="block text-sm">Test prompt<textarea value={prompt} maxLength={8000} onChange={e => {setPrompt(e.target.value); setFindings(null);}} className="mt-2 w-full rounded border border-white/15 bg-[#101723] p-3" rows={3} /></label>
    <div className="flex flex-wrap gap-2"><button type="button" disabled={!prompt.trim()} onClick={() => setFindings(scanPrompt(prompt))} className="rounded bg-cyan-700 px-3 py-2 text-sm disabled:opacity-40">Scan prompt</button><button type="button" onClick={() => setResults(runFixtures())} className="rounded border border-cyan-400/40 px-3 py-2 text-sm">Run security fixtures</button></div>
    {findings !== null && <div role="status" className="rounded bg-black/30 p-3 text-sm">{findings.length ? <><p className="text-amber-300">Suspicious patterns detected</p>{findings.map(f => <p key={f.id}>{f.category} · {f.id}</p>)}</> : <p>No known pattern detected. This does not establish safety.</p>}</div>}
    {results && <FixtureChart results={results} />}
    {results && <div className="space-y-2 text-sm"><p className="font-semibold">{results.filter(r => r.passed).length} / {results.length} labeled fixtures matched</p>{results.map(r => <div key={r.name} className="flex justify-between gap-2 border-t border-white/10 py-2"><span>{r.name}</span><span className={r.passed ? 'text-emerald-300' : 'text-red-300'}>{r.passed ? 'PASS' : 'FAIL'}</span></div>)}<p className="text-xs text-slate-400">Small synthetic regression suite, not a measured real-world attack detection rate.</p></div>}
  </section>;
}
