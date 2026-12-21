import test from 'node:test';
import assert from 'node:assert/strict';
import { healthMatches } from './health-contracts.mjs';

const response = (status, data) => ({ status, json: () => data });
test('liveness and database readiness require their documented response values', () => {
    assert.equal(healthMatches(response(200, { status: 'ok' }), 'live'), true);
    assert.equal(healthMatches(response(200, { status: 'ready', database: 'connected' }), 'ready'), true);
    assert.equal(healthMatches(response(200, { status: 'ready', database: 'disconnected' }), 'ready'), false);
    assert.equal(healthMatches(response(503, { status: 'not_ready', database: 'disconnected' }), 'ready'), false);
    assert.equal(healthMatches(response(200, {}), 'live'), false);
});
test('HTTP 200 with disconnected Redis fails even if Langfuse is configured', () => {
    assert.equal(healthMatches(response(200, { redis: 'disconnected', langfuse: 'configured' }), 'redis'), false);
    assert.equal(healthMatches(response(200, { redis: 'connected', langfuse: 'not_configured' }), 'redis'), true);
});
test('malformed, unavailable, or unexpected health responses fail closed', () => {
    for (const probe of ['live', 'ready', 'redis']) {
        assert.equal(healthMatches({ status: 200, json: () => { throw Error('not JSON'); } }, probe), false);
        assert.equal(healthMatches(response(200, null), probe), false);
        assert.equal(healthMatches(null, probe), false);
        assert.equal(healthMatches(response(500, {}), probe), false);
    }
    assert.equal(healthMatches(response(200, { status: 'ok' }), 'unknown'), false);
});
