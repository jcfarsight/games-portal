import { spawn } from "node:child_process";
const answers = ["yes", "0123456789abcdef0123456789ABCDEF", "76561190000000000"];
const child = spawn(process.execPath, ["scripts/setup.mjs"], { stdio: ["pipe", "inherit", "inherit"] });
const timer = setInterval(() => {
  const next = answers.shift();
  if (next === undefined) { clearInterval(timer); child.stdin.end(); } else child.stdin.write(next + "\r\n");
}, 2500);
child.on("exit", (code) => { clearInterval(timer); process.exit(code ?? 1); });
