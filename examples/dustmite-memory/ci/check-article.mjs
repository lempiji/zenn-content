// Static source synchronization for the article under development.
// This does not run DMD, DustMite, or verify historical output snippets.
// Article contract: executable named fences must be standalone, column-zero blocks.
// Do not nest them inside quotes or lists; this is not a general Markdown parser.
// When adding a complete named executable block, explicitly map its fixture here.
import { readFileSync } from "node:fs";
import { resolve, dirname } from "node:path";
import { fileURLToPath } from "node:url";

const manifest = {
  "d:work/main.d": "basic/work/main.d",
  "sh:check.sh": "basic/check.sh",
  "d:work/workload.d": "work/workload.d",
  "d:driver.d": "driver.d",
  "python:oracle.py": "oracle.py",
  "d:application-example/work/app.d": "application-example/work/app.d",
  "d:application-example/work/config.d": "application-example/work/config.d",
  "d:application-example/work/input.d": "application-example/work/input.d",
  "d:application-example/work/reports.d": "application-example/work/reports.d",
  "d:application-example/work/output.d": "application-example/work/output.d",
  "d:application-example/reduced/app.d": "application-example/reduced/app.d"
};

function verifyArticle(article, fixtures, manifest) {
  const normalize = s => s.replace(/\r\n/g, "\n");
  const lines = normalize(article).split("\n");
  const found = new Set();
  const improvementDiffs = [];
  let open = null;
  let body = [];
  for (const line of lines) {
    if (!open) {
      const match = line.match(/^ {0,3}(`{3,}|~{3,})([^\n]*)$/);
      if (match) {
        open = { delimiter: match[1], label: match[2].trim() };
        body = [];
      }
      continue;
    }
    // Article-specific lint: same-kind, same-or-longer fence with a suffix is ambiguous here.
    const fenceLike = line.match(/^ {0,3}(`{3,}|~{3,})(.*)$/);
    if (fenceLike && fenceLike[1][0] === open.delimiter[0] &&
        fenceLike[1].length >= open.delimiter.length && /[^ \t]/.test(fenceLike[2]))
      throw new Error(`ambiguous fence inside ${open.label}: ${line}`);
    const close = line.match(/^ {0,3}(`{3,}|~{3,})[ \t]*$/);
    if (!close || close[1][0] !== open.delimiter[0] || close[1].length < open.delimiter.length) {
      body.push(line);
      continue;
    }
    const label = open.label;
    if (Object.hasOwn(manifest, label)) {
      if (found.has(label)) throw new Error(`duplicate source fence: ${label}`);
      const path = manifest[label];
      if (!Object.hasOwn(fixtures, path)) throw new Error(`missing fixture: ${path}`);
      if (body.join("\n") + "\n" !== normalize(fixtures[path])) throw new Error(`source differs: ${label} (${path})`);
      found.add(label);
    } else if (/^(?:d|sh|bash|python|py):/.test(label)) {
      throw new Error(`unregistered named executable fence: ${label}`);
    } else if (label === "diff" && body.length === 2 && body[0].startsWith("-") && body[1].startsWith("+")) {
      improvementDiffs.push(body);
    }
    open = null;
  }
  if (open) throw new Error(`unclosed fence: ${open.label}`);
  for (const label of Object.keys(manifest)) {
    if (!found.has(label)) throw new Error(`missing source fence: ${label}`);
  }
  if (found.size === 0) throw new Error("no executable source verified");
  // Article-specific contract: exactly one two-line replacement diff.
  // The historical reduction diff is not an executable fixture.
  if (improvementDiffs.length !== 1) throw new Error("expected exactly one single-line improvement diff");
  const originalPath = "application-example/work/reports.d";
  const improvedPath = "application-example/improved/reports.d";
  if (!Object.hasOwn(fixtures, originalPath) || !Object.hasOwn(fixtures, improvedPath))
    throw new Error("missing improvement fixture");
  const [removed, added] = improvementDiffs[0];
  const from = removed.slice(1), to = added.slice(1);
  const rows = normalize(fixtures[originalPath]).split("\n");
  if (from === to || rows.filter(x => x === from).length !== 1 ||
      rows.map(x => x === from ? to : x).join("\n") !== normalize(fixtures[improvedPath]))
    throw new Error("improvement diff differs from fixtures");
  return [...found];
}

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const articlePath = process.argv[2] ?? resolve(root, "article.md");
const fixtures = Object.fromEntries([...Object.values(manifest), "application-example/improved/reports.d"].map(path =>
  [path, readFileSync(resolve(root, path), "utf8")]));
const found = verifyArticle(readFileSync(articlePath, "utf8"), fixtures, manifest);
console.log("Static source synchronization passed: " + found.join(", ") + "; improvement diff");
