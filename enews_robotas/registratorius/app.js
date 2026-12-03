// Registratorius: meniu, „Šiandien“, eNEWS robotas (Mašinos, PDI lapai), CoC sandėlis, nustatymai.
const $ = (id) => document.getElementById(id);
const PUSLAPIAI = ["masinos", "pdi", "sandelis", "nustatymai"];
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const saug = {
  get(k, d) { try { const v = localStorage.getItem(`reg.${k}`); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem(`reg.${k}`, JSON.stringify(v)); } catch { /* nebūtina */ } },
};

// ---------- pagalbinės ----------
function toast(tekstas, blogai = false, ms = 3600) {
  const t = $("toast");
  t.textContent = tekstas;
  t.className = `toast show${blogai ? " bad" : ""}`;
  clearTimeout(toast.l);
  toast.l = setTimeout(() => t.classList.remove("show"), ms);
}

async function api(kelias, duomenys) {
  const opt = duomenys === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json", "X-Registratorius": "1" }, body: JSON.stringify(duomenys),
  };
  let ats;
  try { ats = await fetch(`/api/${kelias}`, opt); }
  catch { atsijunge(); throw new Error("Registratorius nepasiekiamas – jungiamasi iš naujo…"); }
  const json = await ats.json().catch(() => ({}));
  if (!ats.ok || json.ok === false) throw new Error(json.klaida || `klaida ${ats.status}`);
  return json;
}
const v = (veiksmas, d = {}) => api(`v/${veiksmas}`, d);

function klausti(antraste, tekstas, { taip = "Tęsti", ne = "Atšaukti", pavojinga = false, trecias = null } = {}) {
  return new Promise((resolve) => {
    $("md-t").textContent = antraste;
    $("md-b").innerHTML = tekstas;
    const b = $("md-btns");
    b.innerHTML = "";
    const mygt = (t, cls, rez) => { const x = document.createElement("button"); x.className = `btn ${cls}`; x.textContent = t;
      x.onclick = () => { $("modal").hidden = true; resolve(rez); }; b.appendChild(x); return x; };
    if (ne) mygt(ne, "ghost", false);
    if (trecias) mygt(trecias, "", "trecias");
    mygt(taip, pavojinga ? "danger" : "primary", true).focus();
    $("modal").hidden = false;
  });
}
const pranesti = (antraste, tekstas) => klausti(antraste, tekstas, { taip: "Gerai", ne: null });

// ---------- ryšys su programa ----------
let rysysLaikas = null;
function atsijunge() {
  if (rysysLaikas) return;
  $("rysys").hidden = false;
  const bandyti = async () => {
    try {
      const r = await fetch("/api/info", { cache: "no-store" });
      if (r.ok) { clearInterval(rysysLaikas); rysysLaikas = null; $("rysys").hidden = true; location.reload(); }
    } catch { /* dar neveikia */ }
  };
  rysysLaikas = setInterval(bandyti, 3000);
}

// ---------- navigacija ----------
function rodyti(p) {
  if (!PUSLAPIAI.includes(p)) p = "masinos";
  document.querySelectorAll(".page").forEach((x) => x.classList.toggle("active", x.id === `p-${p}`));
  document.querySelectorAll(".sidebar a[data-page]").forEach((a) => a.classList.toggle("active", a.dataset.page === p));
  if (p === "nustatymai") profilisIPapildyma();
  const remas = document.querySelector(`#p-${p} .frame-wrap`);
  if (remas && !remas.firstChild) {
    const f = document.createElement("iframe");
    f.src = remas.dataset.src; f.title = "CoC sandėlis";
    f.allow = "clipboard-read; clipboard-write; cross-origin-isolated";
    remas.appendChild(f);
  }
  if (p === "masinos") masinos();
  if (p === "pdi") pdiInfo();
  if (p === "nustatymai" && !nust.reiksmes) nustatymai();
  saug.set("puslapis", p);
}
window.addEventListener("hashchange", () => rodyti(location.hash.slice(1)));

// ---------- būsena ir įvykiai ----------
const B = { nuo: 0, dirba: false, darbas: "", klausimas: "", zurnalas: [], dirbama: null };

function zurnalas(eil) {
  B.zurnalas.push(eil);
  if (B.zurnalas.length > 800) B.zurnalas.shift();
  const z = $("zurnalas");
  const p = document.createElement("p");
  const t = eil.tekstas.trim();
  p.className = eil.lygis === "klaida" ? "klaida" : eil.lygis === "gerai" ? "gerai" : t.startsWith("→") ? "zingsnis" : "";
  p.innerHTML = `<time>${esc(eil.laikas)}</time>${esc(t)}`;
  const apacioje = z.scrollHeight - z.scrollTop - z.clientHeight < 40;
  z.appendChild(p);
  if (z.childElementCount > 800) z.firstChild.remove();
  if (apacioje) z.scrollTop = z.scrollHeight;
  if (document.querySelector(".work").classList.contains("suskleista")) $("eiga-nauja").hidden = false;
}

function rodytiBusena() {
  const q = B.klausimas;
  $("klausimas").hidden = !q; $("klausimo-tekstas").textContent = q;
  $("pdi-klausimas").hidden = !q || B.darbas !== "pdi"; $("pdi-klausimo-tekstas").textContent = q;
  $("b-start").hidden = B.dirba; $("b-stop").hidden = !B.dirba;
  $("pdi-start").disabled = B.dirba;
  const mini = $("robot-mini");
  mini.hidden = !B.dirba;
  $("robot-mini-t").textContent = q ? "Robotas laukia jūsų" : B.darbas === "pdi" ? "Siunčiami PDI lapai" : "Robotas dirba";
  $("robot-mini-s").textContent = q || (B.zurnalas.at(-1)?.tekstas ?? "");
}

async function ivykiai() {
  try {
    const r = await api(`v/ivykiai?nuo=${B.nuo}`);
    let lentele = false;
    for (const iv of r.ivykiai) {
      B.nuo = iv.id;
      if (iv.tipas === "log") zurnalas(iv);
      else if (iv.tipas === "pradeta") eigaSuskleista(false, false);
      else if (iv.tipas === "busena") { atnaujintiEilute(iv); }
      else if (iv.tipas === "ataskaita") pranesti("Darbas baigtas", esc(iv.tekstas));
      else if (iv.tipas === "baigta") { lentele = true; if (iv.darbas === "pdi") pdiInfo(); }
      else if (iv.tipas === "klausimas" && iv.tekstas && document.hidden === false) { /* matosi juostoje */ }
    }
    const buvo = B.dirba;
    if (r.klausimas && r.klausimas !== B.klausimas) demesio(r.klausimas);
    Object.assign(B, { dirba: r.dirba, darbas: r.darbas, klausimas: r.klausimas });
    rodytiBusena();
    if (lentele || (buvo && !r.dirba)) masinos(true);
  } catch { /* serveris dar nepasiruošęs */ }
  setTimeout(ivykiai, B.dirba ? 700 : 1500);
}

// ---------- dėmesio signalas (robotas laukia) ----------
function demesio(tekstas) {
  try {
    const ctx = new AudioContext();
    [0, 0.18].forEach((t) => {
      const o = ctx.createOscillator(); const g = ctx.createGain();
      o.frequency.value = 880; g.gain.setValueAtTime(0.0001, ctx.currentTime + t);
      g.gain.exponentialRampToValueAtTime(0.25, ctx.currentTime + t + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + t + 0.15);
      o.connect(g).connect(ctx.destination); o.start(ctx.currentTime + t); o.stop(ctx.currentTime + t + 0.16);
    });
  } catch { /* garsas nebūtinas */ }
  if (document.hidden && "Notification" in window && Notification.permission === "granted") {
    try { new Notification("Robotas laukia jūsų", { body: tekstas, icon: "./ikona.ico" }); } catch { /* nebūtina */ }
  }
  let k = 0; clearInterval(demesio.l);
  demesio.l = setInterval(() => { document.title = k++ % 2 ? "Registratorius" : "● Robotas laukia"; if (k > 12 || !B.klausimas) { clearInterval(demesio.l); document.title = "Registratorius"; } }, 800);
}
if ("Notification" in window && Notification.permission === "default") {
  document.addEventListener("click", () => Notification.requestPermission().catch(() => {}), { once: true });
}

