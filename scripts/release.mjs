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
let trouble;
for (let tries = 0; tries < 6; tries += 1) {
  if (tries > 0) await wait(10_000);
  trouble = await troubleReaching(address.value);
  if (!trouble) break;
}
if (trouble) stop(`${address.value} has a problem: ${trouble}\nThe page wouldn't work, so nothing after this was done. It's safe to run this again.`);
console.log(`${address.value} asks for the password, as it should.`);
const note = join(ROOT, "web", "aws.json");
if (JSON.parse(readFileSync(note, "utf8")).address !== address.value) {
  writeFileSync(note, `{ "address": "${address.value}" }\n`);
}

console.log("\n3 of 3: collecting the games");
const folder = mkdtempSync(join(tmpdir(), "games-portal-"));
for (const job of ["games", "library", "left"]) {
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
time, over the first day for free games and the first few nights for your own. What's left in
each unfinished game arrives over a night or two.`);

const FILES = ["web/aws.json", "infra/.terraform.lock.hcl"];
const changed = read("git", ["status", "--porcelain", "--", ...FILES]);
if (!changed.ok || changed.out) {
  console.log(`
Now tell the page where AWS is. The first two lines keep your own email address out of the
public history.

  git config user.name jcfarsight
  git config user.email jcfarsight@users.noreply.github.com
  git add ${FILES.join(" ")}
  git commit -m "Connect the page to AWS"
  git push`);
}
