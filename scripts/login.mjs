import { createHash, randomInt } from "node:crypto";

/** The page sends this name too, from web/src/aws.ts. */
export const USER = "games";

// No characters that are easy to mix up, such as 0 and O.
const LETTERS = "abcdefghjkmnpqrstuvwxyz23456789";

export function makePassword() {
  const group = () => Array.from({ length: 5 }, () => LETTERS[randomInt(LETTERS.length)]).join("");
  return Array.from({ length: 5 }, group).join("-");
}

/** What infra/login.js compares against: the hash of the header a browser sends. */
export function loginHash(password, user = USER) {
  const header = `Basic ${Buffer.from(`${user}:${password}`).toString("base64")}`;
  return createHash("sha256").update(header).digest("hex");
}