// ---------- profilis ----------
let profilioDuom = {};
async function profilisRodyti() {
  try { profilioDuom = await api("profilis"); } catch { return; }
  $("pr-vardas").textContent = profilioDuom.vardas || "Jūsų vardas";
  const foto = profilioDuom.nuotrauka ? `url("/api/profilis/nuotrauka?${Date.now()}")` : "";
  for (const id of ["avatar", "pr-foto"]) {
    $(id).style.backgroundImage = foto; $(id).classList.toggle("foto", !!foto);
  }
}
function profilisIPapildyma() {
  $("pr-in-vardas").value = profilioDuom.vardas || "";
}
$("pr-ikelti").onclick = () => $("pr-failas").click();
$("pr-failas").addEventListener("change", (ev) => {
  const f = ev.target.files[0]; ev.target.value = "";
  if (f) apkirpti(f);
});

// nuotraukos apkirpimas: tempiama pele, mastelis – slankikliu arba pelės ratuku
const K = { img: null, mast: 1, min: 1, x: 0, y: 0, V: 300 };
function apkirpti(failas) {
  const img = new Image();
  img.onload = () => {
    K.img = img;
    K.V = $("crop-vp").clientWidth || 300;
    K.min = Math.max(K.V / img.width, K.V / img.height);
    K.mast = K.min;
    K.x = (K.V - img.width * K.mast) / 2; K.y = (K.V - img.height * K.mast) / 2;
    $("crop-img").src = img.src;
    $("crop-zoom").value = 0;
    kirpimoVaizdas();
  };
  img.onerror = () => toast("Netinkamas paveikslėlis", true);
  img.src = URL.createObjectURL(failas);
  $("crop").hidden = false;
}
function riboti() {
  const w = K.img.width * K.mast, h = K.img.height * K.mast;
  K.x = Math.min(0, Math.max(K.V - w, K.x)); K.y = Math.min(0, Math.max(K.V - h, K.y));
}
function kirpimoVaizdas() {
  riboti();
  const el = $("crop-img");
  el.style.width = `${K.img.width * K.mast}px`; el.style.height = `${K.img.height * K.mast}px`;
  el.style.transform = `translate(${K.x}px, ${K.y}px)`;
}
function mastelis(naujas, cx = K.V / 2, cy = K.V / 2) {
  naujas = Math.min(K.min * 5, Math.max(K.min, naujas));
  K.x = cx - (cx - K.x) * (naujas / K.mast); K.y = cy - (cy - K.y) * (naujas / K.mast);
  K.mast = naujas;
  $("crop-zoom").value = Math.round(Math.log(K.mast / K.min) / Math.log(5) * 100);
  kirpimoVaizdas();
}
$("crop-zoom").addEventListener("input", (ev) => mastelis(K.min * 5 ** (ev.target.value / 100)));
$("crop-vp").addEventListener("wheel", (ev) => {
  ev.preventDefault();
  const r = $("crop-vp").getBoundingClientRect();
  mastelis(K.mast * (ev.deltaY < 0 ? 1.1 : 1 / 1.1), ev.clientX - r.left, ev.clientY - r.top);
}, { passive: false });
$("crop-vp").addEventListener("pointerdown", (ev) => {
  const vp = $("crop-vp"); vp.setPointerCapture(ev.pointerId);
  const pr = { x: ev.clientX - K.x, y: ev.clientY - K.y };
  vp.classList.add("drag");
  const judeti = (e) => { K.x = e.clientX - pr.x; K.y = e.clientY - pr.y; kirpimoVaizdas(); };
  const baigti = () => { vp.classList.remove("drag"); vp.removeEventListener("pointermove", judeti); vp.removeEventListener("pointerup", baigti); };
  vp.addEventListener("pointermove", judeti); vp.addEventListener("pointerup", baigti);
});
$("crop-atsaukti").onclick = () => { $("crop").hidden = true; };
$("crop-saugoti").onclick = async () => {
  const c = document.createElement("canvas"); c.width = 400; c.height = 400;
  const dydis = K.V / K.mast;
  c.getContext("2d").drawImage(K.img, -K.x / K.mast, -K.y / K.mast, dydis, dydis, 0, 0, 400, 400);
  try {
    await api("profilis", { nuotrauka: c.toDataURL("image/jpeg", 0.9) });
    $("crop").hidden = true; await profilisRodyti(); toast("Nuotrauka išsaugota");
  } catch (e) { toast(e.message, true); }
};
$("pr-salinti").onclick = async () => { await api("profilis", { nuotrauka: "" }); profilisRodyti(); };
$("pr-saugoti").onclick = async () => {
  try { await api("profilis", { vardas: $("pr-in-vardas").value }); await profilisRodyti(); toast("Profilis išsaugotas"); }
  catch (e) { toast(e.message, true); }
};

// ---------- CoC sandėlio duomenys (ta pati naršyklės atmintis) ----------
async function cocIrasai() {
  try {
    if (indexedDB.databases && !(await indexedDB.databases()).some((d) => d.name === "coc-sandelis")) return [];
    const db = await new Promise((ok, ne) => { const q = indexedDB.open("coc-sandelis"); q.onsuccess = () => ok(q.result); q.onerror = () => ne(q.error); });
    if (!db.objectStoreNames.contains("records")) { db.close(); return []; }
    const visi = await new Promise((ok, ne) => { const q = db.transaction("records").objectStore("records").getAll(); q.onsuccess = () => ok(q.result); q.onerror = () => ne(q.error); });
    db.close();
    return visi;
  } catch { return []; }
}
async function cocPdf(id) {
  const db = await new Promise((ok, ne) => { const q = indexedDB.open("coc-sandelis"); q.onsuccess = () => ok(q.result); q.onerror = () => ne(q.error); });
  try {
    return await new Promise((ok, ne) => { const q = db.transaction("pdfs").objectStore("pdfs").get(id); q.onsuccess = () => ok(q.result); q.onerror = () => ne(q.error); });
  } finally { db.close(); }
}
async function cocSkaicius() {
  const visi = await cocIrasai();
  const turimi = visi.filter((r) => r.status === "turimas").length;
  $("nav-coc").textContent = turimi || "";
}

// ---------- VIN paieška ----------
const cocAplankas = (r) => String(r.folder || "").trim() || r.model || "—";
function atvertiPaieska() {
  $("paieska").hidden = false; $("paieska-q").focus(); $("paieska-q").select();
}
$("paieska-atidaryti").onclick = atvertiPaieska;
$("paieska").addEventListener("click", (ev) => { if (ev.target.id === "paieska") $("paieska").hidden = true; });
document.addEventListener("keydown", (ev) => {
  if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "k") { ev.preventDefault(); atvertiPaieska(); }
  else if (ev.key === "Escape") { $("paieska").hidden = true; $("excel-menu").hidden = true; $("ivedimas").hidden = true; }
});
let paieskosLaikas;
$("paieska-q").addEventListener("input", () => { clearTimeout(paieskosLaikas); paieskosLaikas = setTimeout(ieskoti, 250); });

async function ieskoti() {
  const q = $("paieska-q").value.toUpperCase().replace(/[^A-Z0-9]/g, "");
  const out = $("paieska-r");
  if (q.length < 4) { out.innerHTML = `<p class="muted hint">Įveskite bent 4 simbolius.</p>`; return; }
  let robotui = { masinos: [] };
  try { robotui = await api(`v/vin?q=${encodeURIComponent(q)}`); } catch { /* tik CoC */ }
  const coc = (await cocIrasai()).filter((r) => { const v = String(r.vin || "").toUpperCase(); return v.endsWith(q) || (q.length >= 6 && v.includes(q)); });
  const pagal = new Map();
  for (const m of robotui.masinos) pagal.set(m.vin, { vin: m.vin, robotas: m, coc: [] });
  for (const r of coc) { const v = String(r.vin).toUpperCase(); if (!pagal.has(v)) pagal.set(v, { vin: v, robotas: null, coc: [] }); pagal.get(v).coc.push(r); }
  const visi = [...pagal.values()];
  if ($("paieska-q").value.toUpperCase().replace(/[^A-Z0-9]/g, "") !== q) return;
  if (!visi.length) { out.innerHTML = `<p class="muted hint">Nieko nerasta pagal „${esc(q)}“.</p>`; return; }
  out.innerHTML = visi.length > 1 && visi.length <= 30
    ? `<p class="muted hint">Rasta: ${visi.length}</p>${visi.map(vinKortele).join("")}`
    : visi.slice(0, 30).map(vinKortele).join("");
}

