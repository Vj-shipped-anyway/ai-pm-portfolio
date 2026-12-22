// Write the blind case file: every sealed loan with every figure, as Claude sees it on the page, no endings, places, dates or ids that link back.
const fs = require("fs"), path = require("path"), { register } = require("../../desk/casefile.js");
const past = JSON.parse(fs.readFileSync(path.join(__dirname, "../../desk/data/past.json")));
const sealed = past.filter(p => p.set === "sealed"), key = {};
const text = sealed.map((l, i) => {
  const id = "C" + String(i + 1).padStart(2, "0"); key[id] = l.id;
  return `## ${id}\nProperty: ${l.kind}. ${l.sites > 1 ? "Several properties." : "One property."}\n` + register(l, true).items.map(f => `- ${f.label}: ${f.text}`).join("\n");
}).join("\n\n");
const head = `# Loan files, endings hidden

Each file is a real US commercial property loan about a year before its full balance fell due. For each one, judge whether the
full debt was repaid on time (within about three months of the due date). "Not on time" includes extensions, late payment and losses.

Work from the figures only. Do not look anything up, and do not open any other file. Judge each loan on its own figures.

`;
fs.writeFileSync(process.argv[2], head + text + "\n");
fs.writeFileSync(process.argv[3], JSON.stringify(key));
console.log(sealed.length, "cases");
