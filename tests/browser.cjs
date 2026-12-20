// Run from the project root with a local server, Chrome and Playwright WebKit.
const {chromium, webkit} = require("playwright");
const assert = require("node:assert/strict");
const {pathToFileURL} = require("node:url");
const origin = "http://127.0.0.1:" + Number(process.env.PORT || 8712);
const staff = "http://127.0.0.1:" + Number(process.env.STAFF_PORT || 8720);
async function check(engine) {
  const chrome = engine === chromium;
  const browser = await engine.launch(chrome ? {channel:"chrome", args:["--disable-background-networking"]} : {});
  try {
    const p = await browser.newPage({viewport:{width:1250,height:820}});
    p.setDefaultTimeout(60000);
    await p.route(/^https?:/, r => [origin,staff].includes(new URL(r.request().url()).origin) ? r.continue() : r.abort());
    const errors = [];
    p.on("pageerror", e => errors.push(e.message));
    const select = code => p.click('#catalog button[value="'+code+'"]');
    async function ask(message) {
      await p.fill("#q", message);
      const response = p.waitForResponse(r => r.url() === origin+"/api/chat");
      await p.press("#q","Enter");
      await p.waitForSelector("#q:enabled");
      const json = await (await response).json();
      assert.deepEqual(Object.keys(json).sort(), json.offer === true ? ["answer","code","offer"] : ["answer","code"]);
      return p.locator("#history article p").last().innerText();
    }
    await p.goto(origin+"/#customer");
    await p.waitForSelector("#catalog button");
    assert.equal(await p.locator("#catalog button").count(),10);
    await select("3101");
    assert.match(await ask("Parayı gönderdim, hesabınızda mı?"),/alındı/);
    assert.match(await ask("İadem ne durumda?"),/bekliyor/);
    assert.equal(await p.locator("details,pre,nav,#lab,#desk,#history button").count(),0);
    assert.doesNotMatch(await p.innerText("body"),/Semantik|Qwen|belge|prompt|DEMO-|kurgu|ajan testi|Kaydı incele|RET-|REF-/i);
    assert.match(await ask("1002 TL ödedim, siparişim nerede?"),/teslim/);
    assert.match(await p.innerText("#chat-title"),/3101/);
    const delivery = await ask("İade istemiyorum, kargom nerede?");
    assert.match(delivery,/teslim/);
    assert.doesNotMatch(delivery,/iade|varış saati/i);
    const duplicate = await ask("Kartımdan iki kez para çekildi. Fazla ödeme aldınız mı?");
    assert.match(duplicate,/karşılaştır/);
    assert.doesNotMatch(duplicate,/alındı|geri ödendi|iletildi|PAY-02/);
    assert.equal(await p.locator("#history .offer button").count(),1);
    await p.click("#reset");
    assert.match(await ask("Ürünü kaç gün içinde iade edebilirim?"),/Teslim.*14 gün/);
    assert.equal(await p.locator("#catalog [aria-pressed=true]").count(),0);
    await select("3106");
    assert.doesNotMatch(await p.innerText("#history"),/bekliyor/);
    assert.match(await ask("İadem ne durumda?"),/uyuşmuyor/);
    await p.click("#reset");
    assert.equal(await p.locator("#history article:not(.welcome)").count(),0);
    assert.match(await ask("9999 kargom nerede?"),/kod/);
    await p.setViewportSize({width:390,height:844});
    await select("3101");
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth <= innerWidth && document.querySelector('#suggestions').scrollWidth <= document.querySelector('#suggestions').clientWidth));
    // Confirm the offer is opt-in, then reply from a separate staff tab.
    const agent = await browser.newPage({viewport:{width:1300,height:850}});
    agent.on("pageerror", e => errors.push(e.message));
    await agent.goto(staff+"/#desk");
    await agent.waitForSelector("#live-requests");
    const question = "Mağazanız pazar günü açık mı?";
    const text = await ask(question);
    assert.match(text,/yetkili/);
    assert.doesNotMatch(text,/teslim|ödeme/);
    const support = agent.locator("#live-requests form").filter({hasText:question});
    assert.equal(await support.count(),0);
    await p.click("#history .offer button");
    await support.waitFor({timeout:9000});
    assert.match(await support.innerText(),/#3101/);
    if (process.env.REVIEW_DIR) {
      await agent.screenshot({path:process.env.REVIEW_DIR+"/desk-"+engine.name()+".png"});
      await p.screenshot({path:process.env.REVIEW_DIR+"/shop-"+engine.name()+".png"});
    }
    const manual = "Hangi şubemizin çalışma saatlerini öğrenmek istiyorsunuz?";
    await support.locator("textarea").fill(manual);
    await support.locator("button").click();
    await p.getByText(manual).waitFor({timeout:8000});
    assert.match(await p.innerText("#history"),/Destek görevlisi/);
    await p.click("#reset");
    assert.match(await ask("Bir yetkiliyle görüşebilir miyim?"),/yetkili/);
    await p.click("#history .offer button");
    await p.getByText("Talebi kapat").waitFor();
    await select("3102");
    assert.equal(await p.locator("#history .offer").count(),0);
    await agent.close();
    await select("3101");
    await p.route("**/api/chat", async r=>{
      await new Promise(resolve=>setTimeout(resolve,450));
      await r.fulfill({json:{code:"3101",answer:"Önceki yanıt"}});
    });
    await p.fill("#q","İadem nerede?");
    await p.click("#send");
    await p.waitForSelector(".waiting");
    await select("3102");
    await p.waitForTimeout(550);
    assert.doesNotMatch(await p.innerText("#history"),/Önceki yanıt/);
    assert.match(await p.innerText("#chat-title"),/3102/);
    await p.setViewportSize({width:1250,height:820});
    await p.goto(staff+"/#demo");
    await p.waitForSelector("#scenario");
    await p.selectOption("#scenario","P01");
    await p.selectOption("#mode","rehearsal");
    await p.click("#submit");
    await p.waitForSelector("#result .answer");
    await p.selectOption("#scenario","P06");
    assert.equal(await p.locator("#result .answer").count(),0);
    await p.click("#search-link");
    await p.click("#find");
    await p.waitForSelector("#matches section");
    assert.match(await p.locator("#matches section").first().innerText(),/RET-04/);
    await p.fill("#query","Yeni soru");
    assert.equal(await p.locator("#matches section").count(),0);
    await p.goto(pathToFileURL("demo/Kayitli_Demo.html").href);
    await p.waitForSelector("#ticket h2");
    await p.click('nav a[href="#demo"]');
    await p.click("#prova");
    await p.waitForSelector("#sample-prompt");
    assert.match(await p.innerText("#sample-prompt"),/RET-02/);
    assert.match(await p.innerText("#sample-prompt"),/semantic/);
    await p.keyboard.press("Escape");
    for (const id of ["P01","P02","P03","P04","P05","P06"]) {
      await p.selectOption("#scenario",id);
      for (const mode of ["rehearsal","recorded"]) {
        await p.selectOption("#mode",mode);
        for (const version of mode === "recorded" ? ["memory_on","memory_off","single_agent"] : [null]) {
          if (version) await p.selectOption("#variant",version);
          await p.click("#submit");
          await p.waitForSelector("#result .answer",{timeout:4000});
          assert.ok((await p.innerText("#result .kicker")).includes("DEMO-310"+id.slice(-1)));
        }
      }
    }
    assert.deepEqual(errors,[]);
    console.log(engine.name(), "OK");
  } finally {await browser.close()}
}
(async()=>{for(const engine of [chromium,webkit]) await check(engine)})()
.catch(error=>{console.error(error);process.exitCode=1});
