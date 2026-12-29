import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { PAGE_ORIGIN, troubleReaching } from "./check.mjs";

const cors = { "access-control-allow-origin": PAGE_ORIGIN };
const site = (answers) => (_, method) => Promise.resolve({ headers: cors, ...answers[method] });
const good = { GET: { status: 401 }, OPTIONS: { status: 204 } };

test("a site that asks for the login is fine", async () => {
  assert.equal(await troubleReaching("https://x", site(good)), "");
});

test("anything a browser would trip over is named", async () => {
  const doubled = { "access-control-allow-origin": `${PAGE_ORIGIN}, ${PAGE_ORIGIN}` };
  for (const [change, words] of [
    [{ GET: { status: 200 } }, /answered 200 without a login/],
    [{ OPTIONS: { status: 403 } }, /answered 403/],
    [{ GET: { status: 401, headers: {} } }, /no website/],
    [{ OPTIONS: { status: 204, headers: doubled } }, /io, https/],
  ]) {
    assert.match(await troubleReaching("https://x", site({ ...good, ...change })), words);
  }
  assert.equal(await troubleReaching("https://x", () => Promise.reject(new Error("no such host"))), "no such host");
  assert.match(await troubleReaching("https://x", () => Promise.reject(new AggregateError([]))), /reached/);
});

test("AWS and this check agree on where the page is", () => {
  const terraform = readFileSync(new URL("../infra/site.tf", import.meta.url), "utf8");
  assert.ok(terraform.includes(`page_origin = "${PAGE_ORIGIN}"`));
});