function vinKortele(x) {
  const coc = x.coc.slice().sort((a, b) => String(b.added || "").localeCompare(String(a.added || "")))[0];
  const rob = x.robotas || { excel: [], pdi: [], failai: [], zingsniai: "" };
  const ex = rob.excel[0];
  const modelis = coc ? [coc.make, coc.model].filter(Boolean).join(" ") : "";
  const numeris = ex?.numeris || "";
  let cocBox;
  if (!coc) cocBox = `<div class="big">Nėra sandėlyje</div><p>Šio VIN CoC neįkeltas</p>`;
  else if (coc.status === "atiduotas") cocBox = `<div class="big">Atiduotas</div><p>${esc(coc.given_date || "")}${coc.given_to ? ` – ${esc(coc.given_to)}` : ""}</p>`;
  else cocBox = `<div class="big">${coc.status === "turimas" ? "Guli" : "Tikrinamas"}: ${esc(cocAplankas(coc))}</div><p>${coc.binder ? `Aplanko kodas <b>${esc(coc.binder)}</b> · ` : ""}įkeltas ${esc(String(coc.added || "").slice(0, 10))}</p>`;
  const [cls, pav] = ex ? (ZYMOS[ex.zyma] || ["", ex.zyma]) : ["", ""];
  const garBox = ex
    ? `<div class="big"><span class="pill ${cls}">${esc(pav)}</span></div><p>${esc(ex.saltinis)}, ${ex.eilute} eil. · kodas <span class="mono">${esc(ex.kodas)}</span></p><p>PDI ${esc(ex.pdi || "—")} · tech. pradžia ${esc(ex.tech || "—")}</p>${rob.zingsniai ? `<p>${esc(rob.zingsniai)}</p>` : ""}${ex.busena ? `<p>${esc(ex.busena)}</p>` : ""}`
    : `<div class="big">Nėra Excel'yje</div><p>Roboto Excel ir partijose nerasta</p>`;
  const failai = [...rob.pdi.map((f) => ({ pav: `PDI lapas ${f.data}`, kelias: f.kelias })), ...rob.failai.map((f) => ({ pav: `${f.pavadinimas} ${f.data}`, kelias: f.kelias }))];
  return `<div class="vin-card">
    <h4>${esc(x.vin)}</h4>
    <p class="vin-sub">${esc([modelis, numeris, coc?.coc?.colour].filter(Boolean).join(" · ") || "—")}</p>
    <div class="vin-grid">
      <div class="vin-box"><small>CoC</small>${cocBox}${coc ? `<div class="row-btns"><button class="btn sm" data-coc-pdf="${esc(coc.id)}"><svg><use href="#i-file"/></svg>Atidaryti CoC</button></div>` : ""}</div>
      <div class="vin-box"><small>Garantija</small>${garBox}</div>
      <div class="vin-box wide"><small>Failai</small>${failai.length ? `<div class="vin-files">${failai.map((f) => `<button data-failas="${esc(f.kelias)}"><svg><use href="#i-file"/></svg>${esc(f.pav)}</button>`).join("")}</div>` : `<p>PDI lapų ir sertifikatų nerasta</p>`}</div>
    </div></div>`;
}
$("paieska-r").addEventListener("click", async (ev) => {
  const f = ev.target.closest("[data-failas]");
  const c = ev.target.closest("[data-coc-pdf]");
  try {
    if (f) await api("atidaryti_faila", { kelias: f.dataset.failas });
    if (c) {
      const baitai = await cocPdf(c.dataset.cocPdf);
      if (!baitai) return toast("PDF nerastas", true);
      window.open(URL.createObjectURL(new Blob([baitai], { type: "application/pdf" })), "_blank");
    }
  } catch (e) { toast(e.message, true); }
});

// ---------- Excel meniu ----------
$("excel-chip").addEventListener("click", (ev) => { ev.stopPropagation(); $("excel-menu").hidden = !$("excel-menu").hidden; });
document.addEventListener("click", (ev) => { if (!ev.target.closest(".excel-box")) $("excel-menu").hidden = true; });
$("excel-menu").addEventListener("click", () => { $("excel-menu").hidden = true; });

// ---------- Atsarginė kopija (kasdien) ----------
async function kopija(priverstinai = false) {
  const mini = $("backup-mini");
  try {
    const b = await api("kopija");
    if (!priverstinai && b.paskutine.startsWith(b.siandien)) { rodytiKopija(b); return; }
    $("backup-mini-t").textContent = "Daroma kopija…";
    // Miniatiūros (thumb) ir kiti dideli laukai kopijai nereikalingi – be jų sąrašas mažas.
    const irasai = (await cocIrasai()).map((r) => Object.fromEntries(Object.entries(r).filter(([k, v]) =>
      k !== "thumb" && k !== "snippets" && !(typeof v === "string" && v.length > 20000))));
    if (irasai.length) {
      const DALIS = 200;
      for (let i = 0; i < irasai.length; i += DALIS) {
        await api("kopija/coc", { records: irasai.slice(i, i + DALIS), nuo: i, viso: irasai.length });
      }
      const yra = new Set(b.coc_pdf);
      let nepavyko = 0;
      for (const r of irasai) {
        if (yra.has(r.id)) continue;
        const baitai = await cocPdf(r.id);
        if (!baitai) continue;
        try {
          const ats = await fetch(`/api/kopija/coc_pdf/${encodeURIComponent(r.id)}`, { method: "POST", headers: { "X-Registratorius": "1", "Content-Type": "application/pdf" }, body: baitai });
          if (!ats.ok) nepavyko += 1;
        } catch { nepavyko += 1; }
      }
      if (nepavyko) throw new Error(`Nepavyko nukopijuoti ${nepavyko} CoC PDF – bus bandoma dar kartą.`);
    }
    rodytiKopija(await api("kopija/robotas", {}));
    if (priverstinai) toast("Atsarginė kopija padaryta");
  } catch (e) {
    mini.className = "backup-mini bad"; $("backup-mini-t").textContent = "Kopija nepavyko";
    if (priverstinai) toast(e.message, true);
  }
}
function rodytiKopija(b) {
  $("backup-mini").className = `backup-mini ${b.paskutine ? "ok" : "bad"}`;
  $("backup-mini-t").textContent = b.paskutine ? `Kopija ${b.paskutine.slice(5)}` : "Kopijos dar nėra";
  $("kopija-info").textContent = `Kasdien automatiškai: roboto Excel, nustatymai, profilis ir CoC sandėlis su PDF. Paskutinė: ${b.paskutine || "dar nedaryta"} · ${b.aplankas}`;
  kopija.aplankas = b.aplankas;
}
$("kopija-dabar").onclick = () => kopija(true);
$("kopija-aplankas").onclick = () => api("aplankas", { kas: "kopijos" }).catch((e) => toast(e.message, true));

// ---------- Mašinos ----------
const M = { eilutes: [], filtras: "visos", pazymetos: new Set() };
const ZYMOS = {
  paruosta: ["", "Paruošta"], perspejimas: ["warn", "Verta pažiūrėti"], blokuota: ["bad", "Nebus daroma"],
  atlikta: ["ok", "Atlikta"], akumas: ["warn", "Akumuliatorius"], klaida: ["bad", "Klaida"], nuspalvinta: ["info", "Atidėta"],
  dirbama: ["run", "Dirbama…"],
};
const rezimai = () => ({ zingsniais: $("m-zingsniais").checked, bandymas: $("m-bandymas").checked, perziura: $("m-perziura").checked });

