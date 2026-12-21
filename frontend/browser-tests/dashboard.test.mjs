import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';
import { test, before, after } from 'node:test';

const installRoot = process.env.PLAYWRIGHT_MODULE_ROOT;
if (!installRoot || !path.isAbsolute(installRoot)) throw new Error('Set PLAYWRIGHT_MODULE_ROOT to the isolated Playwright installation');
const { chromium } = createRequire(path.join(installRoot, 'package.json'))('playwright');
const origin = 'http://127.0.0.1:3100';
const names = ['Overview','Agents','RAG','MLOps','Quantum AI','Data Eng','DevOps','Infrastructure','Observability','FinOps','Security','Skills','Performance','AI Quality','Disaster Recovery','Production Readiness','LLMOps','Agent Control','AI Governance','Automation Hub'];
let browser;
before(async () => { browser = await chromium.launch({ headless:true }); });
after(async () => { await browser?.close(); });

async function isolated(viewport, run) {
  const context = await browser.newContext({ viewport, serviceWorkers:'block', acceptDownloads:true });
  const errors = [], external = [], calls = [];
  let loginAllowed = false;
  const tokens = {access_token:'fixture-access',refresh_token:'fixture-refresh'};
  const refreshed = {access_token:'fixture-rotated-access',refresh_token:'fixture-rotated-refresh'};
  let releaseState = 'passed';
  try {
    await context.route('**/*', async route => {
      const request = route.request();
      const url = new URL(request.url());
      const endpoint = url.pathname.replace(/^\/backend/, '');
      const json = (body,status=200) => route.fulfill({status,json:body,headers:{'access-control-allow-origin':origin}});
      if (url.origin === 'https://api.github.com' && url.pathname.endsWith('/actions/runs')) return json({workflow_runs:[]});
      if (url.origin !== origin) {
        external.push(url.origin);
        return route.abort('blockedbyclient');
      }
      if (!url.pathname.startsWith('/backend/') && !url.pathname.startsWith('/api/')) return route.continue();
      calls.push({path:endpoint,method:request.method(),authorization:request.headers().authorization});
      if (endpoint === '/health/live') return json({status:'ok'});
      if (endpoint === '/health/ready') return json({status:'ready',database:'connected'});
      if (endpoint === '/health/integrations') return json({redis:'connected',langfuse:'not_configured'});
      if (endpoint === '/auth/login') return loginAllowed ? json(tokens) : json({detail:'Invalid email or password'},401);
      if (endpoint === '/auth/refresh') {
        return request.postDataJSON().refresh_token === tokens.refresh_token ? json(refreshed) : json({detail:'Invalid refresh token'},401);
      }
      if (endpoint === '/agents/workflow/runs') return json([]);
      if (endpoint === '/api/agent-metrics') return json({detail:'Forbidden'},403);
      if (endpoint === '/api/readiness-ci') {
        if (releaseState === 'unavailable') return json({detail:'Unavailable'},503);
        return json({ci:releaseState,infrastructure:releaseState,audit:releaseState,secretScanning:releaseState,releaseChecks:releaseState,commit:'a'.repeat(40),checkedAt:'2026-12-21T08:00:00Z',completedAt:'2026-12-21T08:00:00Z',url:'https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions',secretUrl:null});
      }
      if (endpoint === '/auth/me') return json({id:'fixture-viewer',email:'fixture@example.invalid',role:'viewer',is_active:true});
      if (endpoint === '/rag/documents') return json([]);
      return json({detail:'Unavailable in isolated browser fixture'},503);
    });
    const page = await context.newPage();
    page.on('pageerror', e => errors.push(e.name + ': ' + e.message));
    await page.goto(origin, {waitUntil:'domcontentloaded'});
    await page.getByRole('heading',{name:'AI Engineering Cloud Platform',exact:true}).waitFor();
    await page.getByText('FastAPI reachable · PostgreSQL: Connected',{exact:true}).waitFor();
    await run({page, calls, allowLogin(){loginAllowed=true;}, setRelease(value){releaseState=value;}});
    assert.deepEqual(errors, [], 'Browser runtime exceptions');
    assert.deepEqual(external, [], 'Unexpected outbound requests were blocked');
  } finally { await context.close(); }
}

