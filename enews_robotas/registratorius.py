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
VERSIJA = "1.2"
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


# --- Roboto API (valdiklis.py) ----------------------------------------------------------------

def _b(d: dict, k: str) -> bool:
    return bool(d.get(k))


def _eil(d: dict) -> list[int]:
    return [int(x) for x in d.get("eilutes") or []]


def _roboto_get(veiksmas: str, q: dict) -> dict:
    import valdiklis as v
    v.paruosti()
    if veiksmas == "ivykiai":
        return v.ivykiai(int(q.get("nuo", ["0"])[0] or 0))
    if veiksmas == "masinos":
        return v.masinos(q.get("bandymas", ["0"])[0] == "1")
    if veiksmas == "nustatymai":
        return v.nustatymai()
    raise KeyError(veiksmas)


def _roboto_post(veiksmas: str, d: dict) -> dict:
    import valdiklis as v
    v.paruosti()
    veiksmai = {
        "patikra": lambda: v.patikra(_b(d, "bandymas")),
        "pradeti": lambda: v.pradeti(_eil(d) or None, _b(d, "zingsniais"), _b(d, "bandymas"), _b(d, "perziura")),
        "testi": lambda: v.testi(),
        "stabdyti": lambda: v.stabdyti(),
        "tesk_nuo_sustojimo": lambda: {"kiek": v.nuimti_spalva(_eil(d), False, _b(d, "bandymas"))},
        "is_naujo": lambda: {"kiek": v.nuimti_spalva(_eil(d), True, _b(d, "bandymas"))},
        "raudonos": lambda: {"eilutes": v.raudonos(_b(d, "bandymas"))},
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


def roboto_dirba() -> bool:
    try:
        import valdiklis
        return valdiklis.dirba()
    except Exception:  # noqa: BLE001
        return False


# --- HTTP ---------------------------------------------------------------------------------

class Serveris(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, adresas):
        super().__init__(adresas, Uzklausa)
        self.paskutinis_ping = time.time()
        self.atnaujinama = False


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
        if self.path.startswith("/api/") or self.path.endswith((".html", "/", "sw.js", "version.js")):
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
            else:
                self._json({"klaida": "nėra"}, HTTPStatus.NOT_FOUND)
            return
        super().do_GET()

    def do_POST(self):  # noqa: N802
        if not self._leidziama() or self.headers.get("X-Registratorius") != "1":
            self.send_error(HTTPStatus.FORBIDDEN)
            return
        ilgis = int(self.headers.get("Content-Length") or 0)
        try:
            duomenys = json.loads(self.rfile.read(ilgis) or b"{}") if ilgis else {}
        except ValueError:
            duomenys = {}
        self.server.paskutinis_ping = time.time()
        try:
            if self.path == "/api/profilis":
                self._json({"ok": True, **issaugoti_profili(duomenys)})
            elif self.path.startswith("/api/v/"):
                try:
                    import valdiklis
                except ImportError:
                    self._json({"ok": False, "klaida": "Trūksta roboto failų – Nustatymai → Atnaujinimas → "
                                                      "Atnaujinti, tada atidarykite iš naujo."}, HTTPStatus.BAD_REQUEST)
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


def jau_veikia(uostas: int = UOSTAS) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{uostas}/api/info", timeout=2) as ats:
            return json.loads(ats.read()).get("programa") == "registratorius"
    except Exception:  # noqa: BLE001
        return False


def paleisti_serveri(uostas: int = UOSTAS) -> Serveris:
    srv = Serveris(("127.0.0.1", uostas))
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
    if jau_veikia():
        atidaryti_langa()  # antras paleidimas – tik dar vienas langas
        return
    srv = paleisti_serveri()
    nuoroda_darbalaukyje()
    atidaryti_langa()
    log.info("Registratorius %s veikia http://127.0.0.1:%d", VERSIJA, UOSTAS)
    # Serveris veikia, kol langas „gyvas“ (puslapis kas 15 s siunčia /api/ping) arba dirba robotas.
    pradzia = time.time()
    while True:
        time.sleep(5)
        tyla = time.time() - srv.paskutinis_ping
        if robotas_veikia() or srv.atnaujinama or roboto_dirba():
            continue
        if tyla > 90 and time.time() - pradzia > 120:
            break
    srv.shutdown()


if __name__ == "__main__":
    main()
