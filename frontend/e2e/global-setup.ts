import { createConnection } from "node:net";

/** Rate-limit counters live in Redis; clear the e2e Redis DB so repeated runs start fresh.
 *  Talks to Redis directly (RESP over TCP), so it works whichever Docker context is active. */
export default async function globalSetup() {
  const db = process.env.E2E_REDIS_DB ?? "2";
  const port = Number(process.env.E2E_REDIS_PORT ?? 6381);
  const command = `*2\r\n$6\r\nSELECT\r\n$${db.length}\r\n${db}\r\n*1\r\n$7\r\nFLUSHDB\r\n`;
  try {
    const reply = await new Promise<string>((resolve, reject) => {
      const socket = createConnection({ host: "127.0.0.1", port }, () => socket.write(command));
      let data = "";
      socket.setTimeout(5000, () => socket.destroy(new Error("timeout")));
      socket.on("data", (chunk) => {
        data += chunk.toString();
        if (data.split("\r\n").filter(Boolean).length >= 2) socket.end();
      });
      socket.on("end", () => resolve(data));
      socket.on("error", reject);
    });
    if (!reply.includes("+OK")) throw new Error(reply);
  } catch (error) {
    console.warn(`Could not flush e2e Redis (${String(error)}); rate limits may apply.`);
  }
}
