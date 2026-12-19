// A separate, read-only batch. Review notes never leave this tab.
(() => {
  const guide = {
    conflict: ["Ödeme ekibi", "Durum beklemede, ancak tamamlanmış bir işleme ait referans var. İki alanı ödeme sağlayıcısının kaydıyla karşılaştırın."],
    missing: ["Ödeme ekibi", "Durum alanı boş. Ödeme kaydını kaynağından doğrulayın. Eksik bilgiyi bekleyen işlem olarak yorumlamayın."],
    refund_payment_review: ["Ödeme ekibi", "Başarısız işlemin nedenini kontrol edin. Yeni bir işlem önermeden önce önceki denemenin sonucunu doğrulayın."],
    return_needs_review: ["Ürün inceleme ekibi", "Eksik parçayı teslim tutanağıyla karşılaştırın. Gerekirse müşteriden açıklama isteyin. Otomatik ret vermeyin."],
    refund_pending: ["Durum bilgisi", "Kontrol olumlu, ödeme bekliyor. Bu aşamada referansın boş olması normal. Müşteriye kesin bir ödeme tarihi vermeyin."],
    refund_verified: ["Ödeme teyidi", "Başarılı işlem ve referans birbirini destekliyor. Referansı paylaşabilirsiniz. Bankaya geçiş süresi için söz vermeyin."]
  };
  const tabs = ["Tümü", "İnceleme", "Doğrudan"];
  const queue = field("queue");
  let rows = [], active = "P06", filter = 0;

  function navigate() {
    const search = location.protocol !== "file:";
    field("search-link").hidden = !search;
    const pages = ["#desk", "#demo", "#evaluation"];
    if (search) pages.push("#search");
    const page = pages.includes(location.hash) ? location.hash : "#desk";
    field("search").hidden = page !== "#search";
    field("desk").hidden = page !== "#desk";
    field("lab").hidden = page !== "#demo" && page !== "#evaluation";
    for (const link of document.querySelectorAll("nav a")) {
      if (link.hash === page) link.setAttribute("aria-current", "page");
      else link.removeAttribute("aria-current");
    }
    field("audit").close();
    field("sample").close();
    if (page === "#evaluation") field("evaluation").scrollIntoView();
    else window.scrollTo(0, 0);
    if (page === "#desk" && rows.length) list();
  }
  window.addEventListener("hashchange", navigate);
  navigate();

  function list() {
    const groups = [rows, rows.filter(r => r.handoff), rows.filter(r => !r.handoff)];
    const visible = groups[filter];
    const done = rows.filter(r => r.done).length;
    field("tally").innerHTML = '<span>Kontrol edilen</span><b>' + done + ' / ' + rows.length +
      '</b><progress aria-label="Kontrol edilen talep" value="' + done + '" max="' + rows.length + '"></progress>';
    if (!visible.some(r => r.id === active)) active = visible[0].id;
    queue.innerHTML = '<div class="filters">' + tabs.map((title, i) =>
      `<button data-filter="${i}" aria-pressed="${filter === i}">${title} ${groups[i].length}</button>`
    ).join("") + '</div><div class="tickets">' + visible.map(r =>
      `<button data-case="${r.id}" aria-pressed="${active === r.id}">
         <span><b>${r.id}</b> ${escape(r.order_id)} ${r.done ? '<em>✓ Kontrol edildi</em>' : ""}</span>
         <strong class="${r.handoff ? 'human' : ''}">${escape(r.title)}</strong>
       </button>`).join("") + "</div>";
    const selected = queue.querySelector('[data-case][aria-pressed="true"]');
    if (selected.parentNode.scrollWidth > selected.parentNode.clientWidth)
      selected.parentNode.scrollLeft = selected.offsetLeft - selected.parentNode.offsetLeft;
  }

  function openTrace(r) {
    field("audit-title").textContent = r.id + " · Karar izi";
    const first = r.trace.find(s => s.role === "coordinator_draft")?.result?.answer_tr;
    field("audit-body").innerHTML = `
      <p>${escape(r.label)} · ${escape(r.order_id)} · ${escape(r.model)}</p>
      ${timeline(r)}
      ${first ? '<details><summary>Modelin ilk taslağı · Kontrol öncesi</summary><pre>' + escape(first) + '</pre></details>' : ""}
      <details><summary>Sipariş ve politika kanıtları</summary>${sourceList(r)}</details>
      ${draftPanel(r, "desk-prompt")}
      <details><summary>Onaylı örnek belleği</summary>${memoryNote(r)}</details>`;
    field("audit").showModal();
    field("audit").scrollTop = 0;
  }

  function render() {
    list();
    const r = rows.find(row => row.id === active);
    const order = r.sources.find(s => s.id === "ORDER:" + r.order_id).value;
    const { inspection, payment, reason } = order.return_case;
    const [team, instruction] = guide[r.decision];
    field("ticket").innerHTML = `
      <div class="ticketHead"><span>${r.id} &nbsp; / &nbsp; ${escape(r.order_id)}</span>
      <span class="decision ${r.handoff ? 'review' : ''}">${r.handoff ? "Görevli incelemesi" : "Doğrudan yanıt"}</span></div>
      <h2>${escape(r.title)}</h2>
      <h3>Müşteri sorusu</h3><p>${escape(r.question)}</p>
      <div class="reply"><h3><span aria-hidden="true">✳</span> Yanıt önerisi</h3>
        <p>${escape(r.answer)}</p>
        <small>Son metin · Python kayıt kontrolü</small></div>
      <button id="trace"><span>Karar izini aç ↗</span><small>${r.model_calls} model çağrısı · ${number(r.seconds)} sn</small></button>
      <label for="note">${r.handoff ? "Görevliye not" : "İç not"} <small>Yalnız bu sekmede</small></label>
      <textarea id="note" autocomplete="off" rows="3" maxlength="500" placeholder="Kontrol ettiğiniz bilgiyi veya sonraki adımı yazın…" ${r.done ? "readonly" : ""}>${escape(r.note)}</textarea>
      <button id="try-again" class="secondary">Bu talebi ajan testinde aç →</button>`;
    field("evidence").innerHTML = `
      <h2>Sipariş kaydı</h2>
      <dl>
        <dt>Ürün kontrolü</dt><dd>${inspection === "passed" ? "Uygun" : "İnceleme gerekli"}</dd>
        <dt>Ödeme</dt><dd>${escape(orderText[payment.status] || "Bilgi eksik")}</dd>
        <dt>Referans</dt><dd>${escape(payment.reference || "Yok")}</dd>
      </dl>
      ${reason ? '<p>' + escape(reason) + '</p>' : ""}
      <div class="advice ${r.handoff ? 'warn' : ''}"><h3>${team}</h3><p>${instruction}</p></div>
      <label class="check"><input id="verified" type="checkbox" ${r.checked ? "checked" : ""} ${r.done ? "disabled" : ""}>Yanıtı kayıtla karşılaştırdım</label>
      <button id="review" ${r.checked ? "" : "disabled"}>${r.done ? "Kontrolü geri al" : "Kontrol edildi olarak işaretle"}</button>
      <p class="disclaimer" role="status">${r.done ? "Kontrol edildi. " : ""}Bu işlem yalnızca notu ve kontrol durumunu bu sekmede tutar. ${r.handoff ? "Görevli incelemesi hâlâ gerekli." : "Müşteriye mesaj gönderilmez."}</p>`;
    field("note").oninput = e => { r.note = e.target.value; };
    field("trace").onclick = () => openTrace(r);
    field("verified").onchange = e => {
      r.checked = e.target.checked;
      field("review").disabled = !r.checked;
    };
    field("review").onclick = () => {
      r.done = !r.done;
      r.checked = r.done;
      render();
      field(r.done ? "review" : "verified").focus({preventScroll:true});
    };
    field("try-again").disabled = !demo || field("fields").disabled;
    field("try-again").onclick = () => {
      scenario.value = r.id;
      mode.value = mode.querySelector('[value="local"]').disabled ? "rehearsal" : "local";
      setCase();
      clearResult();
      field("result").innerHTML = "<p class='empty'>" + r.id + (mode.value === "local" ?
        " · Soru hazır. Yerel ajanları çalıştırarak yeni bir yanıt alın." :
        " · Kayıtlı deneme seçildi. Bu kayıt, talep masasındaki kısa talimat denemesinden önce alındı.") + "</p>";
      location.hash = "demo";
    };
  }

  queue.onclick = e => {
    const button = e.target.closest("button");
    if (!button) return;
    if (button.dataset.case) active = button.dataset.case;
    else filter = Number(button.dataset.filter);
    render();
    queue.querySelector(button.dataset.case ? '[data-case][aria-pressed="true"]' :
      '[data-filter][aria-pressed="true"]').focus({preventScroll:true});
  };

  field("digest").onclick = () => {
    field("audit-title").textContent = "Devir özeti · Gönderilmedi";
    field("audit-body").innerHTML = "<p>Yalnızca görevli incelemesi gereken talepler listelenir. Kontrol işareti ödeme onayı anlamına gelmez.</p>" +
      rows.filter(r => r.handoff).map(r => {
        const [team, task] = guide[r.decision];
        return `<section><strong>${escape(r.order_id)} · ${team}</strong>
          <p>${escape(r.title)} · ${r.done ? "Kontrol edildi" : "Kontrol bekliyor"}</p>
          <p>${task}</p>${r.note.trim() ? "<blockquote>" + escape(r.note) + "</blockquote>" : ""}</section>`;
      }).join("");
    field("audit").showModal();
    field("audit").scrollTop = 0;
  };

  async function load() {
    try {
      [rows] = await Promise.all([request("/api/inbox"), labReady]);
      for (const row of rows) row.note = "";
      render();
      field("digest").disabled = false;
    } catch {
      queue.innerHTML = '<p class="empty">Talep listesi açılamadı. Ajan testine geçebilir veya sayfayı yenileyebilirsiniz.</p>';
    }
  }
  load();
})();

