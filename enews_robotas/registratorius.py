"""Registratorius – viena programa: eNEWS robotas + CoC sandėlis (su pažymomis).

Veikia tik šiame kompiuteryje ir be interneto: Python paleidžia vietinį serverį
(http://127.0.0.1:8765 – pasiekiamas tik iš šio kompiuterio), o langas atidaromas
Chrome / Edge „programos“ režimu (be adreso juostos), su atskiru profiliu.

* /            – Registratoriaus langas (meniu, „Šiandien“, nustatymai);
* /coc/        – CoC sandėlis (/coc/sandelis/ – ta pati programa kaip svetainėje,
                 tik dabar iš šio kompiuterio);
* /api/…       – roboto paleidimas, atnaujinimas, aplankai, šiandienos suvestinė.

Uostas pastovus: nuo jo priklauso, kur Chrome laiko CoC sandėlio duomenis.
"""

from __future__ import annotations

import datetime as dt
import json
import logging
import mimetypes
import os
import re
import subprocess
import sys
import threading
import time
import urllib.request
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ARCH = Path(__file__).resolve().parent
UOSTAS = 8765
VERSIJA = "1.7"
SASAJA = ARCH / "registratorius"
PROFILIS = ARCH / "registratorius_profilis"
log = logging.getLogger("registratorius")

for _pletinys, _tipas in ((".mjs", "text/javascript"), (".js", "text/javascript"), (".wasm", "application/wasm"),
                          (".onnx", "application/octet-stream"), (".webmanifest", "application/manifest+json"),
                          (".woff2", "font/woff2"), (".svg", "image/svg+xml"), (".webp", "image/webp"),
                          (".ico", "image/x-icon"), (".docx", "application/octet-stream")):
    mimetypes.add_type(_tipas, _pletinys)


def coc_aplankas() -> Path | None:
    """CoC programos failai: atsiųsti atnaujinimu (coc_web) arba, kūrėjo kopijoje, ../web."""
    for kelias in (ARCH / "coc_web", ARCH.parent / "web"):
        if (kelias / "index.html").is_file() and (kelias / "sandelis" / "index.html").is_file():
            return kelias
    return None


# --- Robotas (Tkinter langas – kol kas atskiras procesas) ---------------------------------

_robotas: subprocess.Popen | None = None


def _pythonw() -> str:
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    return str(w if w.is_file() else exe)


def robotas_veikia() -> bool:
    return _robotas is not None and _robotas.poll() is None


def paleisti_robota(skirtukas: str = "") -> bool:
    """Atidaro roboto langą (jei jau atidarytas – nieko nedaro). Grąžina True, jei paleistas naujas."""
    global _robotas
    if robotas_veikia():
        return False
    argumentai = [_pythonw(), str(ARCH / "langas.py")] + (["--skirtukas", skirtukas] if skirtukas else [])
    _robotas = subprocess.Popen(argumentai, cwd=str(ARCH))
    return True


# --- Šiandien ----------------------------------------------------------------------------

def siandien() -> dict:
    """Suvestinė „Šiandien“ ekranui: roboto Excel būsena, PDI lapai, partijos."""
    import nustatymai as N
    N.perkrauti()
    rez: dict = {"data": dt.date.today().isoformat(), "excel": N.EXCEL_FAILAS, "excel_yra": False}
    kelias = Path(N.EXCEL_FAILAS)
    if kelias.is_file():
        rez["excel_yra"] = True
        try:
            from excel_eiles import Sarasas
            masinos = Sarasas(kelias, N).visos()
            busenos = {"viso": len(masinos), "laukia": 0, "su_klaida": 0, "atlikta": 0, "kita": 0}
            for m in masinos:
                tekstas = (m.busena or "").lower()
                if not m.nuspalvinta:
                    busenos["su_klaida" if m.klaidos else "laukia"] += 1
                elif tekstas.startswith("atlikta"):
                    busenos["atlikta"] += 1
                else:
                    busenos["kita"] += 1
            rez["masinos"] = busenos
        except Exception as e:  # noqa: BLE001 – pvz. Excel atidarytas
            rez["excel_klaida"] = str(e)[:200]
    try:
        import robotas
        pdi = robotas.pdi_aplankas()
        rez["pdi_siandien"] = len(list(pdi.glob("PDI_*.pdf"))) if pdi.is_dir() else 0
        rez["pdi_aplankas"] = str(pdi)
        partijos = robotas.darbalaukis() / "eNEWS partijos"
        failai = sorted(partijos.glob("*.xlsx"), key=lambda p: p.stat().st_mtime, reverse=True) if partijos.is_dir() else []
        rez["partijos"] = [{"pavadinimas": p.name, "kelias": str(p),
                            "data": dt.datetime.fromtimestamp(p.stat().st_mtime).strftime("%Y-%m-%d %H:%M")}
                           for p in failai[:5]]
    except Exception as e:  # noqa: BLE001
        rez["pdi_klaida"] = str(e)[:200]
    rez["robotas_veikia"] = robotas_veikia()
    rez["roboto_darbas"] = roboto_dirba()
    return rez


