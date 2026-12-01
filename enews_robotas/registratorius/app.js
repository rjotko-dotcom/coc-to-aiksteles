// Registratoriaus langas: meniu, „Šiandien“ suvestinė, roboto paleidimas, CoC programos.
const $ = (id) => document.getElementById(id);
const PUSLAPIAI = ["siandien", "masinos", "dokumentai", "pdi", "sandelis", "nustatymai"];

function toast(tekstas, ms = 3200) {
  const t = $("toast");
  t.textContent = tekstas;
  t.classList.add("show");
  clearTimeout(toast.laikas);
  toast.laikas = setTimeout(() => t.classList.remove("show"), ms);
}

async function api(kelias, duomenys) {
  const nustatymai = duomenys === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Registratorius": "1" },
    body: JSON.stringify(duomenys),
  };
  const ats = await fetch(`/api/${kelias}`, nustatymai);
  const json = await ats.json().catch(() => ({}));
  if (!ats.ok || json.ok === false) throw new Error(json.klaida || `klaida ${ats.status}`);
  return json;
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

// --- Navigacija (CoC programos įkeliamos vieną kartą ir lieka atmintyje) ---
function rodyti(puslapis) {
  if (!PUSLAPIAI.includes(puslapis)) puslapis = "siandien";
  document.querySelectorAll(".page").forEach((p) => p.classList.toggle("active", p.id === `p-${puslapis}`));
  document.querySelectorAll(".sidebar a[data-page]").forEach((a) => a.classList.toggle("active", a.dataset.page === puslapis));
  const remas = document.querySelector(`#p-${puslapis} .frame-wrap`);
  if (remas && !remas.firstChild) {
    const f = document.createElement("iframe");
    f.src = remas.dataset.src;
    f.title = "CoC sandėlis";
    f.allow = "clipboard-read; clipboard-write; cross-origin-isolated";
    remas.appendChild(f);
  }
  if (puslapis === "siandien") suvestine();
  try { localStorage.setItem("registratorius.puslapis", puslapis); } catch { /* nebūtina */ }
}
window.addEventListener("hashchange", () => rodyti(location.hash.slice(1)));

// --- Šiandien ---
function kortele(n, tekstas, klase = "", sub = "") {
  return `<div class="card ${klase}"><div class="n">${esc(n)}</div><div class="t">${esc(tekstas)}</div>${sub ? `<div class="sub">${sub}</div>` : ""}</div>`;
}

async function suvestine() {
  $("sios-dienos-data").textContent = new Date().toLocaleDateString("lt-LT", { weekday: "long", year: "numeric", month: "long", day: "numeric" });
  let d;
  try { d = await api("siandien"); } catch (e) { $("korteles").innerHTML = kortele("—", `Nepavyko: ${e.message}`, "bad"); return; }
  const k = [];
  if (d.masinos) {
    const m = d.masinos;
    k.push(kortele(m.laukia, "laukia roboto", m.laukia ? "warn" : ""));
    k.push(kortele(m.su_klaida, "su klaida (raudonos)", m.su_klaida ? "bad" : ""));
    k.push(kortele(m.atlikta, "atlikta", "ok"));
    k.push(kortele(m.kita, "atidėta (akum., kampanija…)", m.kita ? "warn" : ""));
  } else {
    k.push(kortele("—", d.excel_yra ? `Excel neperskaitytas: ${d.excel_klaida || ""}` : "Roboto Excel nerastas", "warn wide",
      esc(d.excel)));
  }
  k.push(kortele(d.pdi_siandien ?? 0, "PDI lapų šiandien"));
  $("korteles").innerHTML = k.join("") + (d.masinos ? `<div class="card wide"><div class="t">Roboto Excel</div><div class="sub">${esc(d.excel)}</div></div>` : "");
  const p = d.partijos || [];
  $("partijos").innerHTML = p.length
    ? p.map((x) => `<li><span>${esc(x.pavadinimas)}</span><small>${esc(x.data)}</small></li>`).join("")
    : `<li class="muted">Dar nėra – sukurkite „Dokumentai → Excel“</li>`;
}

// --- Mygtukai ---
document.addEventListener("click", async (e) => {
  const robotas = e.target.closest("[data-robotas]");
  const aplankas = e.target.closest("[data-aplankas]");
  try {
    if (robotas) {
      const r = await api("robotas", { skirtukas: robotas.dataset.robotas });
      toast(r.naujas ? "Atidaromas roboto langas…" : "Roboto langas jau atidarytas – žr. užduočių juostą");
    } else if (aplankas) {
      await api("aplankas", { kas: aplankas.dataset.aplankas });
    }
  } catch (err) {
    toast(`Nepavyko: ${err.message}`, 6000);
  }
});

$("atnaujinti-suvestine").addEventListener("click", suvestine);

$("atnaujinti").addEventListener("click", async () => {
  const b = $("atnaujinti");
  b.disabled = true;
  b.textContent = "Atnaujinama… (gali užtrukti kelias minutes)";
  $("atnaujinimo-rezultatas").textContent = "";
  try {
    const r = await api("atnaujinti", {});
    $("atnaujinimo-rezultatas").textContent = r.pakeisti.length
      ? `Atnaujinta: ${r.pakeisti.join(", ")}\nUždarykite Registratorių ir atidarykite iš naujo.`
      : "Jau naujausia versija.";
  } catch (err) {
    $("atnaujinimo-rezultatas").textContent = `Nepavyko: ${err.message}`;
  } finally {
    b.disabled = false;
    b.textContent = "Atnaujinti Registratorių";
  }
});

// --- Būsena (kas 15 s – kartu ir „gyvybės ženklas“ serveriui) ---
async function busena() {
  const s = $("status");
  try {
    const i = await api("info");
    s.className = "status ok";
    s.querySelector("span").textContent = i.robotas_veikia ? "Robotas atidarytas" : "Veikia (be interneto)";
    $("versija").textContent = `v${i.versija} · FAKTO auto`;
    $("programos-kelias").textContent = i.aplankas;
    if (!i.coc) document.querySelectorAll(".frame-wrap").forEach((w) => {
      w.innerHTML = `<div class="panel" style="margin:32px">CoC programa dar neatsiųsta – <b>Nustatymai → Atnaujinti Registratorių</b>.</div>`;
    });
  } catch {
    s.className = "status bad";
    s.querySelector("span").textContent = "Programa nepasiekiama";
  }
}
busena();
setInterval(busena, 15000);

let pradinis = location.hash.slice(1);
if (!pradinis) { try { pradinis = localStorage.getItem("registratorius.puslapis") || ""; } catch { /* nebūtina */ } }
rodyti(pradinis);
