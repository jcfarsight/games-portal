import { spawnSync } from "node:child_process";
import { fileURLToPath } from "node:url";

export const ROOT = fileURLToPath(new URL("..", import.meta.url));
export const REGION = "ap-southeast-2";

const env = { ...process.env, AWS_REGION: REGION, AWS_DEFAULT_REGION: REGION, AWS_PAGER: "" };

function start(command, args, options) {
  // On Windows npm is a script and not a program, so it needs a shell. The words
  // passed to it are all fixed, never typed in.
  const shell = process.platform === "win32" && command === "npm";
  const settings = { cwd: ROOT, env, shell, ...options };
  const result = shell
    ? spawnSync([command, ...args].join(" "), settings)
    : spawnSync(command, args, settings);
  if (result.error?.code === "ENOENT") stop(`${command} isn't installed, or this window can't find it.`);
  if (result.error) stop(`${command} couldn't start: ${result.error.message}`);
  return result;
}

export function stop(message) {
  console.error(`\n${message}`);
  process.exit(1);
}

/** Run something and show its output. Stops the script when it fails. */
export function run(command, args, options = {}) {
  const { status } = start(command, args, { stdio: "inherit", ...options });
  if (status !== 0) stop(`That step failed (${command} ${args[0]}), so nothing after it was done.`);
}

/** Run something and read its output. */
export function read(command, args) {
  const { status, stdout, stderr } = start(command, args, { encoding: "utf8" });
  return { ok: status === 0, out: stdout.trim(), error: stderr.trim() };
}

export function signedInAccount() {
  const { ok, out } = read("aws", ["sts", "get-caller-identity", "--output", "json"]);
  if (!ok) {
    stop("AWS isn't signed in. Run `aws sso login`, set AWS_PROFILE to the profile you signed in with, and try again.");
  }
  const { Account: account, Arn: identity } = JSON.parse(out);
  return { account, identity };
}