def atidaryti_aplanka(kas: str) -> str:
    import nustatymai as N
    import robotas
    keliai = {
        "pdi": robotas.pdi_aplankas().parent,
        "partijos": robotas.darbalaukis() / "eNEWS partijos",
        "spausdinti": robotas.SPAUSDINTI,
        "excel": Path(N.EXCEL_FAILAS).parent,
        "programa": ARCH,
        "kopijos": kopiju_aplankas(),
    }
    kelias = keliai.get(kas)
    if kelias is None:
        raise ValueError(f"nežinomas aplankas {kas}")
    kelias.mkdir(parents=True, exist_ok=True)
    if sys.platform == "win32":
        os.startfile(kelias)  # noqa: S606
    return str(kelias)


# --- Profilis (vardas, nuotrauka) – tik šiame kompiuteryje ----------------------------------------

PROFILIO_APLANKAS = ARCH / "profilis"
NUOTRAUKOS_TIPAI = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp"}


def profilis() -> dict:
    f = PROFILIO_APLANKAS / "profilis.json"
    d = {"vardas": "", "imone": "Fakto Auto"}
    if f.is_file():
        try:
            d.update(json.loads(f.read_text(encoding="utf-8")))
        except ValueError:
            pass
    d["nuotrauka"] = _nuotrauka() is not None
    return d


def _nuotrauka() -> Path | None:
    return next((PROFILIO_APLANKAS / f"nuotrauka{x}" for x in NUOTRAUKOS_TIPAI.values()
                 if (PROFILIO_APLANKAS / f"nuotrauka{x}").is_file()), None)


def issaugoti_profili(d: dict) -> dict:
    PROFILIO_APLANKAS.mkdir(exist_ok=True)
    esamas = profilis()
    for k in ("vardas", "imone"):
        if k in d:
            esamas[k] = str(d[k]).strip()[:60]
    esamas.pop("nuotrauka", None)
    (PROFILIO_APLANKAS / "profilis.json").write_text(json.dumps(esamas, ensure_ascii=False), encoding="utf-8")
    if "nuotrauka" in d:
        import base64
        for senas in PROFILIO_APLANKAS.glob("nuotrauka.*"):
            senas.unlink()
        if d["nuotrauka"]:
            antraste, _, b64 = str(d["nuotrauka"]).partition(",")
            tipas = antraste.removeprefix("data:").split(";")[0]
            if tipas not in NUOTRAUKOS_TIPAI:
                raise ValueError("nuotrauka turi būti PNG, JPG arba WEBP")
            turinys = base64.b64decode(b64)
            if len(turinys) > 8_000_000:
                raise ValueError("nuotrauka per didelė (iki 8 MB)")
            (PROFILIO_APLANKAS / f"nuotrauka{NUOTRAUKOS_TIPAI[tipas]}").write_bytes(turinys)
    return profilis()


# --- Atsarginės kopijos (kasdien) -------------------------------------------------------------

def kopiju_aplankas() -> Path:
    import nustatymai as N
    N.perkrauti()
    nurodytas = str(getattr(N, "ATSARGINIU_APLANKAS", "") or "").strip()
    if nurodytas:
        return Path(nurodytas)
    onedrive = os.environ.get("OneDrive") or os.environ.get("OneDriveCommercial")
    baze = Path(onedrive) if onedrive and Path(onedrive).is_dir() else Path.home() / "Documents"
    return baze / "Registratorius kopijos"


