// Optional test-only Playwright harness. The Python launcher creates all fixtures.
const {chromium} = require("playwright-core");
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const [origin, empty] = process.argv.slice(2);
const output = process.env.RUN || "evidence/wp04";
fs.mkdirSync(output, {recursive:true});

async function exercise(browser) {
    console.log("Chromium", browser.version());
    const context = await browser.newContext({viewport:{width:1440,height:980}, serviceWorkers:"block"});
    const errors = [], requests = new Set();
    await context.route("**/*", route => {
        const url = new URL(route.request().url());
        if (![origin, empty].includes(url.origin) || url.pathname.startsWith("/api/")) {
            errors.push("Unexpected request: " + url.href);
            return route.abort();
        }
        requests.add(url.pathname);
        return route.continue();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    page.on("pageerror", e => errors.push(e.message));
    page.on("console", msg => {
        if (["warning","error"].includes(msg.type())) {
            console.log(msg.type(), msg.text().slice(0,300));
            if (msg.type() === "error") errors.push(msg.text());
        }
    });
    const shot = name => page.screenshot({path:path.join(output, name+".png")});
    const rows = page.locator("#grid .tabulator-row");
    const links = rows.locator(".field-name a");
    const ready = () => page.locator("#rows-per-page").waitFor();
    const load = async (url=origin) => {await page.goto(url); await ready();};
    const header = field => page.locator('#grid .tabulator-col[tabulator-field="'+field+'"]');
    const changeSize = async size => {
        await page.selectOption("#rows-per-page", String(size));
        await page.locator("#position").getByText("Page 1 of").waitFor();
    };
    const viewport = async (width, height) => {
        await page.setViewportSize({width,height});
        await page.waitForTimeout(350);
    };
    const layout = async () => {
        const metrics = await page.evaluate(() => {
            const visible = selector => Array.from(document.querySelectorAll(selector)).filter(e=>e.offsetWidth);
            const clipped = visible(".tabulator-col-title,.tabulator-cell,.tabulator-responsive-collapse dd")
                .filter(e=>e.scrollWidth>e.clientWidth+2 || e.scrollHeight>e.clientHeight+2);
            return {width:innerWidth, overflow:document.documentElement.scrollWidth-innerWidth,
                columns:visible(".tabulator-col-title").map(e=>e.textContent),
                clipped:clipped.map(e=>e.textContent.slice(0,35)).slice(0,4)};
        });
        console.log(metrics);
        if (metrics.overflow || metrics.clipped.length) errors.push(metrics);
    };
    await load();
    await shot("active-desktop");
    await layout();
    assert.equal(await rows.count(),25);
    assert.equal(await page.locator("#position").textContent(),"Page 1 of 5");
    assert.equal(await page.locator(".count").textContent(),"103 of 103 documents");
    assert.deepEqual(await page.locator("#rows-per-page option").allTextContents(),["10","25","50","100"]);
    for (const size of [10,25,50,100]) {
        await changeSize(size);
        assert.equal(await rows.count(),size);
        const seen = new Set();
        const pages = Math.ceil(103/size);
        for (let n=1; n<=pages; n++) {
            assert.equal(await page.locator("#position").textContent(),"Page "+n+" of "+pages);
            for (const href of await links.evaluateAll(items=>items.map(a=>a.href))) {
                assert(!seen.has(href));
                seen.add(href);
            }
            if (n < pages) await page.click('[data-page="next"]');
        }
        assert.equal(seen.size,103);
    }
    await load(origin+"/?q=Literal");
    assert.equal(await rows.count(),1);
    assert((await rows.first().innerText()).includes("<img src=x onerror=alert(1)>"));
    assert.equal(await rows.locator("img").count(),0);
    await load();
    console.log("PASS all page sizes, counts, unique links and text escaping");
    await changeSize(10);
    await header("revision").click();
    await header("revision").click();
    assert.equal(await rows.first().locator(".field-revision").textContent(),"10");
    await header("name").press("Enter");
    assert((await links.first().textContent()).startsWith("Architecture"));
    const width = async () => (await header("name").boundingBox()).width;
    const old = await width();
    const handle = await page.locator(".tabulator-header .tabulator-col-resize-handle").first().boundingBox();
    console.log("resize handle", handle, await page.evaluate(h=>document.elementFromPoint(h.x+2,h.y+10)?.className,handle));
    await page.mouse.move(handle.x+2, handle.y+10);
    await page.mouse.down();
    await page.mouse.move(handle.x+45, handle.y+10,{steps:8});
    await page.mouse.up();
    const resized = await width();
    console.log("pointer resize",old,resized);
    if (resized < old+20) errors.push("Pointer resize failed");
    await header("name").press("Shift+ArrowLeft");
    console.log("keyboard resize",await width());
    assert.equal(await width(), resized-16);
    console.log("PASS numeric sort, keyboard sort and resize, pointer resize");
    await load();
    for (const [w,h] of [[1024,800],[768,960],[390,844],[320,780],[1440,980]]) {
        await viewport(w,h);
        await shot("active-"+w);
        await layout();
        if (w === 390) {
            await page.getByRole("button",{name:"Filters",exact:true}).click();
            assert(await page.locator("input[name=q]").isVisible());
            await shot("mobile-filters");
            await page.getByRole("button",{name:"Filters",exact:true}).click();
            await page.selectOption("#registry-sort","revision:desc");
            assert((await links.first().textContent()).startsWith("Data stewardship"));
            await page.selectOption("#registry-sort","name:asc");
        }
        const text = await rows.first().innerText();
        for (const part of ["Architecture and integration","Preserve document identity","Personal","DocumentManagementAndRetrievalInterfaces","Planning","2026-12-20"]) {
            if (!text.includes(part)) errors.push(part+" missing at "+w);
        }
    }
    const url = await links.first().getAttribute("href");
    await links.first().click();
    assert.equal(new URL(page.url()).pathname,url);
    for (const suffix of ["edit","relocate","revise","delete"]) assert(await page.locator('a[href="'+url+'/'+suffix+'"]').isVisible());
    for (const route of ["/register","/categories","/verify"]) assert(await page.locator('nav a[href="'+route+'"]').isVisible());
    await load();
    await page.fill('[name="q"]',"decision history");
    await page.selectOption('[name="association"]',{label:"Planning"});
    await page.selectOption('[name="category_id"]',{label:"Personal"});
    await page.selectOption('[name="location"]',{label:"Projects/Architecture"});
    await page.getByRole("button",{name:"Filter"}).click();
    await ready();
    assert.equal(await rows.count(),8);
    assert.equal(await page.locator(".count").textContent(),"8 of 103 documents");
    await header("registered").click();
    const dates = await rows.locator(".field-registered").allTextContents();
    assert.deepEqual(dates, [...dates].sort());
    await shot("filtered");
    await page.fill('[name="q"]',"no such document");
    await page.getByRole("button",{name:"Filter"}).click();
    await page.getByText("No matching documents").waitFor();
    await shot("no-matches");
    await viewport(390,844);
    assert(await page.locator("input[name=q]").isVisible());
    await viewport(1440,980);
    await page.goto(empty);
    await page.getByText("No documents registered").waitFor();
    await shot("empty");
    await page.goto(empty+"/trash");
    await page.getByText("Trash is empty.").waitFor();
    console.log("PASS long values, responsive layouts, document navigation, combined filters, empty states");
    await load(origin+"/trash");
    assert.equal(await rows.count(),12);
    await changeSize(10);
    await page.click('[data-page="next"]');
    assert.equal(await rows.count(),2);
    await page.click('[data-page="prev"]');
    await shot("trash-desktop");
    await layout();
    const deleted = await links.first().getAttribute("href");
    await viewport(390,844);
    await shot("trash-mobile");
    await layout();
    assert((await rows.first().innerText()).includes("Recoverable"));
    await links.first().click();
    await page.getByText("Revision history").waitFor();
    await viewport(1280,960);
    await shot("trash-review");
    await page.check('input[name="confirm"]');
    await page.getByRole("button",{name:"Restore document"}).click();
    await page.getByText("Document and all revisions restored.").waitFor();
    assert.equal(new URL(page.url()).pathname,deleted.replace("/trash/","/documents/"));
    await load(origin+"/trash");
    assert.equal(await rows.count(),11);
    await load();
    assert.equal(await page.locator(".count").textContent(),"104 of 104 documents");
    for (const asset of ["/registry.css","/registry.js","/tabulator/tabulator.min.js","/tabulator/tabulator.min.css"])
        assert(requests.has(asset),asset);
    console.log("PASS Trash inspection, original UUID restoration, local assets");
    const plain = await browser.newContext({javaScriptEnabled:false, viewport:{width:390,height:844}});
    const fallback = await plain.newPage();
    await fallback.goto(origin);
    assert(await fallback.locator("#fallback").isVisible());
    assert(await fallback.locator("input[name=q]").isVisible());
    assert.equal(await fallback.locator("#fallback tbody tr").count(),104);
    await plain.close();
    console.log("PASS HTML fallback with JavaScript disabled");
    assert.deepEqual(errors,[]);
    console.log("PASS no external or API requests, browser errors or CSP violations");
}

(async()=>{
    const browser = await chromium.launch({executablePath:process.env.CHROMIUM_PATH, args:["--disable-gpu"]});
    try {await exercise(browser);} finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
