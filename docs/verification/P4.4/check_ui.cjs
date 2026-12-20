// Run build_cases.py first. No server or real project is used.
const path=require("node:path");
const assert=require("node:assert/strict");
const {pathToFileURL}=require("node:url");
const {chromium}=require(path.resolve(process.argv[2]));
const root=path.resolve(__dirname,"../../..");
const file=name=>pathToFileURL(path.join(root,".p44-probe","cases",name+".html")).href;

async function run() {
  const browser=await chromium.launch({channel:"chrome",headless:true,args:["--disable-background-networking"]});
  try {
    console.log("Chrome",browser.version());
    const context=await browser.newContext({offline:true,viewport:{width:1360,height:820}});
    const p=await context.newPage();
    p.setDefaultTimeout(5000);
    let expected;
    const errors=[];
    context.on("request",r=>{if(r.url()!==expected || !r.isNavigationRequest()) errors.push(r.url());});
    context.on("page",()=>errors.push("popup"));
    p.on("pageerror",e=>errors.push(e.message));
    p.on("console",m=>{if(m.type()==="error") errors.push(m.text());});
    p.on("dialog",async d=>{errors.push("dialog"); await d.dismiss();});
    p.on("websocket",()=>errors.push("socket"));
    const $=s=>p.locator(s);
    const text=s=>$(s).textContent();
    const press=k=>p.keyboard.press(k);
    const click=s=>$(s).click();
    const search=q=>$("#search").fill(q);
    const focus=async name=>click('[data-module="'+name+'"]');
    const shot=async name=>{
      if(process.argv.includes("--capture")) await p.screenshot({path:path.join(__dirname,name+".png")});
    };
    const paths=async sel=>$(sel).evaluateAll(nodes=>nodes.map(n=>n.dataset.module).sort());
    const getLinks=()=>$("#links > path title").allTextContents();
    const open=async name=>{
      expected=file(name);
      await p.goto(expected);
      await p.waitForFunction(()=>document.getElementById("count").textContent);
      await p.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));
      assert.equal(await p.evaluate(()=>navigator.onLine),false);
      assert.equal(await $("a[href],img,iframe,object,script[src],link[href]").count(),0);
      assert.doesNotMatch(await text("body"),/PRIVATE_SENTINEL/);
      assert.deepEqual(errors,[]);
    };
    const prove=async (version,location,call)=>{
      assert.equal(await text("#proofVersion"),version);
      const detail=$("details[open]");
      await detail.locator(".proof").first().waitFor();
      const evidence=await detail.locator(".proof").allTextContents();
      assert.ok(evidence.some(t=>t.includes(location) && t.includes(call)),evidence.join("\n"));
      for(const title of await detail.locator(".proof").evaluateAll(ns=>ns.map(n=>n.title))) {
        assert.ok(title.startsWith(version+" · SHA-256 "));
      }
    };
    const compareList=async ()=>{
      const graph=await paths(".node");
      await click("#listMode");
      assert.deepEqual(await paths(".row"),graph);
      await click("#mapMode");
    };
    for (const mode of ["single","pair"]) {
      const pair=mode==="pair";
      await open("empty-"+mode);
      assert.equal(await $(".node,#links > path,.proof").count(),0);
      assert.equal(await text("#message"),"No modules in this snapshot");
      assert.ok(await $("#zoom").isHidden());
      await compareList();
      if(pair){
        await click("#side0");
        await click("#side1");
        await click("#compare");
        await click("#swap");
        await click("#fileChanges");
        assert.match(await text("#fileRows"),/No changes/);
        await press("Escape");
        await shot("empty");
      }
      console.log("PASS empty",mode);

      await open("history-"+mode);
      assert.equal(await $(".node").count(),pair?5:3);
      assert.equal((await getLinks()).length,pair?2:1);
      await compareList();
      await search("prior");
      assert.deepEqual(await paths(".node"),["app.py"]);
      await prove("S001","app.py · L2","prior");
      await click("#listMode");
      await prove("S001","app.py · L2","prior");
      await click("#mapMode");
      await press("Escape");
      assert.equal(await text("#proofVersion"),"S001");
      await $("summary").filter({hasText:"old.py"}).first().click();
      await prove("S001","app.py · L2","moved (call site)");
      await click("details[open] button");
      assert.equal(await text(".identity small"),"old.py");
      assert.equal(await text("#proofVersion"),"S001");
      await focus("gone.py");
      assert.equal(await text("#proofVersion"),"S001");
      await $("summary").filter({hasText:"retired"}).first().click();
      await prove("S001","gone.py · L2","retired");
      if(pair){
        await shot("deleted");
        await click("#fileChanges");
        assert.match(await text("#fileRows"),/Inferred renameold.py → new.py/);
        await click("#closeFiles");
        await click("#side0");
        assert.deepEqual(await paths(".node"),["app.py","gone.py","old.py"]);
        assert.match((await getLinks())[0],/^app.py → old.py/);
        await click("#side1");
        assert.deepEqual(await paths(".node"),["app.py","fresh.py","new.py"]);
        assert.match((await getLinks())[0],/^app.py → new.py/);
        await click("#compare");
        await search("current");
        await prove("S002","app.py · L5","current");
        await search("prior");
        await prove("S001","app.py · L2","prior");
        await shot("historical");
        await search("");
        await focus("app.py");
        await click(".proofPicker button:first-child");
        await click("#listMode");
        assert.equal(await text("#proofVersion"),"S001");
        await click("#mapMode");
        assert.equal(await text("#proofVersion"),"S001");
        await click(".proofPicker button:last-child");
        await $("summary").filter({hasText:"new.py"}).first().click();
        await prove("S002","app.py · L5","moved (call site)");
        await click("#swap");
        await click("#fileChanges");
        assert.match(await text("#fileRows"),/new.py → old.py/);
        await press("Escape");
      }
      console.log("PASS historical lines, moved and deleted files",mode);

      await open("labels-"+mode);
      await search("blocked.png");
      assert.equal(await $(".node").count(),1);
      assert.match(await text(".identity small"),/<\/script><img src='blocked.png'>/);
      assert.equal(await $("img,iframe,a[href],script[src]").count(),0);
      assert.equal(await $("script").count(),2);
      assert.ok(await $(".identity small").evaluate(n=>n.scrollWidth<=n.clientWidth+1));
      if(pair){
        await shot("labels");
        await click("#fileChanges");
        assert.match(await text("#fileRows"),/blocked.png/);
        assert.equal(await $("#fileRows img,#fileRows a").count(),0);
        await press("Escape");
      }
      await compareList();
      await p.setViewportSize({width:390,height:844});
      await click("#listMode");
      assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      assert.equal(await $("img,a[href]").count(),0);
      await p.setViewportSize({width:1360,height:820});
      console.log("PASS inert labels, desktop and mobile",mode);

      await open("dense-"+mode);
      const count=pair?97:96;
      assert.equal(await modulesCount(),7);
      assert.ok(parseInt(await text("#scale"))>=80);
      const center=await $(".node[aria-pressed=true]").getAttribute("data-module");
      const visited=new Set();
      if(pair) await shot("dense");
      for(let i=0; i<10; i++){
        const neighbors=await paths(".node");
        const links=await getLinks();
        assert.equal(links.length,neighbors.length-1);
        assert.ok(neighbors.length<=7);
        assert.ok(await $(".node").evaluateAll(ns=>{
          const boxes=ns.map(n=>n.getBoundingClientRect());
          return boxes.every((a,i)=>boxes.slice(i+1).every(b=>a.right<=b.left||a.left>=b.right||
            a.bottom<=b.top||a.top>=b.bottom));
        }));
        for(const name of neighbors.filter(n=>n!==center)) {
          assert.ok(!visited.has(name));
          visited.add(name);
          assert.ok(links.some(l=>l.startsWith(center+" → "+name+" ·")||l.startsWith(name+" → "+center+" ·")));
        }
        if(await $("#next").isDisabled()) break;
        await click("#next");
      }
      const evidence=await $("#inspector summary").evaluateAll(ns=>ns.map(n=>n.firstChild.nodeValue)
        .filter(n=>n.endsWith(".py")));
      // The selected evidence side is one snapshot. Check the union against both graphs separately.
      assert.ok(evidence.every(n=>visited.has(n)));
      const expectedNeighbors=await p.evaluate(center=>{
        const doc=JSON.parse(document.getElementById("snapshot").textContent);
        const result=new Set();
        for(const {graph} of doc.versions || [doc]){
          const names=new Map(graph.nodes.map(n=>[n.id,n.module]));
          for(const edge of graph.edges) {
            const a=names.get(edge.source), b=names.get(edge.target);
            if (a!==b && (a===center || b===center)) result.add(a===center?b:a);
          }
        }
        return [...result].sort();
      },center);
      assert.deepEqual([...visited].sort(),expectedNeighbors);
      await click("#previous");
      await click("#densityMode");
      assert.equal(await modulesCount(),80);
      assert.match(await text("#count"),/80 of 9[67]/);
      await click("#densityMode");
      const another=(await paths(".node")).find(n=>n!==center);
      await focus(another);
      assert.equal(await $(".node[aria-pressed=true]").getAttribute("data-module"),another);
      await click("#listMode");
      assert.equal(await $(".row").count(),count);
      const last="m"+(count-1)+".py";
      await focus(last);
      await click("#mapMode");
      assert.equal(await $(".node[aria-pressed=true]").getAttribute("data-module"),last);
      await search("run_"+(count-1));
      assert.deepEqual(await paths(".node"),[last]);
      assert.match(await text(".identity small"),new RegExp("^m"+(count-1)));
      assert.equal(await $("#proofVersion").textContent(),pair?"S002":"S001");
      console.log("PASS dense",mode,count,"modules,",visited.size,"distinct neighbors of",center);
      assert.deepEqual(errors,[]);
    }
    expected=pathToFileURL(path.join(root,"docs/verification/P4.3/example/graph.html")).href;
    await p.goto(expected);
    await click("#side0");
    assert.equal(await modulesCount(),5);
    assert.ok(!(await paths(".node")).includes("service/events.py"));
    await click("#side1");
    assert.equal(await modulesCount(),8);
    await search("emit_audit");
    assert.deepEqual(await paths(".node"),["service/events.py"]);
    await prove("S003","service/events.py · L2","emit_audit");
    await shot("new-module");
    assert.deepEqual(errors,[]);
    console.log("PASS eight offline reports and S001 → S003, zero external requests, zero page errors");
    async function modulesCount(){return $(".node").count();}
  } finally {await browser.close();}
}
run().catch(e=>{console.error(e);process.exitCode=1;});
