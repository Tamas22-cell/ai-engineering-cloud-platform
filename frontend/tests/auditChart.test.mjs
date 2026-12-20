import test from 'node:test';
import assert from 'node:assert/strict';
import {auditCounts,auditFilter} from '../src/app/auditChart.mjs';
const events=[{event_type:'login',id:'1'},{event_type:'logout',id:'2'},{event_type:'login',id:'3'}];
test('counts preserve observed categories',()=>assert.deepEqual(auditCounts(events),[{label:'login',count:2},{label:'logout',count:1}]));
test('filter respects category and case-insensitive search',()=>{assert.equal(auditFilter(events,'login',' LOG ').length,2);assert.equal(auditFilter(events,'logout','login').length,0);});
test('empty samples have no invented event categories',()=>assert.deepEqual(auditCounts([]),[]));
test('prototype-like event names are ordinary data',()=>assert.deepEqual(auditCounts([{event_type:'__proto__'}]),[{label:'__proto__',count:1}]));
