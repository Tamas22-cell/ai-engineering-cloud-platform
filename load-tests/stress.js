import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export const options = {
    stages: [
        { duration: '30s', target: 25 },
        { duration: '1m', target: 50 },
        { duration: '1m', target: 100 },
        { duration: '1m', target: 200 },
        { duration: '1m', target: 200 },
        { duration: '30s', target: 0 },
    ],

    thresholds: {
        http_req_failed: ['rate<0.05'],
        http_req_duration: [
            'p(95)<1500',
            'p(99)<3000',
        ],
        checks: ['rate>0.95'],
    },

    summaryTrendStats: [
        'avg', 'min', 'med',
        'p(95)', 'p(99)', 'max',
    ],
};

export default function () {
    const responses = http.batch([
        ['GET', `${BASE_URL}/health/live`],
        ['GET', `${BASE_URL}/health/ready`],
        ['GET', `${BASE_URL}/health/integrations`],
    ]);

    for (const response of responses) {
        check(response, {
            'status 200': r => r.status === 200,
        });
    }

    sleep(1);
}
