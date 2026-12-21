import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const source = readFileSync(new URL('../src/app/page.tsx', import.meta.url), 'utf8');
const monitoringPage = readFileSync(new URL('../src/app/monitoring/page.tsx', import.meta.url), 'utf8');
const nav = source.match(/const navItems = \[([\s\S]*?)\];/);
assert.ok(nav, 'navigation configuration exists');
const ids = [...nav[1].matchAll(/\{ id: '([^']+)', label:/g)].map(match => match[1]);
const expected = ['overview','agents','monitoring','rag','mlops','quantum','data','devops','infra','observability','finops','security','skills','performance','quality','recovery','readiness','llmops','agent-control','governance','automation'];

test('all twenty-one dashboard IDs exist exactly once', () => {
  assert.equal(new Set(ids).size, ids.length);
  assert.deepEqual([...ids].sort(), [...expected].sort());
});

test('each dashboard has a rendering branch', () => {
  for (const id of ids) {
    assert.ok(source.includes("active === '" + id + "'"), 'Missing rendering branch: ' + id);
  }
});

test('mobile menu has an accessible toggle and active page marker', () => {
  assert.ok(source.includes('aria-expanded={menuOpen}'));
  assert.ok(source.includes('aria-controls="workspace-navigation"'));
  assert.ok(source.includes('id="workspace-navigation"'));
  assert.ok(source.includes('aria-current={active === item.id'));
  assert.ok(source.includes('setMenuOpen(false)'));
});

test('dashboard navigation rejects unknown IDs', () => {
  assert.ok(source.includes('if (!navItems.some(item => item.id === page)) return;'));
});

test('monitoring page forwards only the authenticated session to the admin metrics view', () => {
  assert.ok(source.includes('<MonitoringPage accessToken={auth?.access_token ?? null} />'));
  assert.ok(monitoringPage.includes('<AdminAgentMonitoring accessToken={accessToken} />'));
  assert.ok(monitoringPage.includes('Sign in with an administrator account'));
});
