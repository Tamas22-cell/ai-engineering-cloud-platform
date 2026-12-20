import test from 'node:test';
import assert from 'node:assert/strict';
import {ciSummary,ciFilter} from '../src/app/ciChart.mjs';
const runs=[{status:'completed',conclusion:'success',event:'push',head_branch:'main'},{status:'completed',conclusion:'failure',event:'pull_request',head_branch:'feature'},{status:'completed',conclusion:'cancelled',event:'push',head_branch:'main'},{status:'queued',conclusion:null,event:'pull_request',head_branch:'feature'}];
test('outcomes partition the fetched records and retain cancellation',()=>{assert.deepEqual(ciSummary(runs),{success:1,failure:1,pending:1,other:1,total:4,completed:3,successRate:100/3});});
test('pending-only and empty samples do not imply success',()=>{assert.equal(ciSummary([]).successRate,null);assert.equal(ciSummary(runs.slice(-1)).successRate,null);});
test('event and branch filters operate on selected records',()=>{assert.equal(ciFilter(runs,'push','main').length,2);assert.equal(ciFilter(runs,'push','feature').length,0);assert.equal(ciFilter(runs,'all','all').length,4);});