def kopijos_busena() -> dict:
    aplankas = kopiju_aplankas()
    f = aplankas / "kopija.json"
    d = {}
    if f.is_file():
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except ValueError:
            d = {}
    pdf = aplankas / "coc" / "pdf"
    return {"aplankas": str(aplankas), "paskutine": d.get("paskutine", ""), "siandien": dt.date.today().isoformat(),
            "coc_pdf": sorted(p.stem for p in pdf.glob("*.pdf")) if pdf.is_dir() else []}


def kopija_coc_sarasas(d: dict) -> dict:
    """CoC sandėlio sąrašas – tuo pačiu formatu kaip sandėlio „duomenų aplankas“ (atkuriama „Atkurti iš aplanko“)."""
    aplankas = kopiju_aplankas() / "coc"
    aplankas.mkdir(parents=True, exist_ok=True)
    irasai = [{k: v for k, v in r.items() if k not in ("thumb", "snippets")} for r in d.get("records") or []]
    nuo = int(d.get("nuo") or 0)
    if nuo > 0:  # siunčiama dalimis – prijungiame prie jau gauto
        try:
            ankstesni = json.loads((aplankas / "sandelis.json.dalys").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            ankstesni = []
        irasai = ankstesni[:nuo] + irasai
    viso = int(d.get("viso") or len(irasai))
    if len(irasai) < viso:  # dar ne viskas – laikome tarpinį failą
        (aplankas / "sandelis.json.dalys").write_text(json.dumps(irasai, ensure_ascii=False), encoding="utf-8")
        return {"irasu": len(irasai), "laukiama": viso - len(irasai)}
    (aplankas / "sandelis.json.dalys").unlink(missing_ok=True)
    turinys = json.dumps({"version": 1, "saved": dt.datetime.now().isoformat(), "settings": d.get("settings") or {},
                          "records": irasai}, ensure_ascii=False, indent=1)
    laikinas = aplankas / "sandelis.json.tmp"
    laikinas.write_text(turinys, encoding="utf-8")
    laikinas.replace(aplankas / "sandelis.json")
    return {"irasu": len(irasai)}


def kopija_coc_pdf(irasas: str, turinys: bytes) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_\-]{1,80}", irasas) or not turinys.startswith(b"%PDF"):
        raise ValueError("netinkamas PDF")
    aplankas = kopiju_aplankas() / "coc" / "pdf"
    aplankas.mkdir(parents=True, exist_ok=True)
    (aplankas / f"{irasas}.pdf").write_bytes(turinys)


def kopija_roboto() -> dict:
    """Roboto Excel, nustatymai, eiga, profilis, spausdintuvo nuostatos – vienas ZIP per dieną (laikoma 30)."""
    import zipfile
    import nustatymai as N
    N.perkrauti()
    aplankas = kopiju_aplankas() / "robotas"
    aplankas.mkdir(parents=True, exist_ok=True)
    zipas = aplankas / f"kopija_{dt.date.today():%Y-%m-%d}.zip"
    failai: list[tuple[Path, str]] = []
    excel = Path(N.EXCEL_FAILAS)
    if excel.is_file():
        failai.append((excel, f"excel/{excel.name}"))
    for vardas in ("nustatymai.json", "eiga.json"):
        if (ARCH / vardas).is_file():
            failai.append((ARCH / vardas, vardas))
    for katalogas in ("profilis", "spausdintuvo_nuostatos"):
        for f in (ARCH / katalogas).glob("*") if (ARCH / katalogas).is_dir() else []:
            if f.is_file():
                failai.append((f, f"{katalogas}/{f.name}"))
    laikinas = zipas.with_suffix(".tmp")
    with zipfile.ZipFile(laikinas, "w", zipfile.ZIP_DEFLATED) as z:
        for f, vardas in failai:
            try:
                z.write(f, vardas)
            except OSError:
                pass  # pvz. Excel atidarytas – praleidžiama
    laikinas.replace(zipas)
    for senas in sorted(aplankas.glob("kopija_*.zip"))[:-30]:
        senas.unlink(missing_ok=True)
    (kopiju_aplankas() / "kopija.json").write_text(json.dumps({"paskutine": dt.datetime.now().strftime("%Y-%m-%d %H:%M")}),
                                                   encoding="utf-8")
    log.info("Atsarginė kopija: %s", zipas)
    return {"zip": str(zipas), **kopijos_busena()}


