import http from 'k6/http';
import { check, sleep } from 'k6';

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8080';
const STUDENT_EMAIL = __ENV.STUDENT_EMAIL || 'student@example.test';
const STUDENT_PASSWORD = __ENV.STUDENT_PASSWORD || 'StudentDemo123!';

export const options = {
  stages: [
    { duration: '30s', target: 10 },
    { duration: '60s', target: 30 },
    { duration: '30s', target: 50 },
    { duration: '30s', target: 0 },
  ],
  thresholds: {
    http_req_duration: ['p(95)<300'],
    http_req_failed: ['rate<0.01'],
  },
};

export function setup() {
  const response = http.post(`${BASE_URL}/login`, JSON.stringify({ email: STUDENT_EMAIL, password: STUDENT_PASSWORD }), {
    headers: { 'Content-Type': 'application/json' },
  });
  check(response, { 'login succeeds': (r) => r.status === 200 });
  const cookie = response.cookies.session && response.cookies.session.length ? response.cookies.session[0].value : null;
  if (!cookie) throw new Error('Session cookie tidak ditemukan; periksa login dan konfigurasi cookie.');
  return { cookie };
}

export default function (data) {
  const response = http.get(`${BASE_URL}/appointments`, {
    headers: { Cookie: `session=${data.cookie}`, Accept: 'application/json' },
    tags: { endpoint: 'GET /appointments' },
  });
  check(response, {
    'HTTP 200': (r) => r.status === 200,
    'JSON response': (r) => r.headers['Content-Type'] && r.headers['Content-Type'].includes('application/json'),
    'backend identity present': (r) => Boolean(r.headers['X-Handled-By']),
  });
  sleep(1);
}
