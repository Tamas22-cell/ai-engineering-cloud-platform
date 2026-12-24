import test from 'node:test';
import assert from 'node:assert/strict';
import { parseEvaluationReport } from '../src/app/evaluationReport.mjs';

for (const [engine, keys] of [
  ['deepeval', ['faithfulness', 'answer_relevancy', 'hallucination']],
  ['ragas', ['faithfulness', 'context_precision', 'context_recall']],
]) {
  const metrics = score => Object.fromEntries(keys.map(key => [key, score]));
  const fixture = () => ({
    engine, engine_version: 'fixture', judge_model: 'local',
    status: 'COMPLETED', input_hash: 'a'.repeat(64), sample_count: 2,
    metrics: metrics(0.5),
    results: [{ user_input: 'q1', metrics: metrics(0) }, { user_input: 'q2', metrics: metrics(1) }],
  });
  const parse = value => parseEvaluationReport(value, engine, keys);
  test(engine + ': accepts consistent completed and legacy reports', () => {
    const report = fixture();
    assert.equal(parse(report), report);
    delete report.status;
    delete report.input_hash;
    assert.equal(parse(report), report);
  });
  test(engine + ': rejects incomplete and failed reports even with valid old scores', () => {
    for (const status of ['FAILED', 'IN_PROGRESS', null, 'UNKNOWN']) {
      assert.throws(() => parse({ ...fixture(), status }), /not completed/);
    }
  });
  test(engine + ': rejects duplicate question rows', () => {
    const report = fixture();
    report.results[1].user_input = report.results[0].user_input;
    assert.throws(() => parse(report), /Duplicate question/);
  });
  test(engine + ': rejects malformed hashes', () => {
    for (const input_hash of [null, true, 'bad', 'z'.repeat(64)]) {
      assert.throws(() => parse({ ...fixture(), input_hash }), /Invalid input hash/);
    }
  });
  test(engine + ': rejects malformed metrics and inconsistent aggregates', () => {
    for (const score of [true, '0.5', NaN, Infinity, -1, 2]) {
      const report = fixture();
      report.results[0].metrics[keys[0]] = score;
      assert.throws(() => parse(report), /Invalid metric/);
    }
    const report = fixture();
    report.metrics[keys[0]] = 0.9;
    assert.throws(() => parse(report), /Aggregate mismatch/);
    assert.throws(() => parse({ ...fixture(), metrics: [] }), /Missing metrics/);
  });
  test(engine + ': rejects wrong engine and sample count', () => {
    assert.throws(() => parse({ ...fixture(), engine: 'wrong' }), /metadata/);
    assert.throws(() => parse({ ...fixture(), sample_count: 1 }), /sample count/);
  });
}
