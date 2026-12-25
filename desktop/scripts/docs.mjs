import { execFileSync } from "node:child_process";
import { copyFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const DESKTOP = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const REPOSITORY = path.resolve(DESKTOP, "..");
const OUT = path.join(DESKTOP, "public/docs");
const ABOUT_GUIDE = "guides/general-desktop-guide.md";

function bash() {
  if (process.platform !== "win32") return "bash";
  const git = execFileSync("git", ["--exec-path"], { encoding: "utf-8" }).trim();
  return path.resolve(git, "../../../bin/bash.exe");
}

execFileSync(bash(), [path.join(REPOSITORY, "docs-site/build.sh"), OUT, "/docs"], { stdio: "inherit" });
copyFileSync(path.join(REPOSITORY, "docs", ABOUT_GUIDE), path.join(OUT, ABOUT_GUIDE));
