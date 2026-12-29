import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import test from "node:test";
import { loginHash, makePassword, USER } from "./login.mjs";

const source = readFileSync(new URL("../infra/login.js", import.meta.url), "utf8");

/** The login function as CloudFront runs it, with Terraform's blank filled in. */
function loginFunction(password) {
  const code = source.replace("${login_hash}", loginHash(password));
  assert.ok(!code.includes("${"), "Terraform would try to fill in something else");
  return new Function("require", `${code}; return handler;`)(createRequire(import.meta.url));
}

const request = (authorization) => ({
  request: {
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

test("anything else is asked to sign in", () => {
  const password = makePassword();
  const handler = loginFunction(password);
  for (const wrong of [undefined, "", "Basic", basic(USER, "x"), basic("x", password), password, loginHash(password)]) {
    const answer = handler(request(wrong));
    assert.equal(answer.statusCode, 401);
    assert.match(answer.headers["www-authenticate"].value, /^Basic /);
  }
});

test("passwords are long and different every time", () => {
  const made = new Set(Array.from({ length: 200 }, makePassword));
  assert.equal(made.size, 200);
  for (const password of made) assert.match(password, /^([a-z2-9]{5}-){4}[a-z2-9]{5}$/);
});