# --- Failų atidarymas (tik roboto aplankai) ---------------------------------------------------

def atidaryti_faila(kelias: str) -> None:
    import robotas
    f = Path(kelias).resolve()
    leidziami = [robotas.SPAUSDINTI.resolve(), robotas.pdi_aplankas().parent.resolve(), kopiju_aplankas().resolve()]
    if not f.is_file() or not any(b == f.parent or b in f.parents for b in leidziami):
        raise ValueError("failas nerastas")
    if sys.platform == "win32":
        os.startfile(f)  # noqa: S606


# --- Roboto API (valdiklis.py) ----------------------------------------------------------------

def _b(d: dict, k: str) -> bool:
    return bool(d.get(k))


def _eil(d: dict) -> list[int]:
    return [int(x) for x in d.get("eilutes") or []]


def _roboto_get(veiksmas: str, q: dict) -> dict:
    v = valdiklis_modulis()
    v.paruosti()
    if veiksmas == "ivykiai":
        return v.ivykiai(int(q.get("nuo", ["0"])[0] or 0))
    if veiksmas == "masinos":
        return v.masinos(q.get("bandymas", ["0"])[0] == "1")
    if veiksmas == "nustatymai":
        return v.nustatymai()
    if veiksmas == "vin":
        return v.vin_info(q.get("q", [""])[0])
    raise KeyError(veiksmas)


def _roboto_post(veiksmas: str, d: dict) -> dict:
    v = valdiklis_modulis()
    v.paruosti()
    veiksmai = {
        "patikra": lambda: v.patikra(_b(d, "bandymas")),
        "pradeti": lambda: v.pradeti(_eil(d) or None, _b(d, "zingsniais"), _b(d, "bandymas"), _b(d, "perziura")),
        "testi": lambda: v.testi(),
        "stabdyti": lambda: v.stabdyti(),
        "tesk_nuo_sustojimo": lambda: {"kiek": v.nuimti_spalva(_eil(d), False, _b(d, "bandymas"))},
        "is_naujo": lambda: {"kiek": v.nuimti_spalva(_eil(d), True, _b(d, "bandymas"))},
        "raudonos": lambda: {"eilutes": v.raudonos(_b(d, "bandymas"))},
        "prideti": lambda: v.prideti(list(d.get("eilutes") or []), _b(d, "bandymas")),
        "pasiulymas": lambda: v.pasiulymas(str(d.get("vin", "")), _b(d, "bandymas")),
        "taisyti": lambda: v.taisyti(int(d["eilute"]), dict(d.get("reiksmes") or {}), _b(d, "bandymas")),
        "spausdinti": lambda: {"lapu": v.spausdinti_is_naujo(_eil(d), _b(d, "bandymas"))},
        "bandymo_kopija": lambda: v.nauja_bandymo_kopija(),
        "diagnostika": lambda: v.diagnostika(),
        "pdi_info": lambda: v.pdi_info(str(d.get("tekstas", "")), _b(d, "bandymas")),
        "pdi_pradeti": lambda: v.pdi_pradeti(str(d.get("tekstas", "")), d.get("praleisti", True) is not False,
                                             _b(d, "zingsniais"), _b(d, "bandymas")),
        "pdi_is_excel": lambda: {"vinai": v.vinai_is_excel(k) if (k := v.pasirinkti_faila()) else []},
        "nustatymai": lambda: v.issaugoti_nustatymus(dict(d.get("reiksmes") or {})),
        "pasirinkti_excel": lambda: {"kelias": v.pasirinkti_faila() or ""},
        "atidaryti_excel": lambda: v.atidaryti_excel(_b(d, "bandymas")),
        "spausdinimas_nustatyti": lambda: {"ok": v.nustatyti_spausdinima(str(d.get("rusis")), _b(d, "is_naujo"))},
        "spausdinimas_grazinti": lambda: v.grazinti_spausdinima(str(d.get("rusis"))),
        "bandomasis": lambda: v.bandomasis_lapas(str(d.get("rusis"))),
        "pamirsti_prisijungima": lambda: {"kiek": v.pamirsti_prisijungima()},
    }
    if veiksmas not in veiksmai:
        raise KeyError(veiksmas)
    rez = veiksmai[veiksmas]()
    return rez if isinstance(rez, dict) else {}


