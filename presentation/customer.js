// Only the selected code follows the conversation. The server receives one question per turn.
(() => {
  const field = id => document.getElementById(id);
  const log = field("history"), q = field("q"), send = field("send");
  const catalog = field("catalog"), prompts = field("suggestions");
  let products = {}, code = "", turn = 0;
  const icons = {
    1001: "M3 16v-5a9 9 0 0 1 18 0v5M3 12h4v8H5q-2 0-2-2zM21 12h-4v8h2q2 0 2-2z",
    1002: "M9 3h6v4H9zM9 7l-2 3v10q0 1 1 1h8q1 0 1-1V10l-2-3M7 12h10",
    1003: "M5 21h13M9 21l-5-9 7-7M8 3l5 5M11 6l4-3 6 6-7 5-4-4zM16 13l2 3",
    1004: "M2 6h20v12H2zM5 10h.5M9 10h.5M13 10h.5M17 10h.5M7 14h10",
    3101: "M9 5q0-5 6 0M5 21V11a7 7 0 0114 0v10zM8 21v-7h8v7M10 10h4",
    3102: "M3 9l5 1 2-4 6 6 5 2v4H3zM3 15h18M12 9l-2 2M15 11l-2 2",
    3103: "M5 2h14v20H5zM16 14a4 4 0 11-8 0 4 4 0 018 0M11 6h2",
    3104: "M8 6V2h8v4M8 18v4h8v-4M5 6h14v12H5zM12 9v3l2 1",
    3105: "M2 4h20v13H2zM12 17v4M8 21h8M2 14h20",
    3106: "M5 3h14v5H5zM5 7v14h14M12 8v2M9 13h7v2q0 4-3 4h-1q-3 0-3-4zM16 14q5-1 1 3"
  };

  function bubble(text, mine=false) {
    const row = document.createElement("article"), msg = document.createElement("p");
    if (mine) row.className = "mine";
    msg.textContent = text;
    row.append(msg);
    log.append(row);
    log.scrollTop = log.scrollHeight;
    return row;
  }
  function select(next) {
    code = next;
    field("chat-title").textContent = code ? products[code] + " · " + code : "Alışveriş asistanı";
    for (const btn of catalog.children) btn.setAttribute("aria-pressed", btn.value === code);
    q.placeholder = code ? "Mesajınızı yazın…" : "Sorunuzu yazın…";
    if (code && catalog.scrollWidth > catalog.clientWidth && !field("customer").hidden) {
      catalog.querySelector('[aria-pressed=true]').scrollIntoView({block:"nearest",inline:"nearest"});
    }
    prompts.replaceChildren();
    for (const text of code ? ["Ödemem size ulaştı mı?", "Kargom nerede?", "İadem ne durumda?"] : []) {
      const btn = document.createElement("button");
      btn.textContent = text;
      btn.onclick = () => { if (!q.disabled) { q.value = text; q.focus(); } };
      prompts.append(btn);
    }
  }
  function reset(next="") {
    turn++;
    finish();
    select(next);
    log.replaceChildren();
    const row = bubble(code ? "Ödeme, teslimat veya iade hakkında soru sorabilirsiniz." :
      "Siparişinizi listeden seçebilir veya mesajınıza # ile sipariş kodunuzu ekleyebilirsiniz. İade koşullarını sipariş seçmeden de sorabilirsiniz.");
    row.className = "welcome";
    const heading = document.createElement("h2");
    heading.textContent = code ? products[code] + " için neyi kontrol edelim?" : "Nasıl yardımcı olabilirim?";
    const icon = document.querySelector(".chat-avatar svg").cloneNode(true);
    icon.setAttribute("width", "32");
    icon.setAttribute("height", "32");
    row.prepend(icon, heading);
    q.value = "";
    q.disabled = send.disabled = false;
    prompts.inert = false;
  }

  async function request(path, body) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 30000);
    try {
      const response = await fetch(path, {signal:controller.signal, ...(body && {
        method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)
      })});
      if (!response.ok) throw new Error();
      return await response.json();
    } finally { clearTimeout(timer); }
  }

  // A customer must choose to share one message. Nothing is queued on classification.
  let pending = "";
  function finish() {
    if (pending) request("/api/handoff/close", {id:pending}).catch(() => {});
    pending = "";
    q.disabled = send.disabled = prompts.inert = false;
  }
  function offer(row, message) {
    const note = document.createElement("small"), action = document.createElement("button");
    note.textContent = code ? "Yalnızca bu mesaj ve sipariş numaranız paylaşılır." : "Yalnızca bu mesaj paylaşılır.";
    action.textContent = "Yetkiliye ilet";
    row.classList.add("offer");
    row.append(note, action);
    log.scrollTop = log.scrollHeight;
    const id = crypto.randomUUID().replaceAll("-", "");
    action.onclick = async () => {
      if (pending || action.disabled) return;
      action.disabled = true;
      pending = id;
      q.disabled = send.disabled = prompts.inert = true;
      try {
        await request("/api/handoff", {id, code, message});
      } catch {
        if (pending !== id) return;
        pending = "";
        q.disabled = send.disabled = prompts.inert = action.disabled = false;
        note.textContent = "İletimi doğrulayamadım. Tekrar deneyebilirsiniz.";
        return;
      }
      if (pending !== id) { request("/api/handoff/close", {id}).catch(() => {}); return; }
      note.textContent = "Mesajınız destek sırasına alındı. Yanıtı bu sohbetten takip edebilirsiniz.";
      action.textContent = "Talebi kapat";
      action.disabled = false;
      action.onclick = () => {
        finish();
        action.remove();
        note.textContent = "Beklemeyi sonlandırdınız.";
        q.focus();
      };
      log.scrollTop = log.scrollHeight;
      async function check() {
        if (pending !== id) return;
        try {
          const state = await request("/api/handoff/status", {id});
          if (pending !== id) return;
          if (state.answer || !state.active) {
            finish();
            action.remove();
            note.textContent = state.answer ? "Destek ekibi yanıtladı." : "Talebin süresi doldu. Sorunuzu yeniden yazabilirsiniz.";
            if (state.answer) {
              const reply = bubble(state.answer), label = document.createElement("strong");
              label.textContent = "Destek görevlisi";
              reply.prepend(label);
              log.scrollTop = log.scrollHeight;
            }
            return;
          }
          note.textContent = "Talebiniz sırada. Görevlinin yanıtını görmek için sohbeti açık tutun.";
        } catch {
          if (pending !== id) return;
          note.textContent = "Yanıt kontrol edilemedi. Yeniden bağlanıyorum…";
        }
        setTimeout(check, 2000);
      }
      setTimeout(check, 1200);
    };
  }

  field("reset").onclick = () => { reset(); q.focus(); };
  field("chat-form").onsubmit = async event => {
    event.preventDefault();
    const message = q.value.trim();
    if (!message || q.disabled) return;
    log.querySelectorAll(".offer button").forEach(btn => { btn.parentNode.querySelector("small").remove(); btn.remove(); });
    const token = ++turn;
    q.disabled = send.disabled = true;
    prompts.inert = true;
    q.value = "";
    log.querySelector(".welcome")?.remove();
    bubble(message,true);
    const wait = bubble("Mesajınızı inceliyorum…");
    wait.className = "waiting";
    try {
      const r = await request("/api/chat", {message,code});
      if (token !== turn) return;
      wait.remove();
      if (r.code !== code) {
        log.replaceChildren();
        select(r.code);
        bubble(message,true);
      }
      const reply = bubble(r.answer);
      if (r.offer) offer(reply, message);
    } catch (error) {
      if (token === turn) { wait.remove(); offer(bubble("Şu anda yanıt veremiyorum. Tekrar deneyebilir veya sorunuzu destek ekibine iletebilirsiniz."), message); }
    } finally {
      if (token === turn) {
        q.disabled = send.disabled = false;
        prompts.inert = false;
        if (!field("customer").hidden && document.activeElement === document.body) q.focus({preventScroll:true});
      }
    }
  };
  async function load() {
    const state = field("chat-state");
    try {
      const data = await request("/api/products");
      products = data.products;
      state.dataset.ready = String(data.ready);
      state.textContent = data.ready ? "Çevrimiçi" : "Otomatik yanıtlar şu an kullanılamıyor. Destek ekibine yazabilirsiniz.";
      for (const [id,name] of Object.entries(products)) {
        const btn = document.createElement("button");
        btn.innerHTML = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' + icons[id] + '"/></svg><span></span><b></b>';
        btn.querySelector("span").textContent = name;
        btn.querySelector("b").textContent = "#" + id;
        btn.value = id;
        btn.onclick = () => { reset(id); q.focus({preventScroll:true}); };
        catalog.append(btn);
      }
      field("reset").disabled = false;
      reset();
    } catch { state.textContent = "Siparişler yüklenemedi. Lütfen sayfayı yenileyin."; }
  }
  load();
})();
