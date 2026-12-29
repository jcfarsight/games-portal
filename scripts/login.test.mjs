import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import test from "node:test";
import { loginHash, makePassword, USER } from "./login.mjs";

const source = readFileSync(new URL("../infra/login.js", import.meta.url), "utf8");

const PAGE = "https://jcfarsight.github.io";

/** The login function as CloudFront runs it, with Terraform's blank filled in. */
function loginFunction(password) {
  const code = source.replace("${login_hash}", loginHash(password)).replace("${page_origin}", PAGE);
  assert.ok(!code.includes("${"), "Terraform would try to fill in something else");
  return new Function("require", `${code}; return handler;`)(createRequire(import.meta.url));
}

const request = (authorization, method = "GET") => ({
  request: {
    method,
    uri: "/data/games.json",
    headers: authorization === undefined ? {} : { authorization: { value: authorization } },
  },
});
const basic = (user, password) => `Basic ${Buffer.from(`${user}:${password}`).toString("base64")}`;

test("the right login gets through, and the password goes no further", () => {
  const password = makePassword();
  const passed = loginFunction(password)(request(basic(USER, password)));
  assert.equal(passed.uri, "/data/games.json");
  assert.deepEqual(passed.headers, {});
});

test("anything else is turned away, in a way the page can read", () => {
  const password = makePassword();
  const handler = loginFunction(password);
  for (const wrong of [undefined, "", "Basic", basic(USER, "x"), basic("x", password), password, loginHash(password)]) {
    const answer = handler(request(wrong));
    assert.equal(answer.statusCode, 401);
    assert.equal(answer.headers["access-control-allow-origin"].value, PAGE);
    // This header would make the browser open its own login box over the page.
    assert.equal(answer.headers["www-authenticate"], undefined);
  }
});

test("the browser may ask whether it can send the login, and learns nothing else", () => {
  const answer = loginFunction(makePassword())(request(undefined, "OPTIONS"));
  assert.equal(answer.statusCode, 204);
  assert.equal(answer.body, undefined);
  assert.equal(answer.headers["access-control-allow-origin"].value, PAGE);
  for (const name of ["authorization", "content-type", "x-amz-content-sha256"]) {
    assert.ok(answer.headers["access-control-allow-headers"].value.includes(name));
  }
});

test("passwords are long and different every time", () => {
  const made = new Set(Array.from({ length: 200 }, makePassword));
  assert.equal(made.size, 200);
  for (const password of made) assert.match(password, /^([a-z2-9]{5}-){4}[a-z2-9]{5}$/);
});
