import test from 'node:test';
import assert from 'node:assert/strict';
import {parseCsv, profileCsv} from '../src/app/csvProfile.mjs';

test('preserves explicit all-empty records and counts missing and duplicates',()=>{
  const p=profileCsv('a,b\u005cn,\u005cn"",""\u005cn,\u005cn1,2','fixture.csv');
  assert.equal(p.rows,4);
  assert.deepEqual(p.columns.map(c=>c.missing),[3,3]);
  assert.equal(p.duplicateRows,2);
});
test('handles BOM, escaped quotes, CRLF and embedded line breaks',()=>{
  assert.deepEqual(parseCsv('\uFEFFa,b\r\n"line\nnext","a""b"\r\n'),[['a','b'],['line\nnext','a"b']]);
});
test('skips blank physical lines but preserves explicit one-column empty records',()=>{
  assert.deepEqual(parseCsv('a\n\n""\n'),[['a'],['']]);
});
test('rejects malformed quoting and inconsistent rows',()=>{
  for(const text of ['a,b\nx"y,z','a,b\n"x"z,y','a,b\n"x,y','a,b\nx']) assert.throws(()=>profileCsv(text,'x'));
});
test('rejects duplicate headers after trimming and excessive columns',()=>{
  assert.throws(()=>profileCsv('a, a\n1,2','x'));
  assert.throws(()=>parseCsv(Array.from({length:201},(_,i)=>'c'+i).join(',')));
});
test('rejects excessive row count',()=>{
  assert.throws(()=>parseCsv('a\n'+'x\n'.repeat(50001)),/50,000/);
});