def valdiklis_modulis():
    """Importuoja valdiklis.py. Jei failas atsirado jau veikiant (po atnaujinimo), Python gali jo
    „nematyti“ dėl katalogų talpyklos – tada ją išvalome ir bandome dar kartą."""
    import importlib
    try:
        return importlib.import_module("valdiklis")
    except ImportError:
        importlib.invalidate_caches()
        try:
            return importlib.import_module("valdiklis")
        except ImportError as e:
            log.exception("valdiklis")
            raise RuntimeError(f"Nepavyko įkelti roboto dalies ({e}). Nustatymai → Atnaujinimas → Atnaujinti.") from e


def roboto_dirba() -> bool:
    try:
        import sys as _s
        v = _s.modules.get("valdiklis")
        return bool(v and v.dirba())
    except Exception:  # noqa: BLE001
        return False


# --- HTTP ---------------------------------------------------------------------------------

class Serveris(ThreadingHTTPServer):
    daemon_threads = True
    # Windows'e SO_REUSEADDR leistų dviem programoms klausytis to paties uosto – ten neįjungiame
    allow_reuse_address = sys.platform != "win32"

    def __init__(self, adresas):
        super().__init__(adresas, Uzklausa)
        self.paskutinis_ping = time.time()
        self.atnaujinama = False
        self.isjungti = threading.Event()
        self.perkrauti = False


