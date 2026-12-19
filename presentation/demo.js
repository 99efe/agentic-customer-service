"use strict";

const field = (id) => document.getElementById(id);
const form = field("form");
const scenario = field("scenario");
const mode = field("mode");
const question = field("question");
const variant = field("variant");
const names = {
  single_agent: "Tek ajan",
  memory_off: "Çok ajan · Bellek kapalı",
  memory_on: "Çok ajan · Bellek açık",
};
const role = {
  coordinator_plan: "Koordinatör · Görev planı",
  orders: "Sipariş uzmanı",
  knowledge: "Politika uzmanı",
  coordinator_draft: "Koordinatör · Yanıt taslağı",
  reviewer: "Denetçi",
};
const toolNames = {
  get_order: "MCP → Sipariş API’sinden kurgu kaydı okudu",
  search_policy: "MCP → RAG ile ilgili politika metinlerini aradı",
  draft_handoff: "MCP → Görevli için devir taslağı hazırladı",
};
const orderText = {
  pending: "Ödeme bekliyor", succeeded: "Ödeme tamamlanmış",
  failed: "Ödeme başarısız", not_started: "Ödeme başlamamış",
};
let demo;

function escape(value) {
  return String(value ?? "").replace(/[&<>"']/g, (character) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[character]);
}

const number = (value) => new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 2 }).format(value);

async function request(path, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), path === "/api/run" ? 180000 : path === "/api/chat" ? 30000 : 8000);
  try {
    const response = await fetch(path, { ...options, signal: controller.signal });
    const result = await response.json();
    if (!response.ok) throw Object.assign(new Error(result.error || "Sonuç alınamadı."), { events: result.events });
    return result;
  } catch (error) {
    if (controller.signal.aborted) throw new Error("Bekleme süresi doldu. Kayıtlı bir deneme seçebilirsiniz.");
    if (error instanceof TypeError || error instanceof SyntaxError)
      throw new Error("Demo sunucusuna ulaşılamadı. Baslat.command veya demo/Kayitli_Demo.html dosyasını açın.");
    throw error;
  } finally {
    clearTimeout(timer);
  }
}

function setStatus(message, error = false) {
  field("status").textContent = message;
  field("status").classList.toggle("error", error);
}

function setCase() {
  const selected = demo.cases.find((item) => item.id === scenario.value);
  question.value = selected.question;
  const record = selected.order.return_case;
  const payment = record.payment;
  const chips = [selected.order.order_id, orderText[payment.status] ?? "Ödeme durumu eksik"];
  if (payment.reference) chips.push(payment.reference);
  if (record.inspection !== "passed") chips.push("Ürün incelemede");
  field("order").innerHTML = chips.map((label) => `<span>${escape(label)}</span>`).join("");
}

function setMode() {
  const live = mode.value === "local";
  field("archive-settings").hidden = mode.value !== "recorded";
  field("memory-settings").hidden = !live;
  question.readOnly = !live;
  if (!live) question.value = demo.cases.find(item => item.id === scenario.value).question;
  field("submit").innerHTML = (live ? "Yerel ajanları çalıştır" : "Kayıtlı sonucu aç") + " <span aria-hidden='true'>→</span>";
  setStatus(live ? "Kurgu verilerle çalışır. İade durumu hemen kontrol edilir. Ajan analizi daha uzun sürebilir." :
    mode.value === "rehearsal" ? "Qwen3 8B · Bellek açık. Seçili senaryonun yerel kaydını açabilirsiniz." :
    "Üç sürümün eski deney kayıtları. Eksik ve çelişkili kayıt açıklamaları bu deneyden sonra ayrıldı.");
}