async function masinos(tyliai = false) {
  try {
    const r = await api(`v/masinos?bandymas=${$("m-bandymas").checked ? 1 : 0}`);
    $("excel-vardas").textContent = r.excel_pavadinimas; $("excel-kelias").textContent = r.excel; $("excel-chip").title = r.excel; $("excel-menu-kelias").textContent = r.excel;
    M.eilutes = r.eilutes; M.klaida = r.klaida; M.patarimas = r.patarimas || "";
    piestiLentele();
    const paruosta = M.eilutes.filter((e) => ["paruosta", "perspejimas"].includes(e.zyma)).length;
    $("nav-masinos").textContent = paruosta || ""; $("nav-masinos").classList.toggle("hot", paruosta > 0);
  } catch (e) { if (!tyliai) toast(e.message, true); }
}

function grupe(e) {
  if (e.zyma === "atlikta") return "atlikta";
  if (["blokuota", "klaida", "akumas"].includes(e.zyma)) return "klaida";
  if (["paruosta", "perspejimas"].includes(e.zyma)) return "paruosta";
  return "kita";
}

function piestiLentele() {
  const sk = { visos: M.eilutes.length, paruosta: 0, klaida: 0, atlikta: 0 };
  M.eilutes.forEach((e) => { const g = grupe(e); if (g in sk) sk[g] += 1; });
  for (const k in sk) $(`f-${k}`).textContent = sk[k];
  const rodomos = M.eilutes.filter((e) => M.filtras === "visos" || grupe(e) === M.filtras);
  const tuscia = $("tuscia");
  if (M.klaida || !rodomos.length) {
    tuscia.hidden = false;
    tuscia.innerHTML = M.klaida ? `<b>${esc(M.klaida)}</b>Nustatymuose pasirinkite Excel failą arba uždarykite jį, jei atidarytas.`
      : M.eilutes.length ? "<b>Šiame filtre mašinų nėra</b>" : `<b>Excel'yje mašinų nerasta</b>${esc(M.patarimas || "Patikrinkite stulpelius ir lapą Nustatymuose.")}<div class="row-btns" style="justify-content:center;margin-top:16px"><button class="btn primary" data-veiksmas="ivesti"><svg><use href="#i-plus"/></svg>Įvesti mašinas čia</button></div>`;
  } else tuscia.hidden = true;
  $("lentele").innerHTML = rodomos.map((e) => {
    const [cls, pav] = ZYMOS[e.zyma] || ["", e.zyma];
    const sub = [e.tekstas, e.padaryta && `${e.padaryta} – bus tęsiama`].filter(Boolean).join(" · ");
    return `<tr data-eil="${e.eilute}" class="${M.pazymetos.has(e.eilute) ? "sel" : ""}${e.zyma === "dirbama" ? " run" : ""}">
      <td class="c-chk"><input type="checkbox" ${M.pazymetos.has(e.eilute) ? "checked" : ""}></td>
      <td>${e.eilute}</td><td class="mono">${esc(e.vin)}</td><td class="mono">${e.kodas.some(Boolean) ? esc(e.kodas.join("-")) : "—"}</td>
      <td>${esc(e.pdi || "—")}</td><td>${esc(e.tech || "—")}</td><td class="mono">${esc(e.numeris)}</td>
      <td class="st"><span class="pill ${cls}">${pav}</span>${sub ? `<small>${esc(sub)}</small>` : ""}</td></tr>`;
  }).join("");
  pazymejimas();
}

function atnaujintiEilute(iv) {
  const e = M.eilutes.find((x) => x.eilute === iv.eilute);
  if (!e) return;
  e.zyma = iv.zyma || "paruosta"; e.tekstas = iv.tekstas; e.padaryta = "";
  piestiLentele();
  const tr = document.querySelector(`tr[data-eil="${iv.eilute}"]`);
  if (tr && iv.zyma === "dirbama") tr.scrollIntoView({ block: "nearest" });
}

function pazymejimas() {
  const n = M.pazymetos.size;
  $("selection").hidden = !n;
  $("sel-kiek").textContent = `${n} pažymėta`;
  $("chk-visi").checked = n && n === M.eilutes.length;
}

$("lentele").addEventListener("click", (ev) => {
  const tr = ev.target.closest("tr[data-eil]");
  if (!tr) return;
  const eil = Number(tr.dataset.eil);
  if (ev.target.type === "checkbox") {
    ev.target.checked ? M.pazymetos.add(eil) : M.pazymetos.delete(eil);
    tr.classList.toggle("sel", ev.target.checked); pazymejimas();
  } else atvertiMasina(eil);
});
$("chk-visi").addEventListener("change", (ev) => {
  M.pazymetos = ev.target.checked ? new Set(M.eilutes.map((e) => e.eilute)) : new Set();
  piestiLentele();
});
$("filtrai").addEventListener("click", (ev) => {
  const b = ev.target.closest("button[data-f]");
  if (!b) return;
  M.filtras = b.dataset.f;
  $("filtrai").querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
  piestiLentele();
});
for (const id of ["m-zingsniais", "m-pazymetos", "m-perziura", "m-bandymas"]) {
  // Peržiūra ir Bandymas paslėpti – visada išjungti (kad neliktų įjungti nematomai)
  $(id).checked = ["m-perziura", "m-bandymas"].includes(id) ? false : saug.get(id, false);
  $(id).addEventListener("change", () => { saug.set(id, $(id).checked); if (id === "m-bandymas") { $("b-kopija").hidden = !$(id).checked; masinos(); } });
}
$("b-kopija").hidden = !$("m-bandymas").checked;
// eigos skydelis: suskleidžiamas; dirbant robotui – išsiskleidžia pats
function eigaSuskleista(taip, saugoti = true) {
  document.querySelector(".work").classList.toggle("suskleista", taip);
  if (!taip) $("eiga-nauja").hidden = true;
  if (saugoti) saug.set("eiga-suskleista", taip);
}
$("eiga-suskleisti").onclick = () => eigaSuskleista(true);
$("eiga-isskleisti").onclick = () => eigaSuskleista(false);
eigaSuskleista(saug.get("eiga-suskleista", false), false);
$("valyti-zurnala").onclick = () => { $("zurnalas").innerHTML = ""; };

// mašinos langelis
let atvira = null;
function atvertiMasina(eil) {
  const e = M.eilutes.find((x) => x.eilute === eil);
  if (!e) return;
  atvira = e;
  const [cls, pav] = ZYMOS[e.zyma] || ["", e.zyma];
  $("dr-title").textContent = `${e.numeris || "Mašina"} · ${eil} eil.`;
  $("dr-pill").className = `pill ${cls}`; $("dr-pill").textContent = pav;
  $("dr-text").textContent = [e.tekstas, e.padaryta].filter(Boolean).join(" · ");
  $("dr-vin").value = e.vin; [$("dr-k1").value, $("dr-k2").value, $("dr-k3").value] = e.kodas;
  $("dr-pdi").value = e.pdi; $("dr-tech").value = e.tech; $("dr-nr").value = e.numeris;
  $("drawer").hidden = false;
}
$("dr-x").onclick = () => { $("drawer").hidden = true; };
$("drawer").addEventListener("click", (ev) => { if (ev.target.id === "drawer") $("drawer").hidden = true; });
$("dr-save").onclick = async () => {
  const naujos = { vin: $("dr-vin").value, kodas1: $("dr-k1").value, kodas2: $("dr-k2").value, kodas3: $("dr-k3").value,
    pdi: $("dr-pdi").value, tech: $("dr-tech").value, numeris: $("dr-nr").value };
  const senos = { vin: atvira.vin, kodas1: atvira.kodas[0], kodas2: atvira.kodas[1], kodas3: atvira.kodas[2],
    pdi: atvira.pdi, tech: atvira.tech, numeris: atvira.numeris };
  const pakeista = Object.fromEntries(Object.entries(naujos).filter(([k, x]) => x.trim().toUpperCase() !== String(senos[k]).toUpperCase()));
  if (!Object.keys(pakeista).length) { $("drawer").hidden = true; return; }
  try { await v("taisyti", { eilute: atvira.eilute, reiksmes: pakeista, bandymas: $("m-bandymas").checked }); toast("Išsaugota į Excel"); $("drawer").hidden = true; masinos(); }
  catch (e) { toast(e.message, true); }
};
document.querySelectorAll("[data-dr]").forEach((b) => b.addEventListener("click", () => eiluciuVeiksmas(b.dataset.dr, [atvira.eilute])));

