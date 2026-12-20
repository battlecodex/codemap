// Optional offline browser check. The demo itself needs neither Node nor Chrome.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require(path.resolve(process.argv[2]));
const mermaid = path.resolve(process.argv[3]);
const file = name => path.resolve(__dirname, name);
const url = pathToFileURL(file("../P4.3/example/graph.html")).href;

async function verify() {
  const browser = await chromium.launch({channel: "chrome", headless: true,
    args: ["--disable-background-networking"]});
  try {
    console.log("Chrome", browser.version());
    const context = await browser.newContext({offline: true, viewport: {width: 1440, height: 900}});
    const errors = [];
    context.on("request", r => { if (r.url() !== url) errors.push(r.url()); });
    context.on("page", p => p.on("pageerror", e => errors.push(e.message)));
    const page = await context.newPage();
    page.setDefaultTimeout(5000);
    await page.goto(url);
    await page.waitForFunction(() => document.querySelector("#scale").textContent.includes("%"));
    const $ = selector => page.locator(selector);
    assert.equal(await $("#version").textContent(), "S001 → S003");
    assert.equal(await $(".node[data-change=added]").count(), 3);
    assert.equal(await $("#links path[data-change=added]").count(), 2);
    await $('.node[data-module="service/routes.py"]').click();
    await $("summary").filter({hasText: "events.py"}).first().click();
    assert.match(await $("details[open]").textContent(), /S003 · service\/routes.py · L12.*emit_audit/s);
    await page.mouse.move(5, 5);
    if (process.argv.includes("--capture")) {
      await page.screenshot({path: file("tickets.png"), animations: "disabled"});
    }
    for (const [side, count] of [[0, 5], [1, 8]]) {
      await $("#side" + side).click();
      assert.equal(await $(".node").count(), count);
    }
    await page.setViewportSize({width: 390, height: 844});
    await page.reload();
    await $(".row").first().waitFor();
    assert.equal(await $(".row").count(), 8);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    console.log("PASS comparison, evidence, snapshots and mobile list");
    const renderer = await context.newPage();
    await renderer.addScriptTag({path: mermaid});
    await renderer.evaluate(() => window.mermaid.initialize({startOnLoad: false, securityLevel: "strict"}));
    for (const [report, links] of [["../P4.1/example/S001.md", 3], ["S002.md", 4],
                                   ["../P4.1/example/S003.md", 5]]) {
      const md = fs.readFileSync(file(report), "utf8").replaceAll("\r\n", "\n");
      const charts = [...md.matchAll(/```mermaid\n([\s\S]*?)\n```/g)];
      assert.equal(charts.length, 2);
      for (const [i, [, source]] of charts.entries()) {
        const arrows = await renderer.evaluate(async text => {
          const {svg} = await window.mermaid.render("ticketDiagram", text);
          const doc = new DOMParser().parseFromString(svg, "image/svg+xml");
          if (doc.querySelector("parsererror") || !doc.querySelector("svg")) throw Error("invalid SVG");
          return doc.querySelectorAll("path.flowchart-link").length;
        }, source);
        assert.equal(arrows, i === 0 ? 0 : links);
      }
      console.log("PASS", path.basename(report), "system and modules", links, "arrows");
    }
    assert.deepEqual(errors, []);
  } finally {
    await browser.close();
  }
}

verify().catch(e => { console.error(e); process.exitCode = 1; });
