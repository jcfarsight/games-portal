// Builds the site and puts it live. Terraform shows what it will change in AWS and
// waits for you to type yes.

import { existsSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, relative } from "node:path";
import { ROOT, read, run, signedInAccount, stop } from "./commands.mjs";

const infra = join(ROOT, "infra");
const web = join(ROOT, "web");
for (const file of ["backend.hcl", "settings.auto.tfvars"]) {
  if (!existsSync(join(infra, file))) stop("Run `node scripts/setup.mjs` first.");
}
signedInAccount();

console.log("\n1 of 4: building the website");
run("npm", ["ci", "--no-fund", "--no-audit"], { cwd: web });
run("npm", ["run", "build"], { cwd: web });

console.log("\n2 of 4: updating AWS");
run("terraform", ["init", "-input=false", "-backend-config=backend.hcl"], { cwd: infra });
run("terraform", ["apply"], { cwd: infra });
const answer = read("terraform", [`-chdir=${infra}`, "output", "-json"]);
if (!answer.ok) stop("Terraform finished, but its answers couldn't be read.");
const { address, web_bucket: bucket, collector } = JSON.parse(answer.out);

console.log("\n3 of 4: uploading the website");
const dist = join(web, "dist");
const target = `s3://${bucket.value}`;
// The type is given by hand, because Windows can call a .js file plain text, and the
// browser would then refuse to run it. index.html goes last, once its code is there.
const TYPES = { js: "text/javascript", css: "text/css", svg: "image/svg+xml", html: "text/html; charset=utf-8" };
const files = readdirSync(dist, { recursive: true, withFileTypes: true })
  .filter((file) => file.isFile())
  .map((file) => join(file.parentPath, file.name))
  .sort((a, b) => a.endsWith("index.html") - b.endsWith("index.html"));
for (const file of files) {
  const name = relative(dist, file).replaceAll("\\", "/");
  const type = TYPES[name.split(".").at(-1)];
  if (!type) stop(`${name} is a kind of file this script doesn't know. Add it to TYPES.`);
  const caching = name.startsWith("assets/") ? "public, max-age=31536000, immutable" : "no-cache";
  run("aws", ["s3", "cp", file, `${target}/${name}`, "--content-type", type, "--cache-control", caching, "--only-show-errors"]);
}
// Now the old code can go. data/ and covers/ belong to the collector, so they stay.
run("aws", ["s3", "sync", dist, target, "--delete", "--size-only", "--exclude", "data/*", "--exclude", "covers/*"]);

console.log("\n4 of 4: collecting the games");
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
Live at ${address.value}
The lists fill in over the next few minutes. Pictures arrive a little at a time, over the
first day for free games and the first few nights for your own.`);
