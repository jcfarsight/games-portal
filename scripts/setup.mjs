// Run once before the first release. Safe to run again: it keeps what's already there.
//
//   node scripts/setup.mjs               first set-up, or to add or change a key
//   node scripts/setup.mjs --new-login   replace the password, then release

import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { createInterface } from "node:readline/promises";
import { REGION, ROOT, read, run, signedInAccount, stop } from "./commands.mjs";
import { loginHash, makePassword, USER } from "./login.mjs";

const questions = createInterface({ input: process.stdin, output: process.stdout });
const ask = async (question) => (await questions.question(question)).trim();

const { account, identity } = signedInAccount();
console.log(`Signed in to AWS account ${account} as ${identity}`);
if ((await ask("Put the games portal in this account? Type yes to go on: ")).toLowerCase() !== "yes") {
  stop("Nothing was changed.");
}

const settings = join(ROOT, "infra", "settings.auto.tfvars");
const hasLogin = existsSync(settings);
if (hasLogin && !readFileSync(settings, "utf8").includes(`account_id = "${account}"`)) {
  stop(`This computer is already set up for another AWS account. Sign in to that one, or delete
${settings} to start again here. Nothing was changed.`);
}

// Where Terraform remembers what it made
const bucket = `games-portal-tfstate-${account}`;
if (read("aws", ["s3api", "head-bucket", "--bucket", bucket, "--expected-bucket-owner", account]).ok) {
  console.log(`Using the bucket ${bucket}`);
  if (!hasLogin) {
    console.log("The site may already be live from another computer. This makes a new password, which replaces the old one when you release.");
    if ((await ask("Type yes to go on: ")).toLowerCase() !== "yes") stop("Nothing was changed.");
  }
} else {
  console.log(`Making the bucket ${bucket}`);
  run("aws", [
    "s3api", "create-bucket", "--bucket", bucket, "--region", REGION,
    "--create-bucket-configuration", `LocationConstraint=${REGION}`,
  ]);
}
run("aws", [
  "s3api", "put-public-access-block", "--bucket", bucket, "--public-access-block-configuration",
  "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true",
]);
run("aws", ["s3api", "put-bucket-versioning", "--bucket", bucket, "--versioning-configuration", "Status=Enabled"]);
writeFileSync(
  join(ROOT, "infra", "backend.hcl"),
  `bucket       = "${bucket}"\nkey          = "games-portal.tfstate"\nregion       = "${REGION}"\nuse_lockfile = true\n`,
);

// The keys go straight from here to AWS. They aren't written to any file.
const KEYS = [
  ["steam-key", "SecureString", "Steam Web API key", /^[0-9A-Fa-f]{32}$/],
  ["steam-id", "String", "Steam ID (17 digits)", /^7656\d{13}$/],
];
for (const [name, type, label, shape] of KEYS) {
  const path = `/games-portal/${name}`;
  const saved = read("aws", ["ssm", "get-parameter", "--name", path, "--query", "Parameter.Name"]).ok;
  const value = await ask(`${label}${saved ? " (already saved, press Enter to keep it)" : ", or press Enter to skip"}: `);
  if (!value) continue;
  if (!shape.test(value)) stop(`That doesn't look like a ${label}, so it wasn't saved. Run this again to retry.`);
  run("aws", ["ssm", "put-parameter", "--name", path, "--type", type, "--value", value, "--overwrite"], {
    stdio: ["ignore", "ignore", "inherit"],
  });
  console.log("Saved in AWS.");
}

if (hasLogin && !process.argv.includes("--new-login")) {
  console.log("\nYour login hasn't changed.");
} else {
  const password = makePassword();
  writeFileSync(settings, `account_id = "${account}"\nlogin_hash = "${loginHash(password)}"\n`);
  console.log(`
Your login for the site. Save it in your password manager now, because it's shown only once.

  User name: ${USER}
  Password:  ${password}`);
}
console.log("\nNext: node scripts/release.mjs");
questions.close();