async function go(page,label,mobile=false) {
  if (mobile) await page.getByRole('button',{name:'Show dashboards · 20',exact:true}).click();
  const nav = page.getByRole('navigation',{name:'Workspace dashboards'});
  // Match the trailing label, allowing the existing decorative emoji.
  const button = page.locator('#workspace-navigation button').filter({hasText: new RegExp('^[^A-Za-z0-9]*' + label + '$')});
  await button.click();
  await page.locator('header h1').filter({hasText:new RegExp('^'+label+'$')}).waitFor();
  assert.equal(await button.getAttribute('aria-current'),'page');
  if (mobile) assert.equal(await nav.isVisible(),false);
  await page.locator('#workspace-content').locator('h2,h3').first().waitFor({state:'visible'});
}

test('desktop: all 20 workspaces mount and navigate', {timeout:90000}, async () => {
  await isolated({width:1440,height:900}, async ({page}) => {
    const nav = page.getByRole('navigation',{name:'Workspace dashboards'});
    assert.equal(await nav.getByRole('button').count(),20);
    for (const name of names) {
      await go(page,name);
      assert.ok((await page.locator('#workspace-content').innerText()).trim().length>20,name+' is empty');
    }
    await go(page,'Agent Control');
    await page.getByRole('heading',{name:'Authentication required',exact:true}).waitFor();
    await go(page,'AI Governance');
    await page.getByRole('heading',{name:'Authentication required',exact:true}).waitFor();
  });
});

test('mobile: collapsed navigation and CSV profile + downloaded JSON', {timeout:60000}, async () => {
  await isolated({width:390,height:844}, async ({page,calls}) => {
    const nav=page.getByRole('navigation',{name:'Workspace dashboards'});
    assert.equal(await nav.isVisible(),false);
    await go(page,'Data Eng',true);
    const input=page.getByLabel('Select CSV file');
    const beforeCalls=calls.length;
    await input.setInputFiles({name:'fixture.csv',mimeType:'text/csv',buffer:Buffer.from('x,y\n1,a\n1,a\n2,\n')});
    await page.getByRole('heading',{name:'Column quality report',exact:true}).waitFor();
    const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Download JSON report',exact:true}).click()]);
    assert.equal(download.suggestedFilename(),'fixture-quality-report.json');
    const report=JSON.parse(await readFile(await download.path(),'utf8'));
    assert.deepEqual(report.summary,{rows:3,columns:2,duplicate_rows:1});
    assert.equal(report.columns.find(x=>x.name==='y').missing_values,1);
    await input.setInputFiles({name:'invalid.csv',mimeType:'text/csv',buffer:Buffer.from('x,x\n1,2')});
    await page.getByRole('alert').waitFor();
    assert.equal(await page.getByRole('button',{name:'Download JSON report',exact:true}).count(),0);
    assert.ok(calls.slice(beforeCalls).every(x=>x.method==='GET'),'CSV must not be sent to a backend');
    await go(page,'Production Readiness',true);
  });
});

test('login error, shared session and nonadmin monitoring refusal', {timeout:60000}, async () => {
  await isolated({width:1440,height:900}, async ({page,calls,allowLogin}) => {
    await go(page,'Agents');
    await page.getByLabel('Email',{exact:true}).fill('fixture@example.invalid');
    await page.getByLabel('Password',{exact:true}).fill('fixture-password-not-real');
    await page.getByRole('button',{name:'Sign in',exact:true}).click();
    await page.getByRole('alert').filter({hasText:'Invalid email or password'}).first().waitFor();
    allowLogin();
    await page.getByRole('button',{name:'Sign in',exact:true}).click();
    await page.getByRole('button',{name:'Sign out',exact:true}).waitFor();
    await go(page,'Observability');
    await page.getByText('Administrator access required. Sign in again if the session expired.',{exact:false}).first().waitFor();
    assert.ok(calls.some(x=>x.path==='/api/agent-metrics'&&x.authorization==='Bearer fixture-access'));
    await go(page,'Agents');
    await page.getByRole('button',{name:'Sign out',exact:true}).waitFor();
    await page.getByRole('button',{name:'Sign out',exact:true}).click();
    await page.getByRole('button',{name:'Sign in',exact:true}).waitFor();
    await page.waitForFunction(()=>sessionStorage.getItem('ai-engineering-auth')===null);
  });
});

