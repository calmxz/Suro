// Refuses commands that agents get wrong in this repo, and names the right one. Claude Code runs it
// before each Bash and PowerShell command: see .claude/settings.json. It guards against mistakes,
// and not against a command that hides what it does.
import { readFileSync } from "node:fs";

const FORMAT_WEB = "This repo uses oxfmt. Run `npm run format` in web/.";
const LINT_WEB = "This repo uses oxlint. Run `npm run lint` in web/.";
const TYPES = "This repo uses ty. Run `uv run ty check .` in server/, or `uv run check.py --part quick`.";
const FORMAT_SERVER = "This repo uses Ruff. Run `uv run ruff format .` in server/.";
const OTHER_TOOLS = {
  prettier: FORMAT_WEB,
  biome: FORMAT_WEB,
  eslint: LINT_WEB,
  mypy: TYPES,
  pyright: TYPES,
  black: FORMAT_SERVER,
};
const WHOLE_COMMAND =
  "Make `uv run check.py` the whole command, with no pipe or redirect and nothing after it, so that its exit code is the result. Only `--part quick` can stand in a longer command.";

/** The command without the text of heredocs and quotes, which is data. */
function withoutData(command) {
  return command
    .replace(/<<-?\s*(['"]?)(\w+)\1([^\n]*)\n[\s\S]*?\n\s*\2(?=\n|$)/g, "$3")
    .replace(/'[^']*'|"(?:\\[\s\S]|[^"\\])*"/g, "DATA");
}

// The start of a command, with the words that can stand before the program.
const START = String.raw`(?:^|[;&|(\n])\s*(?:\w+=\S*\s+)*(?:timeout\s+\S+\s+)?`;
const FULL_CHECK = new RegExp(String.raw`${START}uv run (?:\./)?check\.py\b(?! --part quick\b)`);
const ALONE =
  /^\s*(?:(?:cd|Set-Location) \S+\s*(?:&&|;)\s*)?uv run (?:\.\/)?check\.py(?: --part [\w-]+)?\s*$/;
const OTHER_TOOL = new RegExp(
  String.raw`${START}(?:(?:npx|uvx|uv run)\s+(?:-\S+\s+)*)?(${Object.keys(OTHER_TOOLS).join("|")})(?=\s|$)`,
);

function refusal(command) {
  const text = withoutData(command);
  if (FULL_CHECK.test(text) && !ALONE.test(text)) return WHOLE_COMMAND;
  return OTHER_TOOLS[text.match(OTHER_TOOL)?.[1]];
}

const { tool_input: input } = JSON.parse(readFileSync(0, "utf8"));
const permissionDecisionReason = refusal(input?.command ?? "");
if (permissionDecisionReason) {
  const hookEventName = "PreToolUse";
  const permissionDecision = "deny";
  const hookSpecificOutput = { hookEventName, permissionDecision, permissionDecisionReason };
  console.log(JSON.stringify({ hookSpecificOutput }));
}
