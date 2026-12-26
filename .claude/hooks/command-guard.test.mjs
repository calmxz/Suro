// Run: node --test .claude/hooks/command-guard.test.mjs
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { test } from "node:test";
import { fileURLToPath } from "node:url";

const HOOK = fileURLToPath(new URL("./command-guard.mjs", import.meta.url));

function reason(command) {
  const input = JSON.stringify({ tool_name: "Bash", tool_input: { command } });
  const run = spawnSync(process.execPath, [HOOK], { input, encoding: "utf8" });
  assert.equal(run.status, 0, run.stderr);
  if (!run.stdout) return null;
  const output = JSON.parse(run.stdout).hookSpecificOutput;
  assert.equal(output.permissionDecision, "deny");
  return output.permissionDecisionReason;
}

const REFUSED = {
  "whole command": [
    "uv run check.py | tail -20",
    "uv run check.py 2>&1",
    "uv run check.py > out.txt",
    "uv run check.py; echo done",
    "uv run check.py && git push",
    "uv run check.py &",
    "git status && uv run check.py",
    "cd repo && uv run check.py | tail",
    "uv run ./check.py | tail",
  "timeout 500 uv run check.py | tail",
  "A=1 uv run check.py | tail",
    "uv run check.py --part rest | tail",
    "uv run check.py --part quick; uv run check.py | tail",
  ],
  "npm run format": [
    "npx prettier --write src/Next.tsx",
    "npx --yes prettier --check .",
    "cd web && npx prettier .",
    "(cd web && npx prettier .)",
  ],
  "npm run lint": ["npx eslint ."],
  "uv run ty check": ["uv run mypy tests", "uv run pyright tests/conftest.py", "uvx mypy .", "mypy ."],
  "uv run ruff format": ["uv run black .", "true\nuvx black ."],
};
const ALLOWED = [
  "uv run check.py",
  "  uv run check.py\n",
  "cd /c/repo && uv run check.py",
  'cd "C:/My Repo" && uv run check.py',
  "uv run check.py --part rest",
  "Set-Location C:\\Repo; uv run check.py",
  "sed -i s/a/b/ README.md # then uv run check.py",
  "uv run check.py --part quick 2>&1 | tail -40",
  "cat check.py | head",
  "git add check.py && git commit -m 'test: change check.py'",
  "git commit -F - <<'EOF'\nfix: a\n\nuv run check.py | tail\nnpx prettier .\nEOF",
  'grep -rn "npx prettier\\|uv run mypy" docs',
  "echo 'x; mypy .'",
  "ls node_modules/prettier",
  "npm run format",
  "uv run ty check .",
];

for (const [words, commands] of Object.entries(REFUSED)) {
  for (const command of commands) {
    test(`refuses ${JSON.stringify(command)}`, () => {
      assert.ok(reason(command)?.includes(words), `${reason(command)}`);
    });
  }
}
for (const command of ALLOWED) {
  test(`allows ${JSON.stringify(command)}`, () => assert.equal(reason(command), null));
}