test('release evidence distinguishes passed, pending and unavailable', {timeout:45000}, async () => {
  await isolated({width:1440,height:900}, async ({page,setRelease}) => {
    await go(page,'Production Readiness');
    await page.getByText('Automated release checks: Passed',{exact:true}).waitFor();
    setRelease('pending');
    await page.getByRole('button',{name:'Refresh evidence',exact:true}).click();
    await page.getByText('Automated release checks: Pending',{exact:true}).waitFor();
    setRelease('unavailable');
    await page.getByRole('button',{name:'Refresh evidence',exact:true}).click();
    await page.getByText('Current commit evidence unavailable. Check GitHub Actions.',{exact:true}).waitFor();
    assert.equal(await page.getByText('Automated release checks: Passed',{exact:true}).count(),0);
    await page.getByText('Stable v1.0.0 has not been approved.',{exact:false}).waitFor();
  });
});
)});
  await button.click();
  await page.locator('header h1').filter({hasText:new RegExp('^'+label+'$')}).waitFor();
  assert.equal(await button.getAttribute('aria-current'),'page');
  if (mobile) assert.equal(await nav.isVisible(),false);
  await page.locator('#workspace-content').locator('h2,h3').first().waitFor({state:'visible'});
}

test('desktop: all 20 workspaces mount and navigate', {timeout:90000}, async () => {
  await isolated({width:1440,height:900}, async ({page}) => {
    const nav = page.getByRole('navigation',{name:'Workspace dashboards'});
    assert.equal(await nav.getByRole('button').count(),20);
    for (const name of names) {
      await go(page,name);
      assert.ok((await page.locator('#workspace-content').innerText()).trim().length>20,name+' is empty');
    }
    await go(page,'Agent Control');
    await page.getByRole('heading',{name:'Authentication required',exact:true}).waitFor();
    await go(page,'AI Governance');
    await page.getByRole('heading',{name:'Authentication required',exact:true}).waitFor();
  });
});

test('mobile: collapsed navigation and CSV profile + downloaded JSON', {timeout:60000}, async () => {
  await isolated({width:390,height:844}, async ({page,calls}) => {
    const nav=page.getByRole('navigation',{name:'Workspace dashboards'});
    assert.equal(await nav.isVisible(),false);
    await go(page,'Data Eng',true);
    const input=page.getByLabel('Select CSV file');
    const beforeCalls=calls.length;
    await input.setInputFiles({name:'fixture.csv',mimeType:'text/csv',buffer:Buffer.from('x,y\n1,a\n1,a\n2,\n')});
    await page.getByRole('heading',{name:'Column quality report',exact:true}).waitFor();
    const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Download JSON report',exact:true}).click()]);
    assert.equal(download.suggestedFilename(),'fixture-quality-report.json');
    const report=JSON.parse(await readFile(await download.path(),'utf8'));
    assert.deepEqual(report.summary,{rows:3,columns:2,duplicate_rows:1});
    assert.equal(report.columns.find(x=>x.name==='y').missing_values,1);
    await input.setInputFiles({name:'invalid.csv',mimeType:'text/csv',buffer:Buffer.from('x,x\n1,2')});
    await page.getByRole('alert').waitFor();
    assert.equal(await page.getByRole('button',{name:'Download JSON report',exact:true}).count(),0);
    assert.ok(calls.slice(beforeCalls).every(x=>x.method==='GET'),'CSV must not be sent to a backend');
    await go(page,'Production Readiness',true);
  });
});

