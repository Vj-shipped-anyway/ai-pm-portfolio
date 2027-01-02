// Write the case files the models read: node make.cjs OUT_DIR BATCHES. Figures only; no ending, place, date, or id that links back.
const fs = require("fs"), crypto = require("crypto"), { register } = require("../../desk/casefile.js");
const [dir, n] = [process.argv[2], +process.argv[3]], all = JSON.parse(fs.readFileSync(dir + "/cases.json"));
const head = `# Loan files, endings hidden

Each file is a real US commercial property loan, seen between one and about three years before its full balance falls due (each file
says how many months). For each one, judge whether the full debt is repaid on time (within about three months of the due date).
"Not on time" includes extensions, late payment and losses.

Work from the figures only. Do not look anything up, and do not open any other file. Judge each loan on its own figures.

`;
for (let b = 0; b < n; b++) {
  const text = head + all.filter((_, i) => i % n === b).map(l => `## ${l.id}\nProperty: ${l.kind}. ${l.sites > 1 ? "Several properties." : "One property."}\n` +
    register(l, true).items.map(f => `- ${f.label}: ${f.text}`).join("\n")).join("\n\n") + "\n";
  fs.writeFileSync(`${dir}/batch${b + 1}.md`, text);
  console.log(`batch${b + 1}.md`, (text.match(/^## /gm) || []).length, "cases", crypto.createHash("sha256").update(text).digest("hex"));
}
