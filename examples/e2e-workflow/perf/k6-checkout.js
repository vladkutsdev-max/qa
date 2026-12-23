import http from "k6/http";
import { check, sleep } from "k6";

export const options = {
  scenarios: {
    checkout_mix: {
      executor: "ramping-vus",
      startVUs: 2,
      stages: [
        { duration: "10s", target: 16 },
        { duration: "20s", target: 16 },
        { duration: "5s", target: 0 },
      ],
    },
  },
  thresholds: {
    http_req_duration: ["p(95)<150", "p(99)<350"],
    http_req_failed: ["rate<0.01"],
  },
};

const BASE_URL = __ENV.BASE_URL || "http://127.0.0.1:8000";

export default function () {
  const createRes = http.post(
    `${BASE_URL}/api/orders`,
    JSON.stringify({ item_sku: "SKU-KB", quantity: 1, promo_code: "VIP10" }),
    {
      headers: {
        "Content-Type": "application/json",
        Authorization: "Bearer alice-token-demo",
      },
    }
  );
  check(createRes, {
    "created 201": (r) => r.status === 201,
    "exact 4860 cents": (r) => r.json("total_cents") === 4860,
  });

  if (createRes.status === 201) {
    const orderId = createRes.json("order_id");
    const idorRes = http.get(`${BASE_URL}/api/orders/${orderId}`, {
      headers: { Authorization: "Bearer bob-token-demo" },
      responseCallback: http.expectedStatuses(403),
    });
    check(idorRes, { "cross-tenant blocked 403": (r) => r.status === 403 });
  }
  sleep(0.2);
}
