import { execSync } from "node:child_process";

/** Rate-limit counters live in Redis; clear the e2e Redis DB so repeated runs start fresh. */
export default function globalSetup() {
  const db = process.env.E2E_REDIS_DB ?? "2";
  try {
    execSync(`docker compose -f ../docker-compose.yml exec -T redis redis-cli -n ${db} FLUSHDB`, { stdio: "ignore" });
  } catch {
    console.warn("Could not flush e2e Redis; rate limits may apply.");
  }
}