function timeline(result) {
  const steps = [];
  for (const step of result.trace) {
    if (step.operation === "model_decision" && step.role === "coordinator_plan") {
      const tasks = step.result.tasks.map((task) => `${role[task.agent]} — ${task.instruction}`);
      steps.push(["Koordinatör · LLM görev planı", [step.result.reason, ...tasks].filter(Boolean).join(" ")]);
    } else if (step.operation === "tools/call") {
      steps.push([role[step.role] ?? step.role, toolNames[step.tool] ?? step.tool]);
    } else if (step.operation === "model_decision" && step.role === "coordinator_draft") {
      steps.push(["Koordinatör · Yanıt taslağı", step.result.handoff_required ?
        "Taslak görevli incelemesi önerdi." : "Taslak doğrudan yanıt önerdi."]);
    } else if (step.operation === "model_decision" && step.role === "reviewer") {
      const detail = step.result.approved ? "Yanıtı getirilen kaynaklara göre onayladı." : step.result.issue;
      steps.push(["Denetçi · LLM kontrolü", detail]);
    } else if (step.operation === "search_unavailable") {
      steps.push(["Semantik arama kullanılamıyor", "Belge alınamadı. Yerel embedding modelini ve vektör dizinini kontrol edin."]);
    } else if (step.operation === "return_rule") {
      const review = result.trace.find(s => s.role === "reviewer" && s.operation === "model_decision")?.result;
      let reason = "Akış taslak adımından önce durdu.";
      if (review) {
        if (step.bad_source) reason = "Metinde doğrulanmayan bir belge numarası vardı.";
        else if (step.decision === "refund_payment_review") reason = "Ödeme başarısız. Kayıttaki başarısızlık ve inceleme gereği birlikte bildirildi.";
        else if (!review.approved) reason = "Denetçi taslağı reddetti.";
        else if (review.handoff_required !== result.handoff) reason = "Denetçinin devir kararı ödeme kaydıyla uyuşmadı.";
        else if (!review.source_ids?.includes("ORDER:" + result.order_id)) reason = "Denetçinin kaynaklarında sipariş kimliği yoktu.";
        else if (step.verified_text) reason = "Ödeme durumu için doğrulanmış standart açıklama kullanıldı.";
        else reason = "Son kontrol ödeme teyidi için ek kanıt gerektirdi.";
      }
      steps.push(["İade iş kuralı", reason + " Son yanıtı Python kayıt kontrolü verdi."]);
    }
  }
  if (!steps.length) {
    steps.push(["Tek ajan", result.model_calls ?
      "Yerel sipariş ve politika kanıtları tek model çağrısına verildi." :
      "Kayıt kontrolü yanıt üretilmeden önce çalıştı."]);
  } else if (!result.sources.length && result.handoff) {
    steps.push(["Kayıt kontrolü", "Kanıt doğrulanamadığı için yanıt üretimi durdu."]);
  }
  return `<ol class="timeline">${steps.map(([label, detail]) =>
    `<li><strong>${escape(label)}</strong>${escape(detail)}</li>`).join("")}</ol>`;
}

function sourceList(result) {
  if (!result.sources.length) return "<p>Bu çalışmada kaynak doğrulama tamamlanamadı.</p>";
  return result.sources.map((source) => {
    const detail = source.value.text ?? JSON.stringify(source.value, null, 2);
    const title = (source.value.title ?? "Sipariş API kaydı") + (source.value.retrieval === "semantic"
      ? " · Semantik arama · kosinüs " + number(source.value.cosine)
      : source.value.match_score ? " · Arşivdeki kelime puanı " + source.value.match_score : "");
    return `<details><summary>${escape(source.id)} · ${escape(title)}${source.cited ? " · yanıtta kullanıldı" : ""}</summary>
      <pre>${escape(detail)}</pre></details>`;
  }).join("");
}

function memoryNote(result) {
  if (result.memory.length) return result.memory.map((example) =>
    `<p><strong>${escape(example.id)}</strong> · Yanıt üslubu için getirilen onaylı örnek.</p><p>${escape(example.answer)}</p>`).join("");
  if (result.memory_checked) return "<p>Bu vakada koşulları ve kaynak sürümü eşleşen onaylı örnek bulunamadı.</p>";
  return result.mode === "memory_on" ? "<p>Çalışma bellek adımından önce durdu.</p>" : "<p>Bu çalışmada örnek belleği kapalıydı.</p>";
}

