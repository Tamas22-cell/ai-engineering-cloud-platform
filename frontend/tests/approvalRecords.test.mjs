import test from 'node:test';
import assert from 'node:assert/strict';
import {parseApprovalRecords} from '../src/app/approvalRecords.mjs';
import {approvalBreakdown} from '../src/app/governanceChart.mjs';
const record={approval_id:'a',task:'test',risk_level:'LOW',status:'PENDING',created_at:'2026-12-20T00:00:00Z',expires_at:'2026-12-20T01:00:00Z'};
test('empty list is a real zero count',()=>{assert.deepEqual(parseApprovalRecords([]),[]);assert.ok(approvalBreakdown([],Date.now()).every(x=>x.count===0));});
test('malformed, duplicate and oversized lists are rejected',()=>{for(const r of [{},[record,record],[{...record,expires_at:'invalid'}],Array.from({length:51},(_,i)=>({...record,approval_id:String(i)}))])assert.throws(()=>parseApprovalRecords(r));});
test('expired records do not count as pending and consumed records take precedence',()=>{const rows=parseApprovalRecords([record,{...record,approval_id:'b',status:'APPROVED',consumed_at:record.created_at}]);const counts=Object.fromEntries(approvalBreakdown(rows,Date.parse('2026-12-20T02:00:00Z')).map(x=>[x.label,x.count]));assert.equal(counts.PENDING,0);assert.equal(counts.APPROVED,0);assert.equal(counts.EXPIRED,1);assert.equal(counts.CONSUMED,1);});
