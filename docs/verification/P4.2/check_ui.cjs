// Windows example: node check_ui.cjs <playwright-core directory> [--capture]
const {chromium} = require(require("node:path").resolve(process.argv[2]));
const path = require("node:path");
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const url = pathToFileURL(path.join(__dirname, "example", "graph.html")).href;

async function run() {
  const browser = await chromium.launch({channel:"chrome", headless:true, args:["--disable-background-networking"]});
  console.log("Chrome", browser.version());
  try {
    const context = await browser.newContext({offline:true, viewport:{width:1360,height:820}});
    const errors = [], requests = [];
    context.on("request", r => { if(r.url() !== url) requests.push(r.url()); });
    const page = await context.newPage();
    page.setDefaultTimeout(6000);
    page.on("pageerror", e=>errors.push(e.message));
    page.on("console", m=>{ if(m.type()==="error") errors.push(m.text()); });
    const $ = sel => page.locator(sel);
    const key = k => page.keyboard.press(k);
    const shot = async name => {
      if (process.argv.includes("--capture")) {
        await page.screenshot({path:path.join(__dirname, name+".png")});
      }
    };
    await page.goto(url);
    await page.waitForFunction(()=>document.querySelector("#scale").textContent.includes("%"));
    assert.equal(await page.evaluate(()=>navigator.onLine),false);
    assert.equal(await $(".node").count(),8);
    assert.equal(await $("#links > path").count(),5);
    assert.equal(await $("#version").textContent(),"S003");
    await shot("desktop");
    await $("summary").filter({hasText:"service/events.py"}).first().click();
    assert.match(await $("details[open]").first().textContent(),/L12.*emit_audit/s);
    await shot("evidence");
    await $("details[open] button").first().click();
    assert.equal(await $(".identity b").textContent(),"events.py");
    const zoom = () => $("#scale").textContent();
    const initial = await zoom();
    await $("#plus").click();
    assert.notEqual(await zoom(),initial);
    await key("0");
    assert.equal(await zoom(),initial);
    await $("#canvas").focus();
    const origin = await $("#world").getAttribute("style");
    await key("ArrowDown");
    assert.notEqual(await $("#world").getAttribute("style"),origin);
    await $("#fit").click();
    await page.mouse.move(42,245);
    await page.mouse.down();
    await page.mouse.move(110,265,{steps:5});
    await page.mouse.up();
    assert.notEqual(await $("#world").getAttribute("style"),origin);
    await $("#fit").click();
    await $(".chip.frontend").click();
    assert.equal(await $(".node").count(),2);
    assert.equal(await $("#links > path").count(),1);
    await key("/");
    assert.equal(await page.evaluate(()=>document.activeElement.id),"search");
    await page.keyboard.type("loadTickets");
    assert.equal(await $(".node").count(),1);
    await key("Enter");
    assert.equal(await page.evaluate(()=>document.activeElement.dataset.module),"web/client.ts");
    await key("Enter");
    assert.match(await $("#inspector").textContent(),/loadTickets/);
    await key("e");
    assert.equal(await page.evaluate(()=>document.activeElement.tagName),"ASIDE");
    await key("Escape");
    await $("#search").fill("no-results");
    assert.ok(await $("#empty").isVisible());
    await $("#clear").click();
    await $("#listMode").click();
    assert.equal(await $(".row").count(),8);
    await $(".row.worker").click();
    assert.match(await $("#inspector").textContent(),/worker\/audit\.py/);
    await key("l");
    assert.equal(await $(".node[aria-pressed=true]").getAttribute("data-module"),"worker/audit.py");
    await $("#help").click();
    const shortcuts = page.getByRole("dialog", {name:"Keyboard shortcuts"});
    assert.ok(await shortcuts.isVisible());
    await key("Escape");
    assert.equal(await shortcuts.isVisible(),false);
    await page.setViewportSize({width:390,height:844});
    await page.reload();
    await $(".row").first().waitFor();
    assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
    await shot("mobile");
    await $(".row.frontend").first().click();
    assert.match(await $(".identity small").textContent(),/^web\//);
    await $("#mapMode").click();
    assert.equal(await $(".node").count(),8);
    assert.deepEqual(errors,[]);
    assert.deepEqual(requests,[]);
    console.log("PASS graph, evidence, keyboard, zoom, pan, layers, symbols, list, mobile, no external requests");
  } finally { await browser.close(); }
}
run().catch(e=>{console.error(e);process.exitCode=1;});
