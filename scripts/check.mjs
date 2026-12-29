import { request } from "node:https";

export const PAGE_ORIGIN = "https://jcfarsight.github.io";

function ask(address, method, headers = {}) {
  return new Promise((resolve, reject) => {
    const asked = request(`${address}/api/hidden`, { method, headers: { origin: PAGE_ORIGIN, ...headers }, timeout: 10_000 });
    asked.on("response", (answer) => {
      answer.resume();
      resolve({ status: answer.statusCode, headers: answer.headers });
    });
    asked.on("timeout", () => asked.destroy(new Error("it took too long to answer")));
    asked.on("error", reject);
    asked.end();
  });
}

/** What a browser would trip over, or an empty answer when all is well. Needs no login. */
export async function troubleReaching(address, asking = ask) {
  try {
    const locked = await asking(address, "GET");
    if (locked.status !== 401) return `it answered ${locked.status} without a login, and should answer 401.`;
    const first = await asking(address, "OPTIONS", {
      "access-control-request-method": "GET",
      "access-control-request-headers": "authorization",
    });
    if (first.status !== 204) return `it answered ${first.status} to a browser's first question, and should answer 204.`;
    for (const { headers } of [locked, first]) {
      const allowed = headers["access-control-allow-origin"];
      if (allowed !== PAGE_ORIGIN) return `it lets "${allowed ?? "no website"}" read its answers, and should let ${PAGE_ORIGIN}.`;
    }
    return "";
  } catch (error) {
    // Some connection errors come without a message.
    return error.message || error.code || "it couldn't be reached.";
  }
}