function draftPanel(result, id = "prompt") {
  if (!result.draft_prompt) return result.draft_prompt === null ?
    "<p>Akış taslak aşamasından önce durdu. Taslak promptu oluşmadı.</p>" : "";
  const data = JSON.parse(result.draft_prompt.user);
  if (data.order_id !== result.order_id || data.question !== result.question)
    return "<p>Prompt bilgisi bu kayıtla eşleşmediği için gösterilmedi.</p>";
  const query = result.trace.find(t => t.tool === "search_policy")?.arguments?.query;
  return `<details id="${id}"><summary>RAG ve modele giden prompt</summary>
    <p>Politika uzmanının sorgusu</p><pre>${escape(query || "Sorgu yok")}</pre>
    <p>Koordinatörün taslak çağrısındaki kaynaklar</p><pre>${escape(Object.keys(data.evidence).join(", "))}</pre>
    <p>system · Yanıt talimatı</p><pre>${escape(result.draft_prompt.system)}</pre>
    <p>user · Soru ve kanıtlar (okumak için girintilenmiş JSON)</p>
    <pre>${escape(JSON.stringify(data,null,2))}</pre></details>`;
}
function eventPanel(events, expanded = false) {
  if (!events?.length) return "";
  const codes = { order_id:"Sipariş numarası uyuşmadı", plan:"Geçersiz görev", pair:"Eksik uzman",
    query:"Geçersiz sorgu", tool:"Araç girdisi eksik", sources:"Geçersiz yanıt veya kaynak",
    review:"Eksik denetim kararı", mcp:"Araç yanıt vermedi", model:"Model çağrısı başarısız" };
  const status = {started:"Başladı", passed:"Çıktı kontrolü geçti", resolved:"Düzeltme doğrulandı",
    stopped:"Otomatik düzeltme durdu", blocked:"Sipariş kaydı doğrulanamadı. Görevli incelemeli."};
  const has = name => events.some(e => e.status === name);
  const summary = has("stopped") ? "Düzeltme durdu" : has("blocked") ? "Kayıt sorunu" :
    has("resolved") ? "Düzeltme doğrulandı" : has("feedback") ? "Düzeltme istendi" : "Olay günlüğü";
  const rows = events.map(e => {
    const actor = e.role === "analyst" ? "Analist" + (e.target ? " → " + role[e.target] : "") : role[e.role];
    const note = e.message || status[e.status] || codes[e.code] || e.status;
    return `<li class="${escape(e.status)}"><time>+${number(e.ms / 1000)} sn</time><div><strong>${escape(actor)}</strong><br>${escape(note)}</div></li>`;
  });
  return `<details class="event-log" ${(expanded || has("failed")) ? "open" : ""}>
    <summary>Analist Ajan · ${summary}</summary><ol>${rows.join("")}</ol></details>`;
}

field("analyst-demo").onclick = async () => {
  const body = field("monitor-body");
  body.textContent = "Kayıt açılıyor…";
  field("monitor").showModal();
  try {
    const run = await request("/api/analyst");
    if (!run.controlled || run.case !== "P01" || !run.events.some(e => e.status === "resolved") ||
        run.lookups.join() !== "DEMO-3101") throw new Error();
    body.innerHTML = `<p><strong>API yalnızca ${escape(run.lookups[0])} kaydını okudu.</strong></p>` +
      eventPanel(run.events, true);
  } catch { body.textContent = "Kontrollü test kaydı açılamadı."; }
};

