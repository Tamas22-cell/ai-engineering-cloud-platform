import http from 'k6/http';
import { check, sleep } from 'k6';
import { healthMatches } from './health-contracts.mjs';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export const options = {
    stages: [
        { duration: '30s', target: 10 },
        { duration: '1m', target: 25 },
        { duration: '1m', target: 50 },
        { duration: '30s', target: 0 },
    ],

    thresholds: {
        http_req_failed: ['rate<0.01'],
        http_req_duration: [
            'p(95)<500',
            'p(99)<1000',
        ],
        checks: ['rate>0.99'],
        'checks{probe:live}': ['rate>0.99'],
        'checks{probe:ready}': ['rate>0.99'],
    },

    summaryTrendStats: [
        'avg', 'min', 'med',
        'p(95)', 'p(99)', 'max',
    ],
};

export default function () {
    const live = http.get(
        `${BASE_URL}/health/live`,
        { timeout: '5s' }
    );

    check(live, {
        'liveness OK': r => healthMatches(r, 'live'),
    }, { probe: 'live' });

    const ready = http.get(
        `${BASE_URL}/health/ready`,
        { timeout: '5s' }
    );

    check(ready, {
        'readiness OK': r => healthMatches(r, 'ready'),
    }, { probe: 'ready' });

    sleep(1);
}
