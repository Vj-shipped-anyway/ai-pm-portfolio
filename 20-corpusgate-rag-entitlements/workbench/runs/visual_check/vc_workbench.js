// Adapted from /mnt/project-files/tools/visual-check/visual_check.js: drives the workbench form (select identity,
// type a question, submit) and records the rendered result page at desktop and mobile sizes, with axe on desktop.
const fs = require('fs'); const path = require('path');
const { chromium } = require(process.env.PW);
const [base, out, mode] = process.argv.slice(2);
fs.mkdirSync(out, { recursive: true });
const axeSrc = fs.readFileSync(process.env.AXE, 'utf8');
const scenarios = JSON.parse(process.env.SCEN);
(async () => {
  const b = await chromium.launch({ executablePath: '/usr/bin/google-chrome' });
  const report = { base, mode, when: new Date().toISOString(), views: [] };
  for (const s of [{ id: 'home', user: null, q: null }, ...scenarios]) {
    for (const [label, w, h] of [['desktop', 1280, 900], ['mobile', 390, 844]]) {
      const ctx = await b.newContext({ viewport: { width: w, height: h }, bypassCSP: true });  // the page's strict CSP blocks injected axe; bypassed for the audit only
      const pg = await ctx.newPage();
      const errors = [];
      pg.on('pageerror', e => errors.push('pageerror: ' + e.message));
      pg.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
      const resp = await pg.goto(base, { waitUntil: 'networkidle' }).catch(e => { errors.push('goto: ' + e.message); return null; });
      let status = resp ? resp.status() : null;
      if (s.user) {
        await pg.selectOption('#user', s.user);
        await pg.fill('#q', s.q);
        const [r2] = await Promise.all([pg.waitForNavigation({ timeout: 300000 }), pg.click("form[action='/ask'] button")]);
        status = r2 ? r2.status() : status;
      }
      const facts = await pg.evaluate(() => ({ title: document.title, h1: document.querySelectorAll('h1').length,
        horizontalOverflow: document.documentElement.scrollWidth > window.innerWidth + 1,
        text: document.body.innerText.slice(0, 1500) }));
      const slug = `${mode}_${s.id}_${label}`;
      await pg.screenshot({ path: path.join(out, slug + '.png') });
      await pg.screenshot({ path: path.join(out, slug + '_full.png'), fullPage: true });
      let axe = null;
      if (label === 'desktop') {
        await pg.addScriptTag({ content: axeSrc });
        axe = await pg.evaluate(async () => (await axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21aa', 'best-practice'] }))
          .violations.map(v => ({ id: v.id, impact: v.impact, nodes: v.nodes.length, example: v.nodes[0].target.join(' ') })));
      }
      report.views.push({ scenario: s.id, viewport: label, status, errors, ...facts, axe, screenshot: slug + '.png' });
      await ctx.close();
      if (s.user && label === 'desktop' && mode === 'REAL_LOCAL') break;   // one real call per scenario
    }
  }
  await b.close();
  fs.writeFileSync(path.join(out, `report_${mode}.json`), JSON.stringify(report, null, 1));
  console.log(report.views.map(v => `${v.scenario} ${v.viewport} status=${v.status} h1=${v.h1} overflow=${v.horizontalOverflow} errors=${v.errors.length} axe=${(v.axe||[]).map(a=>a.id+':'+a.impact).join(',')}`).join('\n'));
})();
