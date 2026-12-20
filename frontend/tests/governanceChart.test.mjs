import test from 'node:test';
import assert from 'node:assert/strict';
import {approvalBreakdown,fixtureBreakdown,promptVersionPoints} from '../src/app/governanceChart.mjs';
test('approval statuses are mutually exclusive with consumed precedence',()=>{const now=Date.parse('2026-12-20T12:00:00Z');const future='2026-12-21';const rows=[{status:'PENDING',expires_at:future},{status:'APPROVED',expires_at:'2026-12-19'},{status:'APPROVED',expires_at:'2026-12-19',consumed_at:'2026-12-18'},{status:'NEW',expires_at:future},{status:'PENDING',expires_at:'invalid'}];assert.deepEqual(Object.fromEntries(approvalBreakdown(rows,now).map(r=>[r.label,r.count])),{PENDING:1,APPROVED:0,REJECTED:0,CONSUMED:1,EXPIRED:1,UNKNOWN:2});});
test('empty approvals return zero counts',()=>assert.equal(approvalBreakdown([],0).reduce((s,r)=>s+r.count,0),0));
test('fixtures count expected outcomes',()=>assert.deepEqual(fixtureBreakdown([{passed:true},{passed:false}]).map(r=>r.count),[1,1]));
test('version chart sorts without mutating and counts unicode characters',()=>{const rows=[{version:2,template:'a😀',is_active:true},{version:1,template:'abc',is_active:false}];assert.deepEqual(promptVersionPoints(rows),[{version:1,characters:3,active:false},{version:2,characters:2,active:true}]);assert.equal(rows[0].version,2);});