test('login error, shared session and nonadmin monitoring refusal', {timeout:60000}, async () => {
  await isolated({width:1440,height:900}, async ({page,calls,allowLogin}) => {
    await go(page,'Agents');
    await page.getByLabel('Email',{exact:true}).fill('fixture@example.invalid');
    await page.getByLabel('Password',{exact:true}).fill('fixture-password-not-real');
    await page.getByRole('button',{name:'Sign in',exact:true}).click();
    await page.getByRole('alert').filter({hasText:'Invalid email or password'}).first().waitFor();
    allowLogin();
    await page.getByRole('button',{name:'Sign in',exact:true}).click();
    await page.getByRole('button',{name:'Sign out',exact:true}).waitFor();
    await go(page,'Observability');
    await page.getByText('Administrator access required. Sign in again if the session expired.',{exact:false}).first().waitFor();
    assert.ok(calls.some(x=>x.path==='/api/agent-metrics'&&x.authorization==='Bearer fixture-access'));
    await go(page,'Agents');
    await page.getByRole('button',{name:'Sign out',exact:true}).waitFor();
    await page.getByRole('button',{name:'Sign out',exact:true}).click();
    await page.getByRole('button',{name:'Sign in',exact:true}).waitFor();
    await page.waitForFunction(()=>sessionStorage.getItem('ai-engineering-auth')===null);
  });
});

test('release evidence distinguishes passed, pending and unavailable', {timeout:45000}, async () => {
  await isolated({width:1440,height:900}, async ({page,setRelease}) => {
    await go(page,'Production Readiness');
    await page.getByText('Automated release checks: Passed',{exact:true}).waitFor();
    setRelease('pending');
    await page.getByRole('button',{name:'Refresh evidence',exact:true}).click();
    await page.getByText('Automated release checks: Pending',{exact:true}).waitFor();
    setRelease('unavailable');
    await page.getByRole('button',{name:'Refresh evidence',exact:true}).click();
    await page.getByText('Current commit evidence unavailable. Check GitHub Actions.',{exact:true}).waitFor();
    assert.equal(await page.getByText('Automated release checks: Passed',{exact:true}).count(),0);
    await page.getByText('Stable v1.0.0 has not been approved.',{exact:false}).waitFor();
  });
});
)});
  await button.click();
  await page.locator('header h1').filter({hasText:new RegExp('^'+label+'$')}).waitFor();
  assert.equal(await button.getAttribute('aria-current'),'page');
  if (mobile) assert.equal(await nav.isVisible(),false);
  await page.locator('#workspace-content').locator('h2,h3').first().waitFor({state:'visible'});
}

test('desktop: all 20 workspaces mount and navigate', {timeout:90000}, async () => {
  await isolated({width:1440,height:900}, async ({page}) => {
    const nav = page.getByRole('navigation',{name:'Workspace dashboards'});
    assert.equal(await nav.getByRole('button').count(),20);
    for (const name of names) {
      await go(page,name);
      assert.ok((await page.locator('#workspace-content').innerText()).trim().length>20,name+' is empty');
    }
    await go(page,'Agent Control');
    await page.getByRole('heading',{name:'Authentication required',exact:true}).waitFor();
    await go(page,'AI Governance');
    await page.getByRole('heading',{name:'Authentication required',exact:true}).waitFor();
  });
});