function showResult(result) {
  const decision = result.handoff ? "Görevli incelemesi gerekli" : "Görevliye devir gerekmiyor";
  const proposal = result.trace.find(s => s.role === "coordinator_draft" && s.operation === "model_decision")?.result;
  const used = result.sources.filter((source) => source.cited);
  field("result").innerHTML = `
    <div class="result-header">
      <div><span class="kicker">${escape(result.label)} · ${escape(result.order_id)}</span><h2>Müşteri yanıtı</h2></div>
      <span class="decision ${result.handoff ? "review" : ""}">${decision}</span>
    </div>
    <p class="answer">${escape(result.answer)}</p>
    <div class="tags">
      <span class="tag">${names[result.mode]}</span>
      <span class="tag">${escape(result.model)} · ${number(result.seconds)} sn</span>
      <span class="tag">${escape(result.model_calls)} model çağrısı</span>
      ${result.record_guard ? '<span class="tag">Yanıt · Sipariş kayıt kontrolü</span>' : ""}
      ${used.map((source) => `<span class="tag">${escape(source.id)}</span>`).join("")}
    </div>
    ${eventPanel(result.events)}
    ${result.durations?.length ? `<details id="durations"><summary>Süreler · ${result.previewMs == null ? "" : "İlk durum " + number(result.previewMs) + " ms · "}Tam akış ${number(result.seconds)} sn</summary>
      <p>İlk süre tarayıcıdaki sipariş kontrolünü, tam süre sunucudaki ajan çalışmasını ölçer. İkisi aynı anda başlar.</p>
      ${result.durations.map(d => `<p>${escape(role[d.role] ?? d.role)} · ${d.seconds == null ? "Ölçülmedi" : number(d.seconds) + " sn"}</p>`).join("")}
      <p>Çağrı süreleri Ollama’dan gelir. Tam akış ayrıca MCP bağlantısını, araçları ve son kontrolü içerir.</p></details>` : ""}
    <details open><summary>Ajanların yaptığı işler</summary>${timeline(result)}</details>
    <details><summary>Sipariş ve politika kanıtları</summary>${sourceList(result)}</details>
    ${draftPanel(result)}
    ${proposal?.answer_tr ? `<details><summary>Modelin ilk taslağı · Kontrol öncesi</summary>
      <p>Bu metinde hata olabilir. Müşteriye gösterilecek son yanıt kartın üstündedir.</p>
      <pre>${escape(proposal.answer_tr)}</pre></details>` : ""}
    <details><summary>Onaylı örnek belleği</summary>${memoryNote(result)}</details>
    ${result.draft ? `<details><summary>Görevliye devir taslağı</summary>
      <p>${escape(result.draft.reason)}</p><p>Taslak · Gönderilmedi</p></details>` : ""}
  `;
}

function showMetrics() {
  const [pilot, followup] = demo.groups;
  const count = followup.rows.length;
  const correct = followup.rows.filter((row) => row.matched_rule).length;
  const guarded = followup.rows.filter((row) => row.guard).length;
  const exposed = pilot.rows.find((row) => row.mode === "memory_on");
  field("rule-matches").innerHTML = `<strong>${correct}/${count}</strong><small>devir kararı eşleşti</small>`;
  field("metrics").innerHTML = `<div class="metric-scroll"><table>
    <thead><tr><th scope="col">Sürüm</th><th scope="col">Devir uyumu</th><th scope="col">Ortanca süre</th>
    <th scope="col">Ortanca çağrı</th><th scope="col">Bellek eşleşmesi</th></tr></thead>
    <tbody>${followup.modes.map((row) => `<tr><th scope="row">${names[row.mode]}</th>
      <td>${row.matches}/${row.count}</td><td>${number(row.median_seconds)} sn</td>
      <td>${number(row.median_model_calls)}</td><td>${row.memory_matches}</td></tr>`).join("")}</tbody></table></div>
    <p class="footnote">${guarded} sonuçta müşteri yanıtını model yerine kayıt kontrolü oluşturdu.
      Eksik ve çelişkili kayıt mesajları bu çalışmadan sonra ayrı ayrı açıklanacak şekilde düzeltildi.</p>`;
  field("memory-note").textContent = `P01 ayrı denendi. Bellek açıkken ${exposed.memory_matches} onaylı örnek seçildi. ` +
    "Üç sürüm de aynı devir kararına ulaştı. P02–P06'da bellek eşleşmesi görülmedi.";
}

