import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  scenarios: {
    candidates_peak: {
      executor: "ramping-vus",
      startVUs: 0,
      stages: [
        { duration: "30s", target: 500 },
        { duration: "1m", target: 2000 },
        { duration: "30s", target: 0 },
      ],
      exec: "candidateFlow",
    },
    staff_reviewers: {
      executor: "constant-vus",
      vus: 50,
      duration: "2m",
      exec: "staffFlow",
    },
  },
  thresholds: {
    http_req_duration: ["p(95)<300"],
    http_req_failed: ["rate<0.01"],
  },
};

const BASE_URL = __ENV.API_URL || "http://localhost:8000/api/v1";

export function candidateFlow() {
  const majorsRes = http.get(`${BASE_URL}/public/majors`);
  check(majorsRes, { "majors 200": (r) => r.status === 200 });

  const roundRes = http.get(`${BASE_URL}/public/rounds/current`);
  check(roundRes, { "round 200": (r) => r.status === 200 });

  sleep(1);
}

export function staffFlow() {
  const loginRes = http.post(
    `${BASE_URL}/auth/login`,
    JSON.stringify({ email: "reviewer2@mda.edu.vn", password: __ENV.STAFF_PW || "Mda@2026!" }),
    { headers: { "Content-Type": "application/json" } }
  );
  if (loginRes.status === 200) {
    const token = loginRes.json("access_token");
    const headers = { Authorization: `Bearer ${token}` };
    const claimRes = http.post(`${BASE_URL}/staff/queue/claim-next`, null, { headers });
    check(claimRes, { "claim 200": (r) => r.status === 200 });
  }
  sleep(1.5);
}