test('mobile: collapsed navigation and CSV profile + downloaded JSON', {timeout:60000}, async () => {
  await isolated({width:390,height:844}, async ({page,calls}) => {
    const nav=page.getByRole('navigation',{name:'Workspace dashboards'});
    assert.equal(await nav.isVisible(),false);
    await go(page,'Data Eng',true);
    const input=page.getByLabel('Select CSV file');
    const beforeCalls=calls.length;
    await input.setInputFiles({name:'fixture.csv',mimeType:'text/csv',buffer:Buffer.from('x,y\n1,a\n1,a\n2,\n')});
    await page.getByRole('heading',{name:'Column quality report',exact:true}).waitFor();
    const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Download JSON report',exact:true}).click()]);
    assert.equal(download.suggestedFilename(),'fixture-quality-report.json');
    const report=JSON.parse(await readFile(await download.path(),'utf8'));
    assert.deepEqual(report.summary,{rows:3,columns:2,duplicate_rows:1});
    assert.equal(report.columns.find(x=>x.name==='y').missing_values,1);
    await input.setInputFiles({name:'invalid.csv',mimeType:'text/csv',buffer:Buffer.from('x,x\n1,2')});
    await page.getByRole('alert').waitFor();
    assert.equal(await page.getByRole('button',{name:'Download JSON report',exact:true}).count(),0);
    assert.ok(calls.slice(beforeCalls).every(x=>x.method==='GET'),'CSV must not be sent to a backend');
    await go(page,'Production Readiness',true);
  });
});

test('login error, shared session and nonadmin monitoring refusal', {timeout:60000}, async () => {
  await isolated({width:1440,height:900}, async ({page,calls,allowLogin}) => {
    await go(page,'Agents');
    await page.getByLabel('Email',{exact:true}).fill('fixture@example.invalid');
    await page.getByLabel('Password',{exact:true}).fill('fixture-password-not-real');
    await page.getByRole('button',{name:'Sign in',exact:true}).click();
    await page.getByRole('alert').filter({hasText:'Invalid email or password'}).first().waitFor();
    allowLogin();
    await page.getByRole('button',{name:'Sign in',exact:true}).click();
    await page.getByRole('button',{name:'Sign out',exact:true}).waitFor();
    await go(page,'Observability');
    await page.getByText('Administrator access required. Sign in again if the session expired.',{exact:false}).first().waitFor();
    assert.ok(calls.some(x=>x.path==='/api/agent-metrics'&&x.authorization==='Bearer fixture-access'));
    await go(page,'Agents');
    await page.getByRole('button',{name:'Sign out',exact:true}).waitFor();
    await page.getByRole('button',{name:'Sign out',exact:true}).click();
    await page.getByRole('button',{name:'Sign in',exact:true}).waitFor();
    await page.waitForFunction(()=>sessionStorage.getItem('ai-engineering-auth')===null);
  });
});

test('release evidence distinguishes passed, pending and unavailable', {timeout:45000}, async () => {
  await isolated({width:1440,height:900}, async ({page,setRelease}) => {
    await go(page,'Production Readiness');
    await page.getByText('Automated release checks: Passed',{exact:true}).waitFor();
    setRelease('pending');
    await page.getByRole('button',{name:'Refresh evidence',exact:true}).click();
    await page.getByText('Automated release checks: Pending',{exact:true}).waitFor();
    setRelease('unavailable');
    await page.getByRole('button',{name:'Refresh evidence',exact:true}).click();
    await page.getByText('Current commit evidence unavailable. Check GitHub Actions.',{exact:true}).waitFor();
    assert.equal(await page.getByText('Automated release checks: Passed',{exact:true}).count(),0);
    await page.getByText('Stable v1.0.0 has not been approved.',{exact:false}).waitFor();
  });
});
)});
  await button.click();
  await page.locator('header h1').filter({hasText:new RegExp('^'+label+'$')}).waitFor();
  assert.equal(await button.getAttribute('aria-current'),'page');
  if (mobile) assert.equal(await nav.isVisible(),false);
  await page.locator('#workspace-content').locator('h2,h3').first().waitFor({state:'visible'});
}

test('desktop: all 20 workspaces mount and navigate', {timeout:90000}, async () => {
  await isolated({width:1440,height:900}, async ({page}) => {
    const nav = page.getByRole('navigation',{name:'Workspace dashboards'});
    assert.equal(await nav.getByRole('button').count(),20);
    for (const name of names) {
      await go(page,name);
      assert.ok((await page.locator('#workspace-content').innerText()).trim().length>20,name+' is empty');
    }
    await go(page,'Agent Control');
    await page.getByRole('heading',{name:'Authentication required',exact:true}).waitFor();
    await go(page,'AI Governance');
    await page.getByRole('heading',{name:'Authentication required',exact:true}).waitFor();
  });
});