// The six archived cases stay separate from customer-approved messages.
if (location.protocol !== "file:") {
  const box = document.createElement("section");
  box.id = "live-requests";
  box.className = "card";
  box.innerHTML = '<h2>Yetkiliye iletilenler</h2><p role="status"></p><div></div>';
  field("inbox").before(box);
  const status = box.querySelector("p"), list = box.querySelector("div");
  const forms = new Map();
  function makeForm(item) {
    const form = document.createElement("form");
    form.innerHTML = '<strong></strong><p></p><textarea aria-label="Yetkili yanıtı" placeholder="Yanıtınızı yazın…" maxlength="400" rows="2" required></textarea><button>Yanıtı gönder</button><small role="status"></small>';
    form.querySelector("strong").textContent = item.code ? "Sipariş #" + item.code : "Sipariş seçilmedi";
    form.querySelector("p").textContent = item.message;
    const area = form.querySelector("textarea"), button = form.querySelector("button");
    form.onsubmit = async e => {
      e.preventDefault();
      const answer = area.value.trim();
      if (!answer || button.disabled) return;
      area.disabled = button.disabled = true;
      try {
        const result = await request("/api/reply", {method:"POST",headers:{"Content-Type":"application/json"},
          body:JSON.stringify({id:item.id, answer})});
        status.textContent = result.sent ? "Yanıt müşteri sohbetine gönderildi." : "Bu talep artık açık değil.";
        form.remove();
        forms.delete(item.id);
      } catch {
        form.querySelector("small").textContent = "Yanıt gönderilemedi. Tekrar deneyin.";
        area.disabled = button.disabled = false;
      }
    };
    list.append(form);
    forms.set(item.id, form);
  }
  async function updateRequests() {
    if (!document.hidden) {
      try {
        const {requests} = await request("/api/requests");
        for (const [id, form] of forms) {
          if (!requests.some(item => item.id === id)) { form.remove(); forms.delete(id); }
        }
        for (const item of requests) if (!forms.has(item.id)) makeForm(item);
        const tab = document.querySelector('nav a[href="#desk"]');
        tab.textContent = requests.length ? "Talepler (" + requests.length + ")" : "Talepler";
        if (requests.length) status.textContent = "Canlı demo · Yanıt, müşterinin açık sohbetinde görünür.";
        else if (!status.textContent.startsWith("Yanıt müşteri")) status.textContent = "Şu anda bekleyen mesaj yok.";
      } catch { status.textContent = "Mesajlar alınamadı. Yeniden deneniyor…"; }
    }
    setTimeout(updateRequests, 2200);
  }
  updateRequests();
}
