// Updates AWS, and tells the page where to find it. Terraform shows what it will change
// and waits for you to type yes. GitHub publishes the page itself after each push to main.

import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as wait } from "node:timers/promises";
import { troubleReaching } from "./check.mjs";
import { ROOT, read, run, signedInAccount, stop } from "./commands.mjs";

const infra = join(ROOT, "infra");
for (const file of ["backend.hcl", "settings.auto.tfvars"]) {
  if (!existsSync(join(infra, file))) stop("Run `node scripts/setup.mjs` first.");
}
signedInAccount();

console.log("\n1 of 3: updating AWS");
run("terraform", ["init", "-input=false", "-backend-config=backend.hcl"], { cwd: infra });
run("terraform", ["apply"], { cwd: infra });
const output = read("terraform", [`-chdir=${infra}`, "output", "-json"]);
if (!output.ok) stop("Terraform finished, but its answers couldn't be read.");
const { address, collector } = JSON.parse(output.out);

console.log("\n2 of 3: checking the address");
const note = join(ROOT, "web", "aws.json");
if (JSON.parse(readFileSync(note, "utf8")).address !== address.value) {
  writeFileSync(note, `{ "address": "${address.value}" }\n`);
}
let trouble;
for (let tries = 0; tries < 6; tries += 1) {
  if (tries > 0) await wait(10_000);
  trouble = await troubleReaching(address.value);
  if (!trouble) break;
}
console.log(trouble ? `${address.value} has a problem: ${trouble}` : `${address.value} asks for the login, as it should.`);

console.log("\n3 of 3: collecting the games");
const folder = mkdtempSync(join(tmpdir(), "games-portal-"));
for (const job of ["games", "library"]) {
  const payload = join(folder, `${job}.json`);
  writeFileSync(payload, JSON.stringify({ job }));
  run("aws", [
    "lambda", "invoke", "--function-name", collector.value, "--invocation-type", "Event",
    "--payload", `fileb://${payload}`, join(folder, "answer.json"),
  ], { stdio: ["ignore", "ignore", "inherit"] });
}
rmSync(folder, { recursive: true });

console.log(`
AWS is up to date. The lists fill in over the next few minutes. Pictures arrive a little at a
time, over the first day for free games and the first few nights for your own.`);

const FILES = ["web/aws.json", "infra/.terraform.lock.hcl"];
const changed = read("git", ["status", "--porcelain", "--", ...FILES]);
if (!changed.ok || changed.out) {
  console.log(`
Now tell the page where AWS is. Run these on the main branch:

  git add ${FILES.join(" ")}
  git commit -m "Connect the page to AWS"
  git push`);
}
if (trouble) stop("The page won't work until the problem in step 2 is fixed.");