class Uzklausa(SimpleHTTPRequestHandler):
    server: Serveris

    def log_message(self, fmt, *args):  # noqa: D401 – tyliai (pythonw neturi konsolės)
        log.debug(fmt, *args)

    def end_headers(self):
        # Kelių gijų atpažinimui (SharedArrayBuffer) – ta pati izoliacija, kurią svetainėje daro sw.js
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("X-Content-Type-Options", "nosniff")
        if not self.path.startswith("/coc/") or self.path.endswith((".html", "/", "sw.js", "version.js")):
            self.send_header("Cache-Control", "no-cache")
        super().end_headers()

    # Tik šis kompiuteris: tikrinamas Host (apsauga nuo DNS rebinding) ir, POST'ui, slapta antraštė
    def _leidziama(self) -> bool:
        host = (self.headers.get("Host") or "").lower()
        return host in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")

    def translate_path(self, path: str) -> str:
        kelias = path.split("?", 1)[0].split("#", 1)[0]
        if kelias.startswith("/coc/") or kelias == "/coc":
            baze = coc_aplankas()
            if baze is None:
                return str(SASAJA / "__nera__")
            vidus = kelias[len("/coc"):].lstrip("/")
            return self._saugiai(baze, vidus)
        return self._saugiai(SASAJA, kelias.lstrip("/"))

    @staticmethod
    def _saugiai(baze: Path, vidus: str) -> str:
        from urllib.parse import unquote
        tikslas = (baze / unquote(vidus)).resolve()
        if tikslas != baze.resolve() and baze.resolve() not in tikslas.parents:
            return str(baze / "__nera__")
        return str(tikslas)

    def _json(self, duomenys, statusas=HTTPStatus.OK):
        kunas = json.dumps(duomenys, ensure_ascii=False).encode("utf-8")
        self.send_response(statusas)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(kunas)))
        self.end_headers()
        self.wfile.write(kunas)

    def do_GET(self):  # noqa: N802
        if not self._leidziama():
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        if self.path == "/coc":
            self.send_response(HTTPStatus.MOVED_PERMANENTLY)
            self.send_header("Location", "/coc/")
            self.end_headers()
            return
        if self.path.split("?")[0] in ("/", "/index.html"):
            # Po atnaujinimo naršyklė neturi imti senų app.js / app.css iš savo atminties
            html = (SASAJA / "index.html").read_text(encoding="utf-8")
            for f in ("app.js", "app.css"):
                kelias = SASAJA / f
                if kelias.is_file():
                    html = html.replace(f'"./{f}"', f'"./{f}?v={int(kelias.stat().st_mtime)}"')
            kunas = html.encode("utf-8")
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(kunas)))
            self.end_headers()
            self.wfile.write(kunas)
            return
        if self.path.startswith("/api/"):
            self.server.paskutinis_ping = time.time()
            if self.path == "/api/info":
                self._json({"programa": "registratorius", "versija": VERSIJA, "coc": coc_aplankas() is not None,
                            "robotas_veikia": robotas_veikia(), "atnaujinama": self.server.atnaujinama,
                            "aplankas": str(ARCH)})
            elif self.path == "/api/ping":
                self._json({"ok": True})
            elif self.path == "/api/siandien":
                self._json(siandien())
            elif self.path == "/api/profilis":
                self._json(profilis())
            elif self.path == "/api/kopija":
                self._json(kopijos_busena())
            elif self.path.startswith("/api/profilis/nuotrauka"):
                f = _nuotrauka()
                if f is None:
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                kunas = f.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", mimetypes.guess_type(f.name)[0] or "image/png")
                self.send_header("Content-Length", str(len(kunas)))
                self.end_headers()
                self.wfile.write(kunas)
            elif self.path.startswith("/api/v/"):
                from urllib.parse import parse_qs, urlsplit
                dalis = urlsplit(self.path)
                try:
                    self._json(_roboto_get(dalis.path[len("/api/v/"):], parse_qs(dalis.query)))
                except KeyError:
                    self._json({"klaida": "nėra"}, HTTPStatus.NOT_FOUND)
                except Exception as e:  # noqa: BLE001 – valdiklis.Klaida ir kt.
                    tipas = type(e).__name__
                    if tipas != "Klaida":
                        log.exception("API %s", self.path)
                    self._json({"ok": False, "klaida": str(e)[:300]},
                               HTTPStatus.BAD_REQUEST if tipas == "Klaida" else HTTPStatus.INTERNAL_SERVER_ERROR)
            else:
                self._json({"klaida": "nėra"}, HTTPStatus.NOT_FOUND)
            return
        super().do_GET()

    def do_POST(self):  # noqa: N802
        if not self._leidziama() or self.headers.get("X-Registratorius") != "1":
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        ilgis = int(self.headers.get("Content-Length") or 0)
        if ilgis > 200_000_000:
            self.close_connection = True
            self._json({"ok": False, "klaida": "Per didelis siunčiamas kiekis."}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            return
        if self.path.startswith("/api/kopija/coc_pdf/"):
            try:
                kopija_coc_pdf(self.path.rsplit("/", 1)[-1], self.rfile.read(ilgis))
                self._json({"ok": True})
            except (ValueError, OSError) as e:
                self._json({"ok": False, "klaida": str(e)}, HTTPStatus.BAD_REQUEST)
            return
        try:
            duomenys = json.loads(self.rfile.read(ilgis) or b"{}") if ilgis else {}
        except ValueError:
            duomenys = {}
        self.server.paskutinis_ping = time.time()
        try:
            if self.path == "/api/profilis":
                self._json({"ok": True, **issaugoti_profili(duomenys)})
            elif self.path == "/api/kopija/coc":
                self._json({"ok": True, **kopija_coc_sarasas(duomenys)})
            elif self.path == "/api/kopija/robotas":
                self._json({"ok": True, **kopija_roboto()})
            elif self.path == "/api/atidaryti_faila":
                atidaryti_faila(str(duomenys.get("kelias", "")))
                self._json({"ok": True})
            elif self.path == "/api/isjungti":
                self._json({"ok": True})
                self.server.isjungti.set()
            elif self.path == "/api/perkrauti":
                if roboto_dirba():
                    self._json({"ok": False, "klaida": "Robotas dirba – perkraukite jam baigus."})
                    return
                self._json({"ok": True})
                self.server.perkrauti = True
                self.server.isjungti.set()
            elif self.path.startswith("/api/v/"):
                try:
                    valdiklis = valdiklis_modulis()
                except RuntimeError as e:
                    self._json({"ok": False, "klaida": str(e)}, HTTPStatus.BAD_REQUEST)
                    return
                try:
                    self._json({"ok": True, **_roboto_post(self.path[len("/api/v/"):], duomenys)})
                except valdiklis.Klaida as e:
                    self._json({"ok": False, "klaida": str(e)}, HTTPStatus.BAD_REQUEST)
                except KeyError:
                    self._json({"klaida": "nėra"}, HTTPStatus.NOT_FOUND)
            elif self.path == "/api/robotas":
                naujas = paleisti_robota(str(duomenys.get("skirtukas", ""))[:20])
                self._json({"ok": True, "naujas": naujas})
            elif self.path == "/api/aplankas":
                self._json({"ok": True, "kelias": atidaryti_aplanka(str(duomenys.get("kas", "")))})
            elif self.path == "/api/atnaujinti":
                if self.server.atnaujinama:
                    self._json({"ok": False, "klaida": "jau atnaujinama"})
                    return
                self.server.atnaujinama = True
                try:
                    import atnaujinimas
                    pakeisti = atnaujinimas.atnaujinti()
                finally:
                    self.server.atnaujinama = False
                self._json({"ok": True, "pakeisti": pakeisti})
            else:
                self._json({"klaida": "nėra"}, HTTPStatus.NOT_FOUND)
        except Exception as e:  # noqa: BLE001
            log.exception("API %s", self.path)
            self._json({"ok": False, "klaida": str(e)[:300]}, HTTPStatus.INTERNAL_SERVER_ERROR)


def veikianti_versija(uostas: int = UOSTAS) -> str | None:
    """Jau veikiančio Registratoriaus versija (None – neveikia)."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{uostas}/api/info", timeout=2) as ats:
            d = json.loads(ats.read())
            return str(d.get("versija", "?")) if d.get("programa") == "registratorius" else None
    except Exception:  # noqa: BLE001
        return None


def jau_veikia(uostas: int = UOSTAS) -> bool:
    return veikianti_versija(uostas) is not None


def isjungti_sena(uostas: int = UOSTAS) -> None:
    """Po atnaujinimo dar gali veikti sena versija – paprašome išsijungti (seną – priverstinai)."""
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{uostas}/api/isjungti", data=b"{}", method="POST",
                                     headers={"X-Registratorius": "1", "Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=3).read()
    except Exception:  # noqa: BLE001 – senoje versijoje šito nėra
        if sys.platform == "win32":
            ps = (f"Get-NetTCPConnection -LocalPort {uostas} -State Listen -ErrorAction SilentlyContinue | "
                  "ForEach-Object { Stop-Process -Id $_.OwningProcess -Force }")
            subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, timeout=30,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(40):
        if not jau_veikia(uostas):
            return
        time.sleep(0.25)


def paleisti_serveri(uostas: int = UOSTAS) -> Serveris:
    for bandymas in range(40):  # po perkrovimo uostas gali būti atlaisvinamas dar kelias sekundes
        try:
            srv = Serveris(("127.0.0.1", uostas))
            break
        except OSError:
            if bandymas == 39 or uostas == 0:
                raise
            time.sleep(0.25)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


# --- Langas --------------------------------------------------------------------------------

def atidaryti_langa(uostas: int = UOSTAS) -> subprocess.Popen | None:
    """Chrome / Edge „programos“ langas su atskiru profiliu (CoC sandėlio duomenys laikomi jame)."""
    import tikrinimas
    adresas = f"http://127.0.0.1:{uostas}/"
    narsykle = tikrinimas.rasti_narsykle("chrome") or tikrinimas.rasti_narsykle("edge")
    if narsykle is None:
        import webbrowser
        webbrowser.open(adresas)
        return None
    PROFILIS.mkdir(exist_ok=True)
    return subprocess.Popen([str(narsykle[1]), f"--app={adresas}", f"--user-data-dir={PROFILIS}",
                             "--no-first-run", "--no-default-browser-check", "--window-size=1440,920",
                             "--disable-features=Translate"])


def nuoroda_darbalaukyje() -> None:
    """Vieną kartą sukuria „Registratorius“ nuorodą darbalaukyje (Windows)."""
    if sys.platform != "win32":
        return
    try:
        import robotas
        nuoroda = robotas.darbalaukis() / "Registratorius.lnk"
        if nuoroda.exists():
            return
        ikona = ARCH / "registratorius" / "ikona.ico"
        tikslas = ARCH / "Registratorius.bat"
        ps = ("$s=(New-Object -ComObject WScript.Shell).CreateShortcut($env:NUORODA);"
              "$s.TargetPath=$env:TIKSLAS;$s.WorkingDirectory=$env:DARBO;$s.WindowStyle=7;"
              "if(Test-Path $env:IKONA){$s.IconLocation=$env:IKONA};$s.Save()")
        aplinka = dict(os.environ, NUORODA=str(nuoroda), TIKSLAS=str(tikslas), DARBO=str(ARCH), IKONA=str(ikona))
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], env=aplinka,
                       check=False, capture_output=True, timeout=30,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as e:  # noqa: BLE001
        log.warning("Nepavyko sukurti nuorodos: %s", e)


def main() -> None:
    # pythonw neturi konsolės: be tikro stdout/stderr Playwright paleidžiamas procesas paveldi
    # netinkamą „handle“ ir robotas neatsidaro (WinError 6). Nukreipiame į failą.
    if sys.stdout is None or sys.stderr is None:
        isvestis = open(ARCH / "registratorius.isvestis.log", "a", encoding="utf-8", buffering=1)  # noqa: SIM115
        sys.stdout = sys.stdout or isvestis
        sys.stderr = sys.stderr or isvestis
    logging.basicConfig(filename=str(ARCH / "registratorius.log"), level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")
    # Jei serveris „nukrenta“ – priežastis lieka žurnale (gija ar net Python lygio gedimas).
    try:
        import faulthandler
        faulthandler.enable(open(ARCH / "registratorius.gedimai.log", "a", encoding="utf-8"))  # noqa: SIM115
    except Exception:  # noqa: BLE001
        pass
    threading.excepthook = lambda a: log.error("Gijos klaida %s", a.thread and a.thread.name,
                                               exc_info=(a.exc_type, a.exc_value, a.exc_traceback))
    perkrauta = "--perkrauta" in sys.argv
    if perkrauta:
        for _ in range(60):  # laukiame, kol sena kopija atlaisvins uostą
            if not jau_veikia():
                break
            time.sleep(0.25)
    versija = veikianti_versija()
    if versija == VERSIJA:
        atidaryti_langa()  # antras paleidimas – tik dar vienas langas
        return
    if versija is not None:
        log.info("Veikia sena versija %s – išjungiama", versija)
        isjungti_sena()
    srv = paleisti_serveri()
    nuoroda_darbalaukyje()
    langas = None if perkrauta else atidaryti_langa()
    log.info("Registratorius %s veikia http://127.0.0.1:%d", VERSIJA, UOSTAS)
    # Serveris veikia, kol atidarytas jo langas. Langas, uždengtas kitu (pvz. Excel), gali ilgai
    # nesiųsti „gyvybės ženklo“ – todėl pagal tylą išjungiama tik po labai ilgo laiko.
    pradzia = time.time()
    langas_uzdarytas = None
    while not srv.isjungti.wait(5):
        if robotas_veikia() or srv.atnaujinama or roboto_dirba():
            continue
        tyla = time.time() - srv.paskutinis_ping
        if langas is not None and langas.poll() is not None:
            gyvavo = time.time() - pradzia
            if gyvavo < 15:          # naršyklė perdavė langą jau veikiančiai – sekame pagal ženklus
                langas = None
                continue
            langas_uzdarytas = langas_uzdarytas or time.time()
            # langas uždarytas: palaukiame trumpai (gal atidaromas iš naujo), tada išsijungiame
            if time.time() - langas_uzdarytas > 20 and tyla > 20:
                break
            continue
        if langas is None and tyla > 1800 and time.time() - pradzia > 120:
            break
    srv.shutdown()
    srv.server_close()
    if srv.perkrauti:  # po atnaujinimo – nauja versija (langas lieka atidarytas ir persikrauna pats)
        subprocess.Popen([_pythonw(), str(ARCH / "registratorius.py"), "--perkrauta"], cwd=str(ARCH))


if __name__ == "__main__":
    main()
