import http from 'k6/http';
import { check } from 'k6';

const targetUrl = __ENV.TARGET_URL || 'http://localhost:8080';

export const options = {
  // A new connection per request, so kube-proxy spreads requests across all pods.
  noConnectionReuse: true,
  scenarios: {
    steady: {
      executor: 'constant-arrival-rate',
      rate: 50,
      timeUnit: '1s',
      duration: __ENV.DURATION || '10m',
      preAllocatedVUs: 20,
      maxVUs: 100,
    },
  },
};

export default function () {
  const response = http.get(`${targetUrl}/`);
  check(response, { 'status is 200': (r) => r.status === 200 });
}
