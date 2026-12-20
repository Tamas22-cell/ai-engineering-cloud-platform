import test from 'node:test';
import assert from 'node:assert/strict';
import {dailyUsagePoints} from '../src/app/usageChart.mjs';
const row=(date,requests=2,priced=2,cost='0.01')=>({date,requests,priced_requests:priced,tokens:200,estimated_cost_usd:cost});
test('sorts recorded dates without mutating or filling gaps',()=>{const rows=[row('2026-12-20'),row('2026-12-17')];assert.deepEqual(dailyUsagePoints(rows,'tokens'),[{date:'2026-12-17',value:200},{date:'2026-12-20',value:200}]);assert.equal(rows[0].date,'2026-12-20');});
test('partial pricing leaves cost unavailable but coverage measurable',()=>{const rows=[row('2026-12-20',4,1)];assert.equal(dailyUsagePoints(rows,'cost')[0].value,null);assert.equal(dailyUsagePoints(rows,'coverage')[0].value,25);});
test('zero valid cost differs from missing or invalid cost',()=>{assert.equal(dailyUsagePoints([row('a',2,2,'0')],'cost')[0].value,0);for(const cost of ['', 'NaN','-1','Infinity'])assert.equal(dailyUsagePoints([row('a',2,2,cost)],'cost')[0].value,null);});
test('empty data and invalid metric',()=>{assert.deepEqual(dailyUsagePoints([],'requests'),[]);assert.throws(()=>dailyUsagePoints([],'unknown'));});