async function compareMemory() {
  const target = field("memory-comparison");
  if (!field("memory-finding").open || target.textContent) return;
  target.textContent = "P01 kayıtları açılıyor…";
  try {
    const rows = await Promise.all(["memory_off", "memory_on"].map(version =>
      request("/api/recorded?case=P01&mode=" + version)));
    if (rows.some((row,i) => row.order_id !== "DEMO-3101" || row.question !== rows[0].question ||
        row.mode !== (i ? "memory_on" : "memory_off"))) throw new Error();
    target.innerHTML = '<p><strong>P01 · 6 Aralık pilotu</strong> · ' + escape(rows[0].question) + '</p>' +
      '<div class="compare">' + rows.map(row => '<section><strong>' + names[row.mode] +
        '</strong><p>' + escape(row.answer) + '</p><p>' + row.memory.length +
        ' onaylı örnek · ' + number(row.seconds) + ' sn</p></section>').join("") +
      '</div><p>Bu pilotta iki aşama arasındaki farkı bellek kapalıyken daha açık anlatan yanıtı tercih ettik. ' +
      'Daha sonra bu açıklamayı onaylı örneğe ekledik. Tek karşılaştırmadan belleğin etkisini genelleyemeyiz.</p>';
  } catch {
    target.textContent = "Pilot kayıtlarına erişilemedi.";
  }
}

// Each edit invalidates the previous request, including a late response from another case.
let revision = 0;
field("memory-finding").addEventListener("toggle", compareMemory);
function busy(active) {
  field("submit").disabled = active;
  form.setAttribute("aria-busy", String(active));
}
function clearResult() {
  revision++;
  busy(false);
  setMode();
  field("result").innerHTML = "<p class='empty'>Seçim değişti. Yeni sonucu görmek için formdaki düğmeyi kullanın.</p>";
}
scenario.addEventListener("change", () => { setCase(); clearResult(); });
mode.addEventListener("change", clearResult);
variant.addEventListener("change", clearResult);
question.addEventListener("input", clearResult);
field("memory").addEventListener("change", clearResult);

const phaseNotes = {
  coordinator_plan: "Müşterinin sorusu için gereken uzmanları seçiyor.",
  orders: "Sipariş kaydını hangi numarayla isteyeceğini belirliyor.",
  knowledge: "Şirket kurallarında arama yapmak için sorgu hazırlıyor.",
  coordinator_draft: "Uzmanların topladığı kanıtlardan bir yanıt hazırlıyor.",
  reviewer: "Taslağı kanıtlarla karşılaştırıyor ve görevli incelemesi gerekip gerekmediğini değerlendiriyor."
};

async function showPhase(run, panel) {
  try {
    const { phase, feedback } = await request("/api/phase?run=" + run);
    if (!panel.isConnected || !phaseNotes[phase]) return;
    panel.querySelector("h2").textContent = role[phase];
    panel.querySelector("p").textContent = feedback ? "Analist Ajan düzeltme istedi. " + feedback : phaseNotes[phase];
  } catch { /* Phase updates are optional. The original response is still pending. */ }
}

// Show the deterministic order status while the four roles work independently.
async function quickStatus(payload, selected, panel) {
  const start = performance.now();
  try {
    const data = await post("/api/quick", payload);
    if (!panel.isConnected || !data || data.case !== selected.id ||
        data.order_id !== selected.order.order_id || data.run !== payload.run ||
        typeof data.handoff !== "boolean" || !data.answer?.trim()) return;
    const ms = Math.round(performance.now() - start);
    panel.dataset.ms = ms;
    panel.innerHTML = `<div class="result-header">
       <h2>İade durumu</h2><span class="decision ${data.handoff ? "review" : ""}">
       ${data.handoff ? "Görevli incelemeli" : "Doğrudan yanıt"}</span></div>
       <p class="quick-answer">${escape(data.answer)}</p>
       <p class="footnote">${escape(selected.id)} · Kurgu sipariş kaydı + Python kuralı · ${ms} ms</p>`;
  } catch { /* A missing preview must never interrupt the real agent run. */ }
}

