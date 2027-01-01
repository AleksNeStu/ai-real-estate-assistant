#!/usr/bin/env node
// Finds server calls to somebody else that may wait for ever (GP-RES-01). Node's fetch gives a silent server 300 seconds, Python's
// requests and smtplib give it for ever: one provider that hangs then holds every request of ours.
//
//   node scripts/ci/outbound-timeout-guard.mjs                 exit 0 = no new call without a limit, 1 = there is one
//   node scripts/ci/outbound-timeout-guard.mjs --update        writes the baseline; refused when it would grow
//
// Baseline: scripts/ci/outbound-timeout-baseline.json, file -> number of calls. It may only shrink.
// A call that must not have a limit says why on its line or the line above: `outbound-timeout: <reason>`.
// Not read: tests, scripts a person starts and can stop, browser code ("use client", public/, or a path that starts with "/"),
// generated and vendored files.
import { execFileSync } from "node:child_process";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const SKIP = /^(scripts|research|audit)\/|(^|\/)(node_modules|dist|build|vendor|public|e2e|tests?|__tests__|__mocks__|examples|fixtures|docs|templates|\.[^/]+)\/|\.(test|spec|d)\.[cm]?[jt]sx?$|(^|\/)(test_[^/]*|conftest)\.py$/;
const CODE = /\.([cm]?[jt]sx?|py)$/;
const WAIVED = /outbound-timeout:\s*\S.{7,}/;

/** The text between the bracket at `open` and its partner. Strings and comments are skipped, so a ")" inside one does not end the call. */
export function callArguments(source, open) {
  let depth = 0;
  for (let i = open; i < source.length; i++) {
    const c = source[i];
    if (c === '"' || c === "'" || c === "`") {
      for (i++; i < source.length && source[i] !== c; i++) if (source[i] === "\\") i++;
    } else if (c === "/" && source[i + 1] === "/") i = source.indexOf("\n", i) < 0 ? source.length : source.indexOf("\n", i);
    else if (c === "/" && source[i + 1] === "*") i = source.indexOf("*/", i) < 0 ? source.length : source.indexOf("*/", i) + 1;
    else if ("([{".includes(c)) depth++;
    else if (")]}".includes(c) && --depth === 0) return source.slice(open + 1, i);
  }
  return source.slice(open + 1);
}

const JS = [
  // `x.fetch(` is somebody's own method, `function fetch(` a definition.
  { call: /(?<![.\w$]|function\s)fetch\s*\(/g, limited: (args, source) => /\bsignal\b/.test(args) || (/,\s*[A-Za-z_$][\w$.]*\s*$/.test(args) && /\bsignal\b/.test(source)) || /^\s*["'`]\//.test(args) },
  { call: /\bnew\s+(?:OpenAI|Anthropic|S3Client|Polar|Stripe)\s*\(/g, limited: (args) => /timeout/i.test(args) },
];
const PY = [
  { call: /\brequests\.(?:get|post|put|patch|delete|head|request)\s*\(/g, limited: (args) => /\btimeout\s*=/.test(args) },
  { call: /\bsmtplib\.SMTP(?:_SSL)?\s*\(/g, limited: (args) => /\btimeout\s*=/.test(args) },
  { call: /\burllib\.request\.urlopen\s*\(/g, limited: (args) => /\btimeout\s*=/.test(args) },
  { call: /\b(?:Async)?(?:OpenAI|Anthropic)\(/g, limited: (args) => /\btimeout\s*=/.test(args) },
  { call: /\bhttpx\.\w+\s*\(/g, limited: (args) => !/\btimeout\s*=\s*None\b/.test(args) },
];

/** Line numbers of the calls without a limit. */
export function unlimited(file, source) {
  if (/^\s*(?:\/\*[\s\S]*?\*\/\s*|\/\/[^\n]*\n\s*)*["']use client["']/.test(source)) return [];
  const lines = source.split("\n");
  return (file.endsWith(".py") ? PY : JS)
    .flatMap(({ call, limited }) =>
      [...source.matchAll(call)].flatMap((m) => {
        const line = source.slice(0, m.index).split("\n").length;
        const text = lines[line - 1];
        const comment = /^\s*(\/\/|\*|\/\*|#)/.test(text);
        const waived = WAIVED.test(text) || WAIVED.test(lines[line - 2] ?? "");
        return comment || waived || limited(callArguments(source, m.index + m[0].length - 1), source) ? [] : [line];
      }),
    )
    .sort((a, b) => a - b);
}

export function compare(found, baseline) {
  const grown = Object.entries(found).filter(([file, lines]) => lines.length > (baseline[file] ?? 0));
  const shrunk = Object.entries(baseline).filter(([file, n]) => (found[file]?.length ?? 0) < n);
  return { grown, shrunk };
}

function main() {
  const root = execFileSync("git", ["rev-parse", "--show-toplevel"], { encoding: "utf8" }).trim();
  const files = execFileSync("git", ["ls-files", "-co", "--exclude-standard"], { cwd: root, encoding: "utf8", maxBuffer: 64e6 })
    .split("\n")
    .filter((f) => CODE.test(f) && !SKIP.test(f) && existsSync(path.join(root, f)));
  if (files.length === 0) return console.error("outbound-timeout-guard: not checked, no source file found"), 2;
  const found = Object.fromEntries(files.map((f) => [f, unlimited(f, readFileSync(path.join(root, f), "utf8"))]).filter(([, l]) => l.length));
  const file = path.join(path.dirname(fileURLToPath(import.meta.url)), "outbound-timeout-baseline.json");
  const first = !existsSync(file);
  const baseline = first ? {} : JSON.parse(readFileSync(file, "utf8"));
  const { grown, shrunk } = compare(found, baseline);
  if (process.argv.includes("--update") && (first || grown.length === 0)) {
    writeFileSync(file, `${JSON.stringify(Object.fromEntries(Object.entries(found).map(([f, l]) => [f, l.length])), null, 2)}\n`);
    return console.log(`outbound-timeout-guard: baseline written, ${Object.keys(found).length} file(s)`), 0;
  }
  for (const [f, lines] of grown) console.error(`${f}:${lines.join(",")}  a call without a limit (baseline ${baseline[f] ?? 0})`);
  if (grown.length) return console.error("Give it one: fetch(url, { signal: AbortSignal.timeout(10_000) }), or timeout=10 in Python."), 1;
  if (shrunk.length) return console.error(`Fewer than the baseline in ${shrunk.map(([f]) => f).join(", ")}: run it with --update so they stay gone.`), 1;
  console.log(`outbound-timeout-guard: ${files.length} files, no new call without a limit`);
  return 0;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) process.exit(main());