async function eiluciuVeiksmas(kas, eilutes) {
  if (!eilutes.length) return;
  try {
    if (kas === "tesk") {
      await v("tesk_nuo_sustojimo", { eilutes, bandymas: $("m-bandymas").checked });
      toast(`${eilutes.length} eil. bus tęsiamos nuo ten, kur sustojo`);
    } else if (kas === "is-naujo") {
      if (!await klausti("Daryti iš naujo?", `Nuo ${eilutes.length} eil. bus nuimta spalva ir robotas jas darys <b>nuo pradžių</b> (visi žingsniai).`, { taip: "Daryti iš naujo" })) return;
      await v("is_naujo", { eilutes, bandymas: $("m-bandymas").checked });
      toast("Spalva nuimta");
    } else if (kas === "spausdinti") {
      if (!await klausti("Atspausdinti dar kartą?", `Pažymėtų mašinų jau atsiųsti PDF bus atspausdinti pagal spausdinimo planą.`, { taip: "Spausdinti" })) return;
      const r = await v("spausdinti", { eilutes, bandymas: $("m-bandymas").checked });
      toast(`Spausdinama lapų: ${r.lapu}`);
    }
    $("drawer").hidden = true; M.pazymetos.clear(); masinos();
  } catch (e) { toast(e.message, true); }
}

// ---------- veiksmai (data-veiksmas) ----------
const VEIKSMAI = {
  ivesti() { atvertiIvedima(); },
  async pradeti() {
    const r = rezimai();
    const eilutes = $("m-pazymetos").checked ? [...M.pazymetos] : [];
    if ($("m-pazymetos").checked && !eilutes.length) return toast("Pažymėkite eilutes, kurias daryti", true);
    const paruosta = M.eilutes.filter((e) => grupe(e) === "paruosta" && e.zyma !== "blokuota" && (!eilutes.length || eilutes.includes(e.eilute))).length;
    const kur = r.bandymas ? "BANDYMO eNEWS (be B2B)" : r.perziura ? "tikrame eNEWS PERŽIŪROS režimu – nieko neišsaugos" : "<b>TIKRAME eNEWS</b> – bus įvesta ir atspausdinta";
    if (!await klausti("Pradėti?", `Robotas dirbs ${kur}.\nMašinų: <b>${paruosta}</b>${r.zingsniais ? "\nŽingsniais – prieš kiekvieną veiksmą lauks „Tęsti“." : ""}`, { taip: "Pradėti" })) return;
    try { await v("pradeti", { ...r, eilutes }); toast("Robotas pradėjo – atsidarys naršyklė"); }
    catch (e) { pranesti("Negalima pradėti", esc(e.message)); }
  },
  async patikra() {
    try {
      const r = await v("patikra", { bandymas: $("m-bandymas").checked });
      const sar = r.aplinka.length ? `<ul>${r.aplinka.map((x) => `<li>${x.lygis === "klaida" ? "✖" : "!"} ${esc(x.tekstas)}</li>`).join("")}</ul>` : "✔ Kompiuteris paruoštas: Excel, naršyklė, spausdintuvai.";
      pranesti(r.galima ? "Viskas paruošta" : "Yra ką sutvarkyti", `${sar}\nParuoštų mašinų: <b>${r.paruosta}</b>, su klaidomis: <b>${r.blokuota}</b>.`);
    } catch (e) { pranesti("Patikra", esc(e.message)); }
  },
  testi: () => v("testi"),
  async stabdyti() { if (await klausti("Stabdyti robotą?", "Dabartinė mašina nebus baigta ir liks nenuspalvinta – kitą kartą robotas ją tęs.", { taip: "Stabdyti", pavojinga: true })) await v("stabdyti"); },
  async raudonos() {
    const r = await v("raudonos", { bandymas: $("m-bandymas").checked });
    if (!r.eilutes.length) return toast("Raudonų eilučių nėra");
    if (await klausti("Pakartoti raudonas?", `Raudonų eilučių: <b>${r.eilutes.length}</b>. Robotas jas tęs nuo ten, kur sustojo.\n(Oranžinės – blogas akumuliatorius – lieka.)`)) eiluciuVeiksmas("tesk", r.eilutes);
  },
  async diagnostika() { if (await klausti("Diagnostika", "Eikite per eNEWS langus ir kiekviename spauskite „Tęsti“ – robotas išsaugos jų kopijas. Baigę – „Stabdyti“.", { taip: "Pradėti" })) v("diagnostika").catch((e) => toast(e.message, true)); },
  tesk: () => eiluciuVeiksmas("tesk", [...M.pazymetos]),
  "is-naujo": () => eiluciuVeiksmas("is-naujo", [...M.pazymetos]),
  spausdinti: () => eiluciuVeiksmas("spausdinti", [...M.pazymetos]),
  atzymeti() { M.pazymetos.clear(); piestiLentele(); },
  async "bandymo-kopija"() { await v("bandymo_kopija"); toast("Nauja bandymo Excel kopija"); masinos(); },
  perskaityti: () => masinos(),
  async "atidaryti-excel"() { try { await v("atidaryti_excel", { bandymas: $("m-bandymas").checked }); toast("Pataisę – išsaugokite, uždarykite ir spauskite ↻"); } catch (e) { toast(e.message, true); } },
  async "pasirinkti-excel"() {
    const r = await v("pasirinkti_excel");
    if (!r.kelias) return;
    await v("nustatymai", { reiksmes: { EXCEL_FAILAS: r.kelias } });
    toast("Excel pakeistas"); nust.reiksmes = null; masinos(); if (location.hash === "#nustatymai") nustatymai();
  },
  async pamirsti() {
    if (!await klausti("Pamiršti B2B prisijungimą?", "Kitą kartą robotas paprašys prisijungti iš naujo – galėsite kita paskyra.", { taip: "Pamiršti", pavojinga: true })) return;
    try { await v("pamirsti_prisijungima"); toast("Prisijungimas pamirštas"); } catch (e) { toast(e.message, true); }
  },
};
document.addEventListener("click", async (ev) => {
  const b = ev.target.closest("[data-veiksmas]");
  const a = ev.target.closest("[data-aplankas]");
  const s = ev.target.closest("[data-senas]");
  try {
    if (b && VEIKSMAI[b.dataset.veiksmas]) await VEIKSMAI[b.dataset.veiksmas]();
    else if (a) await api("aplankas", { kas: a.dataset.aplankas });
    else if (s) { await api("robotas", { skirtukas: s.dataset.senas }); toast("Atidaromas senas langas…"); }
  } catch (e) { toast(e.message, true); }
});