function post(path, payload) {
  return request(path, {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify(payload)});
}

async function runSelection() {
  if (field("submit").disabled) return;
  const current = ++revision;
  const live = mode.value === "local";
  const old = mode.value === "recorded";
  const memory = live ? field("memory").checked : true;
  const label = live ? "Yeni yerel çalışma" : old ? "6 Aralık · Kayıtlı deney" : "18 Aralık · Kayıtlı yerel deneme";
  const expected = old ? variant.value : memory ? "memory_on" : "memory_off";
  const selected = demo.cases.find(item => item.id === scenario.value);
  const text = question.value.trim();
  const payload = { case: selected.id, question: text, memory };
  if (live) payload.run = crypto.randomUUID();
  const path = old ? "/api/recorded?case=" + selected.id + "&mode=" + expected :
    "/api/rehearsal?case=" + selected.id;
  busy(true);
  field("result").innerHTML = "<p class='empty'>" + selected.id + (live ? " · Yerel ajanlar çalışıyor…" : " · Kayıt açılıyor…") + "</p>";
  const panel = document.createElement("div");
  const preview = document.createElement("div");
  if (live && text) {
    preview.id = "quick";
    field("result").replaceChildren(preview);
    quickStatus(payload, selected, preview);
    panel.className = "phase";
    panel.innerHTML = "<h2>Yerel model hazırlanıyor</h2><p>Etkin ajan burada görünecek.</p>";
    field("result").append(panel);
  }
  const start = Date.now();
  const progress = () => setStatus("Yerel model çalışıyor · " + Math.floor((Date.now()-start)/1000) +
    " sn. Kayıtlı denemeye geçerseniz bu çalışma arka planda tamamlanır.");
  if (live) progress(); else setStatus("Kayıt açılıyor…");
  let checking = false;
  const timer = live ? setInterval(async () => {
    if (current !== revision) return clearInterval(timer);
    progress();
    if (checking) return;
    checking = true;
    await showPhase(payload.run, panel);
    checking = false;
  }, 1000) : undefined;
  let received = false;
  try {
    if (!text) throw new Error("Lütfen bir soru yazın.");
    const result = live ? await post("/api/run", payload) : await request(path);
    if (current !== revision) return;
    received = true;
    if (result?.order_id !== selected.order.order_id || result.question !== text ||
        result.label !== label || result.mode !== expected || typeof result.handoff !== "boolean" || !result.answer?.trim())
      throw new Error("Sonuç bu seçimle eşleşmedi. Lütfen tekrar deneyin.");
    if (live && preview.dataset.ms) result.previewMs = Number(preview.dataset.ms);
    showResult(result);
    setStatus(live ? "Yerel çalışma tamamlandı." : old ?
      "6 Aralık deney kaydı. Eksik ve çelişkili kayıt açıklamaları daha sonra ayrıldı." :
      "18 Aralık arşivi. Bu kayıt semantik aramadan önceki sürüme ait.");
  } catch (error) {
    if (current !== revision) return;
    if (preview.dataset.ms && !received) {
      panel.innerHTML = "<h2>Ajan analizi tamamlanamadı</h2><p>Yalnızca seçili siparişin kural kontrolü gösteriliyor.</p>";
    } else field("result").innerHTML = "<p class='empty'>Bu çalışma için bir sonuç oluşmadı.</p>";
    if (error.events) field("result").insertAdjacentHTML("beforeend", eventPanel(error.events, true));
    setStatus(error instanceof TypeError || error instanceof SyntaxError ?
      "Sonuç okunamadı. Başka bir kayıt açabilirsiniz." : error.message, true);
  } finally {
    clearInterval(timer);
    if (current === revision) busy(false);
  }
}
form.addEventListener("submit", event => { event.preventDefault(); runSelection(); });

