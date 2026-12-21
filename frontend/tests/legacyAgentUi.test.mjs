import test from 'node:test';
import assert from 'node:assert/strict';
import {agentEndpoint, agentPayload, agentReply} from '../src/app/agentRequest.mjs';
import {monitoringCards} from '../src/app/monitoringCards.mjs';
import {readFileSync} from 'node:fs';

test('unified agent uses its authenticated message endpoint, never the workflow route', () => {
  assert.equal(agentEndpoint('unified'), '/agent/invoke');
  assert.deepEqual(agentPayload(agentEndpoint('unified'), ' QAOA ', 'old-thread'), {message:'QAOA'});
});
test('existing agent modes and workflow continuity remain intact', () => {
  assert.deepEqual(['demo','llm','tools','workflow'].map(agentEndpoint), ['/agents/chat','/agents/llm-chat','/agents/tool-chat','/agents/workflow']);
  assert.deepEqual(agentPayload(agentEndpoint('workflow'), ' task ', 'thread'), {task:'task',thread_id:'thread'});
  assert.deepEqual(agentPayload(agentEndpoint('workflow'), ' task ', null), {task:'task'});
  assert.throws(() => agentEndpoint('unknown'));
  assert.throws(() => agentPayload('/unknown', 'x', null));
});
test('tool evidence is included only when returned by the backend', () => {
  assert.equal(agentReply({response:'Done',tools_used:['qaoa_optimize']}), 'Done\n\nTools used: qaoa_optimize');
  assert.equal(agentReply({response:'Done'}), 'Done');
});
test('missing metrics never render fabricated zeros', () => {
  assert.ok(monitoringCards(null).every(([,v]) => v === '—'));
  const empty = {total_runs:0, successful_runs:0, failed_runs:0, success_rate:0, average_duration_ms:0};
  assert.deepEqual(monitoringCards(empty).map(([,v])=>v),[0,0,0,'—','—']);
  assert.deepEqual(monitoringCards({...empty,total_runs:2,successful_runs:1,failed_runs:1,success_rate:50,average_duration_ms:12}).map(([,v])=>v),[2,1,1,'50%','12 ms']);
});
test('agent mode and monitoring refresh use new helpers', () => {
  const agent = readFileSync(new URL('../src/app/AgentsView.tsx', import.meta.url),'utf8');
  const monitor = readFileSync(new URL('../src/app/AdminAgentMonitoring.tsx', import.meta.url),'utf8');
  assert.match(agent, /<option value="unified">/);
  assert.match(agent, /agentEndpoint\(mode\)/);
  assert.match(monitor, /monitoringCards\(metrics\)/);
  assert.match(monitor, /setMetrics\(null\)/);
  assert.match(monitor, /pending\.current === controller/);
});
