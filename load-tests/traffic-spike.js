import http from 'k6/http';
import { check } from 'k6';

const targetUrl = __ENV.TARGET_URL || 'http://localhost:8080';
const spikeRate = Number(__ENV.SPIKE_RATE || 300);

export const options = {
  // A new connection per request, so kube-proxy spreads requests across all pods.
  noConnectionReuse: true,
  scenarios: {
    baseline: {
      executor: 'constant-arrival-rate',
      rate: 50,
      timeUnit: '1s',
      duration: '1m',
      preAllocatedVUs: 20,
      maxVUs: 100,
    },
    spike: {
      executor: 'ramping-arrival-rate',
      startTime: '1m',
      startRate: 50,
      timeUnit: '1s',
      preAllocatedVUs: 100,
      maxVUs: 500,
      stages: [
        { duration: '30s', target: spikeRate },
        { duration: '5m', target: spikeRate },
        { duration: '30s', target: 50 },
      ],
    },
    recovery: {
      executor: 'constant-arrival-rate',
      startTime: '7m',
      rate: 50,
      timeUnit: '1s',
      duration: '2m',
      preAllocatedVUs: 20,
      maxVUs: 100,
    },
  },
  thresholds: {
    'http_req_duration{scenario:spike}': ['p(95)<300'],
    'http_req_failed{scenario:spike}': ['rate<0.01'],
  },
};

export default function () {
  const response = http.get(`${targetUrl}/`);
  check(response, { 'status is 200': (r) => r.status === 200 });
}