test('mobile: collapsed navigation and CSV profile + downloaded JSON', {timeout:60000}, async () => {
  await isolated({width:390,height:844}, async ({page,calls}) => {
    const nav=page.getByRole('navigation',{name:'Workspace dashboards'});
    assert.equal(await nav.isVisible(),false);
    await go(page,'Data Eng',true);
    const input=page.getByLabel('Select CSV file');
    const beforeCalls=calls.length;
    await input.setInputFiles({name:'fixture.csv',mimeType:'text/csv',buffer:Buffer.from('x,y\n1,a\n1,a\n2,\n')});
    await page.getByRole('heading',{name:'Column quality report',exact:true}).waitFor();
    const [download]=await Promise.all([page.waitForEvent('download'),page.getByRole('button',{name:'Download JSON report',exact:true}).click()]);
    assert.equal(download.suggestedFilename(),'fixture-quality-report.json');
    const report=JSON.parse(await readFile(await download.path(),'utf8'));
    assert.deepEqual(report.summary,{rows:3,columns:2,duplicate_rows:1});
    assert.equal(report.columns.find(x=>x.name==='y').missing_values,1);
    await input.setInputFiles({name:'invalid.csv',mimeType:'text/csv',buffer:Buffer.from('x,x\n1,2')});
    await page.getByRole('alert').waitFor();
    assert.equal(await page.getByRole('button',{name:'Download JSON report',exact:true}).count(),0);
    assert.ok(calls.slice(beforeCalls).every(x=>x.method==='GET'),'CSV must not be sent to a backend');
    await go(page,'Production Readiness',true);
  });
});

test('login error, shared session and nonadmin monitoring refusal', {timeout:60000}, async () => {
  await isolated({width:1440,height:900}, async ({page,calls,allowLogin}) => {
    await go(page,'Agents');
    await page.getByLabel('Email',{exact:true}).fill('fixture@example.invalid');
    await page.getByLabel('Password',{exact:true}).fill('fixture-password-not-real');
    await page.getByRole('button',{name:'Sign in',exact:true}).click();
    await page.getByRole('alert').filter({hasText:'Invalid email or password'}).first().waitFor();
    allowLogin();
    await page.getByRole('button',{name:'Sign in',exact:true}).click();
    await page.getByRole('button',{name:'Sign out',exact:true}).waitFor();
    await go(page,'Observability');
    await page.getByText('Administrator access required. Sign in again if the session expired.',{exact:false}).first().waitFor();
    assert.ok(calls.some(x=>x.path==='/api/agent-metrics'&&x.authorization==='Bearer fixture-access'));
    await go(page,'Agents');
    await page.getByRole('button',{name:'Sign out',exact:true}).waitFor();
    await page.getByRole('button',{name:'Sign out',exact:true}).click();
    await page.getByRole('button',{name:'Sign in',exact:true}).waitFor();
    await page.waitForFunction(()=>sessionStorage.getItem('ai-engineering-auth')===null);
  });
});

test('release evidence distinguishes passed, pending and unavailable', {timeout:45000}, async () => {
  await isolated({width:1440,height:900}, async ({page,setRelease}) => {
    await go(page,'Production Readiness');
    await page.getByText('Automated release checks: Passed',{exact:true}).waitFor();
    setRelease('pending');
    await page.getByRole('button',{name:'Refresh evidence',exact:true}).click();
    await page.getByText('Automated release checks: Pending',{exact:true}).waitFor();
    setRelease('unavailable');
    await page.getByRole('button',{name:'Refresh evidence',exact:true}).click();
    await page.getByText('Current commit evidence unavailable. Check GitHub Actions.',{exact:true}).waitFor();
    assert.equal(await page.getByText('Automated release checks: Passed',{exact:true}).count(),0);
    await page.getByText('Stable v1.0.0 has not been approved.',{exact:false}).waitFor();
  });
});