// ---------- PDI lapai ----------
let pdiLaikas;
async function pdiInfo() {
  try {
    const r = await v("pdi_info", { tekstas: $("pdi-vinai").value, bandymas: $("m-bandymas").checked });
    const jau = Object.keys(r.jau).length;
    $("pdi-kiek").textContent = r.vinai.length; $("pdi-kart").textContent = r.kartojasi; $("pdi-jau").textContent = jau;
    $("pdi-nauji").textContent = $("pdi-praleisti").checked ? r.vinai.length - jau : r.vinai.length;
    $("pdi-failai").innerHTML = r.siandien.map((f) => `<li><span class="mono">${esc(f.vardas.replace(/^PDI_|\.pdf$/g, ""))}</span><small>${esc(f.laikas)}</small></li>`).join("");
    $("pdi-failai").hidden = !r.siandien.length; $("pdi-tuscia").hidden = !!r.siandien.length;
    $("pdi-siandien-kiek").textContent = r.siandien.length ? `${r.siandien.length} lap.` : "";
    $("pdi-aplankas").textContent = r.aplankas;
    $("nav-pdi").textContent = r.siandien.length || "";
  } catch { /* nieko */ }
}
$("pdi-vinai").value = saug.get("pdi-vinai", "");
$("pdi-vinai").addEventListener("input", () => { saug.set("pdi-vinai", $("pdi-vinai").value); clearTimeout(pdiLaikas); pdiLaikas = setTimeout(pdiInfo, 300); });
$("pdi-praleisti").addEventListener("change", pdiInfo);
$("pdi-valyti").onclick = () => { $("pdi-vinai").value = ""; saug.set("pdi-vinai", ""); pdiInfo(); };
$("pdi-iklijuoti").onclick = async () => {
  try { const t = await navigator.clipboard.readText(); $("pdi-vinai").value += ($("pdi-vinai").value ? "\n" : "") + t; $("pdi-vinai").dispatchEvent(new Event("input")); }
  catch { toast("Įklijuokite Ctrl+V į laukelį", true); }
};
$("pdi-excel").onclick = async () => {
  try {
    const r = await v("pdi_is_excel");
    if (!r.vinai.length) return;
    $("pdi-vinai").value += ($("pdi-vinai").value ? "\n" : "") + r.vinai.join("\n");
    $("pdi-vinai").dispatchEvent(new Event("input")); toast(`Paimta VIN: ${r.vinai.length}`);
  } catch (e) { toast(e.message, true); }
};
$("pdi-start").onclick = async () => {
  const n = Number($("pdi-nauji").textContent);
  if (!n) return toast("Nėra ką daryti – įklijuokite VIN", true);
  const bandymas = $("m-bandymas").checked;
  if (!await klausti("Atsisiųsti PDI lapus?", `${n} PDI lap. iš ${bandymas ? "BANDYMO eNEWS" : "<b>TIKRO eNEWS</b>"}.\nKiekvienam bus pažymėta VEIKIMAS ir paspausta „Išsaugoti ir spausdinti“.`, { taip: "Pradėti" })) return;
  try {
    await v("pdi_pradeti", { tekstas: $("pdi-vinai").value, praleisti: $("pdi-praleisti").checked, zingsniais: $("pdi-zingsniais").checked, bandymas });
    toast("Pradėta – atsidarys naršyklė");
  } catch (e) { pranesti("Negalima pradėti", esc(e.message)); }
};

// ---------- Nustatymai ----------
const nust = { reiksmes: null, pradines: null };
async function nustatymai() {
  try {
    const r = await api("v/nustatymai");
    nust.reiksmes = structuredClone(r.reiksmes); nust.pradines = structuredClone(r.reiksmes); nust.info = r;
    for (const sel of document.querySelectorAll("select[data-k]")) {
      const dab = r.reiksmes[sel.dataset.k] || "";
      const sar = [...new Set([...(sel.dataset.k === "SPAUSDINTUVAS_PAPRASTAS" ? [""] : []), ...r.spausdintuvai, dab])];
      sel.innerHTML = sar.map((x) => `<option value="${esc(x)}">${esc(x || "Windows numatytasis")}</option>`).join("");
    }
    $("st-lipnus").textContent = r.spausdinimas.lipnus.busena; $("st-paprastas").textContent = r.spausdinimas.paprastas.busena;
    $("tekstai").innerHTML = Object.entries(r.tekstu_pavadinimai).map(([k, pav]) => `<label>${esc(pav)}<input class="in" data-t="${k}"></label>`).join("");
    pildyti();
  } catch (e) { toast(e.message, true); }
}
function pildyti() {
  const r = nust.reiksmes;
  $("v-excel").textContent = r.EXCEL_FAILAS;
  document.querySelectorAll("[data-k]").forEach((el) => {
    const x = r[el.dataset.k];
    if (el.classList.contains("seg")) el.querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.v === String(x).trim()));
    else if (el.type === "checkbox") el.checked = !!x;
    else el.value = Array.isArray(x) ? x.join(", ") : (x ?? "");
  });
  document.querySelectorAll("[data-t]").forEach((el) => { el.value = r.TEKSTAI[el.dataset.t] ?? ""; });
  pakeitimai();
}
function pakeitimai() { $("savebar").hidden = JSON.stringify(nust.reiksmes) === JSON.stringify(nust.pradines); }
document.querySelector(".s-body").addEventListener("input", (ev) => {
  const el = ev.target;
  if (!nust.reiksmes) return;
  if (el.dataset.k) nust.reiksmes[el.dataset.k] = el.type === "checkbox" ? el.checked : el.dataset.k === "STULP_KODAS" ? el.value.split(",").map((x) => x.trim()) : el.value;
  if (el.dataset.t) nust.reiksmes.TEKSTAI[el.dataset.t] = el.value;
  pakeitimai();
});
document.querySelector(".s-body").addEventListener("change", (ev) => ev.target.dispatchEvent(new Event("input", { bubbles: true })));
document.querySelectorAll(".seg[data-k]").forEach((seg) => seg.addEventListener("click", (ev) => {
  const b = ev.target.closest("button"); if (!b) return;
  nust.reiksmes[seg.dataset.k] = b.dataset.v;
  seg.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b)); pakeitimai();
}));
$("atsaukti").onclick = () => { nust.reiksmes = structuredClone(nust.pradines); pildyti(); };
$("issaugoti").onclick = async () => {
  try { await v("nustatymai", { reiksmes: nust.reiksmes }); nust.pradines = structuredClone(nust.reiksmes); pakeitimai(); spausdRodyti(nust.reiksmes.SPAUSDINIMO_PLANAS); toast("Nustatymai išsaugoti"); }
  catch (e) { toast(e.message, true); }
};
$("tekstai-atstatyti").onclick = () => { nust.reiksmes.TEKSTAI = structuredClone(nust.info.numatytieji_tekstai); pildyti(); };
$("subnav").addEventListener("click", (ev) => {
  const a = ev.target.closest("a[data-s]"); if (!a) return;
  $("subnav").querySelectorAll("a").forEach((x) => x.classList.toggle("on", x === a));
  document.querySelectorAll(".s-sec").forEach((s) => s.classList.toggle("on", s.id === `s-${a.dataset.s}`));
});
document.querySelectorAll("[data-sp]").forEach((b) => b.addEventListener("click", async () => {
  const rusis = b.dataset.r;
  try {
    if (JSON.stringify(nust.reiksmes) !== JSON.stringify(nust.pradines)) await $("issaugoti").onclick();
    if (b.dataset.sp === "bandomasis") {
      if (rusis === "lipnus" && !await klausti("Bandomasis lapas", "Bus atspausdintas vienas lapas ant <b>lipnaus</b> popieriaus.", { taip: "Spausdinti" })) return;
      await v("bandomasis", { rusis }); toast("Siunčiama spausdintuvui…");
    } else if (b.dataset.sp === "grazinti") {
      if (!await klausti("Grąžinti ankstesnes?", `${rusis === "lipnus" ? "Lipnaus" : "Paprasto"} spausdinimo nuostatos bus tokios, kokios buvo prieš paskutinį pakeitimą.`, { taip: "Grąžinti" })) return;
      await v("spausdinimas_grazinti", { rusis }); toast("Grąžinta");
    } else {
      toast("Atsidarys spausdintuvo nuostatų langas (gali būti už šio lango)", false, 6000);
      const r = await v("spausdinimas_nustatyti", { rusis, is_naujo: b.dataset.sp === "is-naujo" });
      toast(r.ok ? "Nuostatos įsimintos" : "Atšaukta");
    }
    nustatymai();
  } catch (e) { toast(e.message, true); }
}));
$("atnaujinti").onclick = async () => {
  const b = $("atnaujinti"); b.disabled = true; $("atn-rez").textContent = "Atnaujinama… (gali užtrukti kelias minutes)";
  try {
    const r = await api("atnaujinti", {});
    if (!r.pakeisti.length) { $("atn-rez").textContent = "Jau naujausia versija."; b.disabled = false; return; }
    $("atn-rez").textContent = `Atnaujinta: ${r.pakeisti.join(", ")}\nPaleidžiama nauja versija…`;
    const sena = (await api("info")).versija;
    await api("perkrauti", {});
    for (let i = 0; i < 60; i += 1) {
      await new Promise((ok) => setTimeout(ok, 1000));
      try { const x = await api("info"); if (x.versija !== sena || i > 8) { location.reload(); return; } } catch { /* dar keliasi */ }
    }
  } catch (e) { $("atn-rez").textContent = `Nepavyko: ${e.message}`; }
  b.disabled = false;
};