function setAvailability(available) {
  mode.querySelector('[value="local"]').disabled = !available;
  field("check").hidden = available || location.protocol === "file:";
}
field("check").onclick = async () => {
  const button = field("check");
  const previous = revision;
  button.disabled = true;
  try {
    const status = await request("/api/status");
    setAvailability(status.local_available);
    if (previous !== revision) return;
    if (status.local_available) {
      mode.value = "local";
      clearResult();
    } else setStatus("Model henüz hazır değil. Kayıtlı sonuçlar kullanılabilir.");
  } catch (error) { if (previous === revision) setStatus(error.message, true); }
  finally { button.disabled = false; }
};

async function init() {
  field("retry").onclick = () => location.reload();
  try {
    demo = await request("/api/demo");
    for (const item of demo.cases) scenario.add(new Option(item.id + " · " + item.title, item.id));
    scenario.value = "P01";
    mode.value = "rehearsal";
    setAvailability(demo.local_available);
    setCase();
    setMode();
    showMetrics();
    field("fields").disabled = false;
    if (location.hash === "#demo" || location.hash === "#evaluation") runSelection();
  } catch (error) {
    setStatus(error.message, true);
    field("retry").hidden = false;
    return;
  }
  const sample = await request("/api/prova").catch(() => null);
  const first = demo.cases.find(item => item.id === "P01");
  if (sample?.draft_prompt && sample.order_id === first.order.order_id && sample.question === first.question) {
    field("prova").hidden = false;
    field("prova").onclick = () => {
      const dialog = field("sample");
      field("sample-question").textContent = sample.question;
      try {
        field("sample-body").innerHTML = draftPanel(sample, "sample-prompt");
        if (field("sample-prompt")) field("sample-prompt").open = true;
      } catch {
        field("sample-body").textContent = "Bu örnek açılamadı. P01 kaydındaki promptu inceleyebilirsiniz.";
      }
      dialog.showModal();
      dialog.scrollTop = 0;
    };
  }
}
const labReady = init();

// Search preview uses the same rankers as the knowledge specialist's MCP tool.
if (location.protocol !== "file:") {
  const input = field("query"), box = field("matches"), info = field("search-state");
  let version = 0;
  input.oninput = () => { version++; box.replaceChildren(); info.textContent = ""; };
  field("examples").onclick = e => {
    if (e.target.tagName !== "BUTTON") return;
    input.value = e.target.textContent;
    field("search-form").requestSubmit();
  };
  field("search-form").onsubmit = async e => {
    e.preventDefault();
    const token = ++version, question = input.value.trim();
    box.replaceChildren();
    info.textContent = question ? "Yerel belgeler aranıyor…" : "Bir müşteri sorusu girin.";
    if (!question) return;
    try {
      const r = await request("/api/search", {method:"POST", headers:{"Content-Type":"application/json"},
        body:JSON.stringify({question})});
      if (token !== version) return;
      if (r.mode !== "semantic") {
        info.textContent = r.mode === "out_of_scope" ? "Bu konu için arama yapılmadı." :
          "Semantik arama kullanılamıyor. Yerel embedding modelini ve vektör dizinini kontrol edin.";
        return;
      }
      info.textContent = r.count + " kurgu belge · " + r.model + " · " + r.dimensions +
        " boyut · SQLite / sqlite-vec · Kosinüs eşiği " + number(r.threshold) +
        " · Benzerlik skoru bir olasılık değildir.";
      if (!r.sources.length) {
        info.textContent += " Eşiği geçen belge bulunamadı.";
        return;
      }
      box.innerHTML = r.sources.map((d,i) =>
        '<section class="card"><b>' + (i+1) + '. ' + escape(d.id) +
        '</b><span>Kosinüs ' + d.cosine.toLocaleString("tr-TR",{minimumFractionDigits:3, maximumFractionDigits:5}) +
        '</span><h2>' + escape(d.title) + '</h2><p>' + escape(d.text) + '</p></section>'
      ).join("");
    } catch (err) { if (token === version) info.textContent = err.message; }
  };
}