// ---------- pradžia ----------
api("info").then((i) => { $("v-versija").textContent = `Registratorius ${i.versija}`; $("v-aplankas").textContent = i.aplankas; }).catch(() => {});
setInterval(() => api("ping").catch(() => {}), 15000);
ivykiai();
profilisRodyti();
cocSkaicius();
setInterval(cocSkaicius, 60000);
setTimeout(() => kopija(), 8000);
setInterval(() => kopija(), 3600000);
rodyti(location.hash.slice(1) || "sandelis");  // atidarius programą – iškart CoC


// ---------- mašinų įvedimas be Excel ----------
const IV = { eilutes: [] };
const VIN17 = /^[A-HJ-NPR-Z0-9]{17}$/;
const DATA_RE = /^(\d{1,2})[.,/-](\d{1,2})$/;
const NR_RE = /^[A-Z]{3}\d{3}$/;
function ivData(x) {
  x = String(x || "").trim();
  let m = x.match(/^(\d{4})-(\d{2})-(\d{2})/); if (m) return `${m[2]}.${m[3]}`;
  m = x.match(/^(\d{1,2})[.,/-](\d{1,2})$/); if (m) return `${m[1].padStart(2, "0")}.${m[2].padStart(2, "0")}`;
  return x;
}
// Viena įklijuota eilutė (iš Excel, laiško ar mano atsiųsto teksto) → laukai.
function ivIsskaidyti(eil) {
  const zod = eil.toUpperCase().split(/[\t;]|\s+/).map((z) => z.replace(/[^A-Z0-9.\-/,]/g, "")).filter(Boolean);
  const r = { vin: "", kodas: "", pdi: "", tech: "", numeris: "" };
  const datos = [], kiti = [];
  let kodas = [];
  for (const z of zod) {
    const be = z.replace(/[^A-Z0-9]/g, "");
    if (!r.vin && be.length === 17 && VIN17.test(be)) r.vin = be;
    else if (DATA_RE.test(z) || /^\d{4}-\d{2}-\d{2}/.test(z)) datos.push(ivData(z));
    else if (/^[A-Z0-9]+(-[A-Z0-9]+){1,3}$/.test(z) && !kodas.length) kodas = z.split("-");
    else if (/^[A-Z0-9]{2,12}$/.test(z) && /\d/.test(z)) kiti.push(z);
  }
  // Numeris – paskutinis „ABC123“ pavidalo žodis; kiti (iki 3) – testo kodo dalys.
  const nrI = kiti.map((z) => NR_RE.test(z)).lastIndexOf(true);
  if (nrI >= 0 && (kodas.length || kiti.length > 1 || /^[A-Z]{3}\d{3}$/.test(kiti[nrI]))) r.numeris = kiti.splice(nrI, 1)[0];
  if (!kodas.length) kodas = kiti.slice(0, 3);
  r.kodas = kodoKauke(kodas.join("")); r.pdi = datos[0] || ""; r.tech = datos[1] || "";
  return r;
}
// Akumuliatoriaus (Midtronics) kodas visada 5-6-5 simboliai – brūkšneliai dedami patys.
const KODO_DALYS = [5, 6, 5];
function kodoKauke(x) {
  const be = String(x || "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 16);
  return [be.slice(0, 5), be.slice(5, 11), be.slice(11, 16)].filter(Boolean).join("-");
}
const kodasGeras = (x) => !x || /^[A-Z0-9]{5}-[A-Z0-9]{6}-[A-Z0-9]{5}$/.test(x);
const ivTuscia = () => ({ vin: "", kodas: "", pdi: "", tech: "", numeris: "", pastaba: "", lygis: "" });
function atvertiIvedima() {
  if (!IV.eilutes.length) IV.eilutes = [ivTuscia()];
  $("iv-excel").textContent = $("excel-vardas").textContent || "";
  $("ivedimas").hidden = false;
  ivPiesti();
  const tuscia = [...document.querySelectorAll("#iv-eilutes input[data-k=vin]")].find((x) => !x.value);
  (tuscia || document.querySelector("#iv-eilutes input"))?.focus();
}
function ivUzbaigti() {
  const pask = IV.eilutes[IV.eilutes.length - 1];
  if (!pask || Object.entries(pask).some(([k, x]) => !["pastaba", "lygis"].includes(k) && x)) IV.eilutes.push(ivTuscia());
}
function ivPiesti() {
  ivUzbaigti();
  $("iv-eilutes").innerHTML = IV.eilutes.map((e, i) => `<tr data-i="${i}">
    <td>${i + 1}</td>
    <td class="c-vin"><input class="in mono${e.vin && !VIN17.test(e.vin) ? " bad" : ""}" data-k="vin" value="${esc(e.vin)}" maxlength="20" placeholder="17 simbolių" spellcheck="false">${e.pastaba ? `<div class="pastaba ${e.lygis}">${esc(e.pastaba)}</div>` : ""}</td>
    <td class="c-kodas"><input class="in mono${kodasGeras(e.kodas) ? "" : " bad"}" data-k="kodas" value="${esc(e.kodas)}" maxlength="18" placeholder="XXXXX-XXXXXX-XXXXX" spellcheck="false"></td>
    <td class="c-d"><input class="in" data-k="pdi" value="${esc(e.pdi)}" placeholder="MM.DD"></td>
    <td class="c-d"><input class="in" data-k="tech" value="${esc(e.tech)}" placeholder="MM.DD"></td>
    <td class="c-nr"><input class="in mono" data-k="numeris" value="${esc(e.numeris)}" placeholder="ABC123" spellcheck="false"></td>
    <td>${i < IV.eilutes.length - 1 ? `<button class="icon-btn del" data-del="${i}" title="Pašalinti"><svg><use href="#i-x"/></svg></button>` : ""}</td></tr>`).join("");
  ivKiek();
}
function ivKiek() {
  const n = IV.eilutes.filter((e) => e.vin).length;
  $("iv-kiek").textContent = n ? `Mašinų: ${n}` : "";
  $("iv-saugoti").disabled = !n;
}
async function ivPasiulymas(i) {
  const e = IV.eilutes[i];
  if (!VIN17.test(e.vin)) return;
  if (IV.eilutes.some((x, j) => j !== i && x.vin === e.vin)) { e.pastaba = "Šis VIN jau įvestas aukščiau"; e.lygis = "warn"; return ivAtnaujintiEil(i); }
  try {
    const r = await v("pasiulymas", { vin: e.vin, bandymas: $("m-bandymas").checked });
    if (IV.eilutes[i] !== e) return;
    const uzpildyta = [];
    if (r.kodas?.length && !e.kodas) { e.kodas = r.kodas.join("-"); uzpildyta.push("kodas"); }
    for (const k of ["pdi", "tech", "numeris"]) if (r[k] && !e[k]) { e[k] = r[k]; uzpildyta.push(k === "numeris" ? "numeris" : k.toUpperCase()); }
    if (r.jau_excel) { e.pastaba = "Jau yra roboto Excel'yje – bus praleista"; e.lygis = "warn"; }
    else if (uzpildyta.length) { e.pastaba = `Užpildyta (${uzpildyta.join(", ")}) iš: ${r.saltinis}`; e.lygis = "ok"; }
    else if (r.pdi_lapas) { e.pastaba = "PDI lapas jau atsisiųstas"; e.lygis = ""; }
    else { e.pastaba = ""; e.lygis = ""; }
    ivAtnaujintiEil(i);
  } catch { /* pasiūlymas nebūtinas */ }
}
function ivAtnaujintiEil(i) {
  const aktyvus = document.activeElement;
  const kur = aktyvus?.closest?.("#iv-eilutes tr") ? [aktyvus.closest("tr").dataset.i, aktyvus.dataset.k, aktyvus.selectionStart] : null;
  ivPiesti();
  if (kur) { const el = document.querySelector(`#iv-eilutes tr[data-i="${kur[0]}"] input[data-k="${kur[1]}"]`); if (el) { el.focus(); try { el.setSelectionRange(kur[2], kur[2]); } catch { /* */ } } }
}
$("iv-eilutes").addEventListener("input", (ev) => {
  const el = ev.target; if (!el.dataset.k) return;
  const i = +el.closest("tr").dataset.i; const e = IV.eilutes[i];
  let x = el.value;
  if (el.dataset.k === "vin" || el.dataset.k === "numeris") { x = x.toUpperCase().replace(/[^A-Z0-9]/g, ""); if (x !== el.value) { const p = el.selectionStart; el.value = x; el.setSelectionRange(p, p); } }
  if (el.dataset.k === "kodas") {
    const pries = el.value.slice(0, el.selectionStart).replace(/[^A-Z0-9]/gi, "").length;
    x = kodoKauke(x);
    if (x !== el.value) {
      el.value = x;
      let p = 0, n = 0; while (p < x.length && n < pries) { if (x[p] !== "-") n += 1; p += 1; }
      if (x[p] === "-" && n === pries && ev.inputType !== "deleteContentBackward") p += 1;
      el.setSelectionRange(p, p);
    }
  }
  e[el.dataset.k] = x;
  if (el.dataset.k === "vin") {
    el.classList.toggle("bad", x.length >= 17 && !VIN17.test(x));
    e.pastaba = ""; e.lygis = "";
    if (VIN17.test(x)) ivPasiulymas(i);
  }
  if (i === IV.eilutes.length - 1 && x) ivAtnaujintiEil(i);
  ivKiek();
});
$("iv-eilutes").addEventListener("change", (ev) => {
  const el = ev.target;
  if (el.dataset.k === "kodas") el.classList.toggle("bad", !kodasGeras(el.value));
  if (el.dataset.k === "pdi" || el.dataset.k === "tech") { const i = +el.closest("tr").dataset.i; IV.eilutes[i][el.dataset.k] = el.value = ivData(el.value); }
});
$("iv-eilutes").addEventListener("keydown", (ev) => {
  if (ev.key !== "Enter") return;
  ev.preventDefault();
  const tr = ev.target.closest("tr"); const kitas = tr.nextElementSibling;
  if (ev.target.dataset.k === "numeris" || !ev.target.closest("td").nextElementSibling?.querySelector("input")) kitas?.querySelector("input")?.focus();
  else ev.target.closest("td").nextElementSibling.querySelector("input").focus();
});
$("iv-eilutes").addEventListener("paste", (ev) => {
  const tekstas = ev.clipboardData?.getData("text") || "";
  if (!/[\n\t]/.test(tekstas.trim()) && !/[A-Z0-9]{17}.*\s/i.test(tekstas.trim())) return;  // paprastas įklijavimas į vieną langelį
  ev.preventDefault();
  const naujos = tekstas.split(/\r?\n/).map(ivIsskaidyti).filter((r) => r.vin);
  if (!naujos.length) return toast("Įklijuotame tekste VIN nerasta", true);
  const i = +ev.target.closest("tr").dataset.i;
  const pradzia = IV.eilutes[i] && !IV.eilutes[i].vin ? i : i + 1;
  IV.eilutes.splice(pradzia, IV.eilutes[pradzia] && !IV.eilutes[pradzia].vin ? 1 : 0, ...naujos.map((r) => ({ ...ivTuscia(), ...r })));
  IV.eilutes = IV.eilutes.filter((e, j) => e.vin || j === IV.eilutes.length - 1);
  ivPiesti();
  naujos.forEach((r) => ivPasiulymas(IV.eilutes.findIndex((e) => e.vin === r.vin)));
  toast(`Įklijuota mašinų: ${naujos.length}`);
});
$("iv-eilutes").addEventListener("click", (ev) => {
  const b = ev.target.closest("[data-del]"); if (!b) return;
  IV.eilutes.splice(+b.dataset.del, 1); ivPiesti();
});
const ivUzdaryti = () => { $("ivedimas").hidden = true; };
$("iv-x").onclick = ivUzdaryti; $("iv-atsaukti").onclick = ivUzdaryti;
$("ivedimas").addEventListener("click", (ev) => { if (ev.target.id === "ivedimas") ivUzdaryti(); });
$("iv-saugoti").onclick = async () => {
  const eil = IV.eilutes.filter((e) => e.vin);
  const blogi = eil.filter((e) => !VIN17.test(e.vin));
  if (blogi.length) return toast(`Netinkamas VIN: ${blogi[0].vin} (turi būti 17 simbolių, be I, O, Q)`, true, 6000);
  const blogiKodai = eil.filter((e) => !kodasGeras(e.kodas));
  if (blogiKodai.length) return toast(`${blogiKodai[0].vin}: testo kodas turi būti 5-6-5 simboliai (dabar „${blogiKodai[0].kodas}“)`, true, 6000);
  try {
    const r = await v("prideti", { eilutes: eil.map(({ vin, kodas, pdi, tech, numeris }) => ({ vin, kodas, pdi, tech, numeris })), bandymas: $("m-bandymas").checked });
    const dar = r.praleista.length ? ` · praleista jau esančių: ${r.praleista.length}` : "";
    toast(`Įrašyta į Excel: ${r.prideta}${dar}${r.sukurtas ? " (sukurtas naujas failas)" : ""}`, false, 6000);
    IV.eilutes = []; ivUzdaryti(); masinos();
  } catch (e) { toast(e.message, true, 6000); }
};

// Taisymo langelyje: kodo dalys po 5-6-5, užpildžius pereinama į kitą; įklijavus visą kodą – išskaidoma.
["dr-k1", "dr-k2", "dr-k3"].forEach((id, i, visi) => {
  $(id).addEventListener("input", (ev) => {
    const el = ev.target;
    const be = el.value.toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (be.length > KODO_DALYS[i] && i === 0 && be.length >= 16) {
      const k = kodoKauke(be).split("-"); visi.forEach((x, j) => { $(x).value = k[j] || ""; }); $("dr-k3").focus(); return;
    }
    el.value = be.slice(0, KODO_DALYS[i]);
    if (el.value.length === KODO_DALYS[i] && i < 2 && ev.inputType !== "deleteContentBackward") $(visi[i + 1]).focus();
  });
});

// Spausdinimo planas tiesiai Mašinų puslapyje (tas pats nustatymas kaip Nustatymai → Spausdinimas)
function spausdRodyti(planas) {
  const n = String(planas || "").replace(/\s/g, "").toLowerCase();
  $("m-spausd").querySelectorAll("button").forEach((b) => b.classList.toggle("on", b.dataset.v.replace(/\s/g, "") === n));
}
api("v/nustatymai").then((d) => spausdRodyti(d.reiksmes?.SPAUSDINIMO_PLANAS)).catch(() => {});
$("m-spausd").addEventListener("click", async (ev) => {
  const b = ev.target.closest("button"); if (!b || b.classList.contains("on")) return;
  try {
    await v("nustatymai", { reiksmes: { SPAUSDINIMO_PLANAS: b.dataset.v } });
    spausdRodyti(b.dataset.v);
    if (nust.reiksmes) { nust.reiksmes.SPAUSDINIMO_PLANAS = b.dataset.v; if (nust.pradines) nust.pradines.SPAUSDINIMO_PLANAS = b.dataset.v; pildyti(); }
    toast(`Spausdinama: ${b.textContent}`);
  } catch (e) { toast(e.message, true); }
});
