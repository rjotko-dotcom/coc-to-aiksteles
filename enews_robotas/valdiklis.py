"""eNEWS roboto valdymas iš Registratoriaus lango (be Tkinter).

Robotas dirba atskiroje gijoje šiame procese; langas kas sekundę pasiima naujus
įvykius (žurnalo eilutes, eilučių būsenas, klausimą „Tęsti“, ataskaitą).
"""

from __future__ import annotations

import datetime as dt
import logging
import re
import shutil
import subprocess
import sys
import threading
from pathlib import Path

import nustatymai as N
import robotas
import tikrinimas
from excel_eiles import Masina, Sarasas, menuo_diena, uzrakintas

log = logging.getLogger("robotas")


class Klaida(Exception):
    """Klaida, kurią reikia parodyti žmogui (ne programos gedimas)."""


# --- Įvykiai ---------------------------------------------------------------------------------

class Ivykiai:
    def __init__(self, talpa: int = 2000):
        self._sarasas: list[dict] = []
        self._id = 0
        self._uzraktas = threading.Lock()
        self.talpa = talpa

    def prideti(self, tipas: str, **duomenys) -> None:
        with self._uzraktas:
            self._id += 1
            self._sarasas.append({"id": self._id, "tipas": tipas, "laikas": dt.datetime.now().strftime("%H:%M:%S"),
                                  **duomenys})
            if len(self._sarasas) > self.talpa:
                del self._sarasas[: len(self._sarasas) - self.talpa]

    def nuo(self, nuo_id: int) -> list[dict]:
        with self._uzraktas:
            return [i for i in self._sarasas if i["id"] > nuo_id]

    @property
    def paskutinis(self) -> int:
        return self._id


IVYKIAI = Ivykiai()


class ZurnaloRasytojas(logging.Handler):
    def emit(self, record):
        try:
            tekstas = record.getMessage()
        except Exception:  # noqa: BLE001
            return
        lygis = "klaida" if record.levelno >= logging.ERROR or "✖" in tekstas else (
            "gerai" if "✔" in tekstas else "info")
        IVYKIAI.prideti("log", tekstas=tekstas, lygis=lygis)


class WebValdymas(robotas.Valdymas):
    def __init__(self):
        super().__init__()
        self.testi = threading.Event()
        self.klausimas = ""

    def klausti(self, tekstas: str) -> None:
        self.testi.clear()
        self.klausimas = tekstas
        IVYKIAI.prideti("klausimas", tekstas=tekstas)
        try:
            while not self.testi.is_set():
                if self.stabdyti.is_set():
                    raise robotas.Sustabdyta()
                robotas.snausti(0.2)
        finally:
            self.klausimas = ""
            IVYKIAI.prideti("klausimas", tekstas="")

    def busena(self, m: Masina, tekstas: str) -> None:
        IVYKIAI.prideti("busena", eilute=m.eilute, tekstas=tekstas, zyma=_zyma_is_busenos(tekstas))

    def ataskaita(self, tekstas: str) -> None:
        log.info(tekstas)
        IVYKIAI.prideti("ataskaita", tekstas=tekstas)


V = WebValdymas()
_gija: threading.Thread | None = None
_darbas = ""
_pradeta = False


def paruosti() -> None:
    """Vieną kartą: robotas kalba per šį valdiklį, žurnalas – į failą ir į langą."""
    global _pradeta
    if _pradeta:
        return
    _pradeta = True
    robotas.V = V
    log.setLevel(logging.INFO)
    if not any(isinstance(h, ZurnaloRasytojas) for h in log.handlers):
        failas = logging.FileHandler(robotas.ARCH / "robotas.log", encoding="utf-8")
        failas.setFormatter(logging.Formatter("%(asctime)s %(message)s", "%H:%M:%S"))
        log.addHandler(failas)
        log.addHandler(ZurnaloRasytojas())
    log.propagate = False
    try:
        kiek = robotas.valyti_senus(int(N.SAUGOTI_DIENU))
        if kiek:
            log.info("Ištrinta senų failų (senesnių nei %s d.): %d", N.SAUGOTI_DIENU, kiek)
    except Exception:  # noqa: BLE001
        pass


def dirba() -> bool:
    return _gija is not None and _gija.is_alive()


def _paleisti(pavadinimas: str, funkcija, *args) -> None:
    global _gija, _darbas
    if dirba():
        raise Klaida("Robotas jau dirba.")
    V.stabdyti.clear()
    V.testi.clear()
    _darbas = pavadinimas

    def darbas():
        try:
            funkcija(*args)
        except robotas.Sustabdyta:
            log.info("■ Sustabdyta.")
        except Exception as e:  # noqa: BLE001
            log.exception("Robotas sustojo: %s", e)
        finally:
            IVYKIAI.prideti("baigta", darbas=pavadinimas)

    _gija = threading.Thread(target=darbas, daemon=True, name="robotas")
    IVYKIAI.prideti("pradeta", darbas=pavadinimas)
    _gija.start()


def busena() -> dict:
    return {"dirba": dirba(), "darbas": _darbas if dirba() else "", "klausimas": V.klausimas,
            "zingsniais": V.zingsniais, "paskutinis": IVYKIAI.paskutinis}


def ivykiai(nuo: int) -> dict:
    return {"ivykiai": IVYKIAI.nuo(nuo), **busena()}


def testi() -> None:
    V.testi.set()


def stabdyti() -> None:
    V.stabdyti.set()
    V.testi.set()
    log.info("■ Stabdoma… (dabartinė mašina nebus baigta ir liks nenuspalvinta)")


# --- Mašinos ---------------------------------------------------------------------------------

def _zyma_is_busenos(tekstas: str) -> str:
    t = tekstas.lower()
    if t.endswith("…"):
        return "dirbama"
    if t.startswith(("atlikta", "peržiūra")):
        return "atlikta"
    if t.startswith("akumuliatorius"):
        return "akumas"
    if t.startswith("sustabdyta"):
        return ""
    return "klaida"


def _eiga(bandymas: bool):
    import eiga
    import netikras_enews
    return eiga.Eiga((netikras_enews.ARCH if bandymas else robotas.ARCH) / "eiga.json")


def _zyma(m: Masina, pastabos: list) -> str:
    if m.nuspalvinta:
        b = m.busena.lower()
        if b.startswith("atlikta"):
            return "atlikta"
        if b.startswith("akumuliatorius"):
            return "akumas"
        if b.startswith("klaida"):
            return "klaida"
        return "nuspalvinta"
    if any(p.lygis == tikrinimas.KLAIDA for p in pastabos):
        return "blokuota"
    return "perspejimas" if pastabos else "paruosta"


def _excel(bandymas: bool = False) -> Path:
    """Bandymo režime – tikro Excel kopija (tikras failas nepaliečiamas)."""
    N.perkrauti()
    if bandymas:
        import netikras_enews
        kopija = netikras_enews.ARCH / "bandymui.xlsx"
        if not kopija.is_file():
            netikras_enews.paruosti_excel(N.EXCEL_FAILAS)
        return kopija
    return Path(N.EXCEL_FAILAS)


def nauja_bandymo_kopija() -> None:
    import netikras_enews
    N.perkrauti()
    netikras_enews.paruosti_excel(N.EXCEL_FAILAS)
    log.info("Bandymui – nauja Excel kopija.")


def _perskaityti(bandymas: bool = False) -> tuple[list[Masina], list]:
    kelias = _excel(bandymas)
    if not kelias.is_file():
        raise Klaida(f"Nerastas Excel failas: {kelias}")
    try:
        masinos = Sarasas(kelias, N).visos()
    except PermissionError:
        raise Klaida("Excel failas atidarytas kitoje programoje – uždarykite jį.") from None
    except Exception as e:  # noqa: BLE001
        raise Klaida(f"Nepavyko perskaityti Excel: {e}") from None
    return masinos, tikrinimas.duomenys(masinos)


def masinos(bandymas: bool = False) -> dict:
    kelias = _excel(bandymas)
    rez = {"excel": str(kelias), "excel_pavadinimas": kelias.name, "lapas": N.EXCEL_LAPAS or "pirmas lapas",
           "eilutes": [], "klaida": ""}
    try:
        sarasas, pastabos = _perskaityti(bandymas)
    except Klaida as e:
        rez["klaida"] = str(e)
        return rez
    pagal: dict[int, list] = {}
    for p in pastabos:
        pagal.setdefault(p.eilute, []).append(p)
    eiga_ = _eiga(bandymas)
    for m in sarasas:
        past = pagal.get(m.eilute, [])
        zyma = _zyma(m, past)
        tekstas = m.busena if m.nuspalvinta else "; ".join(p.tekstas for p in past)
        padaryta = "" if m.nuspalvinta else eiga_.santrauka(m.vin)
        rez["eilutes"].append({
            "eilute": m.eilute, "vin": m.vin, "kodas": list(m.kodas), "numeris": m.numeris,
            "pdi": m.pdi_data.strftime("%m.%d") if m.pdi_data else "",
            "tech": m.garantija.strftime("%m.%d") if m.garantija else "",
            "zyma": zyma, "tekstas": tekstas, "padaryta": padaryta,
            "pastabos": [{"lygis": p.lygis, "tekstas": p.tekstas} for p in past],
        })
    if not sarasas:
        rez["patarimas"] = _kur_vinai(kelias)
    return rez


def _kur_vinai(kelias: Path) -> str:
    """Kai nustatytame lape / stulpelyje VIN nerasta – pasakome, kur jų yra (kad būtų aišku, ką pakeisti)."""
    from excel_eiles import PANASU_I_VIN
    from openpyxl import load_workbook
    try:
        wb = load_workbook(kelias, read_only=True, data_only=True)
    except Exception as e:  # noqa: BLE001
        return f"Nepavyko atverti failo: {e}"
    radiniai: list[tuple[int, str, str]] = []
    try:
        for ws in wb.worksheets:
            kiek: dict[int, int] = {}
            for eil in ws.iter_rows(max_row=3000, values_only=True):
                for i, v in enumerate(eil):
                    if v is not None and PANASU_I_VIN.match(str(v).strip().upper()):
                        kiek[i] = kiek.get(i, 0) + 1
            for i, k in kiek.items():
                from openpyxl.utils import get_column_letter
                radiniai.append((k, ws.title, get_column_letter(i + 1)))
        lapai = [ws.title for ws in wb.worksheets]
    finally:
        wb.close()
    lapas = N.EXCEL_LAPAS or (lapai[0] if lapai else "")
    if not radiniai:
        return (f"Faile „{kelias.name}“ VIN numerių nerasta nė viename lape ({', '.join(lapai)}). "
                "Gal pasirinktas ne tas Excel failas?")
    radiniai.sort(reverse=True)
    k, lap, st = radiniai[0]
    return (f"Robotas ieško VIN lape „{lapas}“, stulpelyje {N.STULP_VIN}, bet ten jų nėra. "
            f"Daugiausia VIN rasta lape „{lap}“, stulpelyje {st} ({k} vnt.) – "
            "pakeiskite lapą / stulpelius Nustatymuose → Excel arba pasirinkite kitą failą.")


def patikra(bandymas: bool = False) -> dict:
    sarasas, pastabos = _perskaityti(bandymas)
    aplinka = tikrinimas.aplinka(N, robotas.PROFILIS, str(_excel(bandymas)), bandymas)
    blok = tikrinimas.blokuojamos_eilutes(pastabos)
    darbo = [m for m in sarasas if not m.nuspalvinta and m.eilute not in blok]
    return {"aplinka": [{"lygis": p.lygis, "tekstas": p.tekstas} for p in aplinka],
            "paruosta": len(darbo), "blokuota": len(blok),
            "galima": not any(p.lygis == tikrinimas.KLAIDA for p in aplinka) and bool(darbo)}


def pradeti(eilutes: list[int] | None, zingsniais: bool, bandymas: bool, perziura: bool) -> dict:
    if dirba():
        raise Klaida("Robotas jau dirba.")
    p = patikra(bandymas)
    if any(x["lygis"] == tikrinimas.KLAIDA for x in p["aplinka"]):
        raise Klaida("Kompiuterio patikra: " + "; ".join(x["tekstas"] for x in p["aplinka"]
                                                         if x["lygis"] == tikrinimas.KLAIDA))
    sarasas_, pastabos = _perskaityti(bandymas)
    blok = tikrinimas.blokuojamos_eilutes(pastabos)
    darbo = [m for m in sarasas_ if not m.nuspalvinta and m.eilute not in blok]
    if eilutes:
        norimos = set(eilutes)
        darbo = [m for m in darbo if m.eilute in norimos]
    if not darbo:
        raise Klaida("Nėra paruoštų mašinų (be klaidų ir nepadarytų).")
    V.zingsniais = zingsniais
    log.info("▶ Pradedama: %d mašinų%s.", len(darbo),
             " (BANDYMAS)" if bandymas else " (PERŽIŪRA)" if perziura else "")
    _paleisti("masinos", robotas.vykdyti, Sarasas(_excel(bandymas), N), darbo, False, bandymas, perziura)
    return {"pradeta": len(darbo), "praleista": len(blok)}


def _galima_rasyti(bandymas: bool = False) -> Path:
    if dirba():
        raise Klaida("Robotas dirba – pabandykite jam baigus.")
    kelias = _excel(bandymas)
    if uzrakintas(str(kelias)):
        raise Klaida("Excel failas atidarytas – uždarykite jį ir bandykite dar kartą.")
    return kelias


def nuimti_spalva(eilutes: list[int], is_naujo: bool, bandymas: bool = False) -> int:
    """is_naujo=False – tęsti nuo ten, kur sustojo; True – visi žingsniai iš naujo."""
    kelias = _galima_rasyti(bandymas)
    s = Sarasas(kelias, N)
    pagal = {m.eilute: m for m in s.visos()}
    e = _eiga(bandymas)
    for eil in eilutes:
        s.nuimti_spalva(int(eil))
        if is_naujo and int(eil) in pagal:
            e.isvalyti(pagal[int(eil)].vin)
    s.issaugoti()
    log.info("%d eil. %s.", len(eilutes), "bus daromos iš naujo" if is_naujo else "bus tęsiamos nuo ten, kur sustojo")
    return len(eilutes)


def raudonos(bandymas: bool = False) -> list[int]:
    sarasas_, _ = _perskaityti(bandymas)
    return [m.eilute for m in sarasas_ if m.nuspalvinta and m.busena.lower().startswith("klaida")]


def taisyti(eilute: int, reiksmes: dict, bandymas: bool = False) -> None:
    kelias = _galima_rasyti(bandymas)
    for k in ("pdi", "tech"):
        if reiksmes.get(k) and menuo_diena(reiksmes[k], dt.date.today()) is None:
            raise Klaida("Data turi būti MM.DD, pvz. 09.24")
    stulp = {"vin": N.STULP_VIN, "kodas1": N.STULP_KODAS[0], "kodas2": N.STULP_KODAS[1],
             "kodas3": N.STULP_KODAS[2], "pdi": N.STULP_PDI_DATA, "tech": N.STULP_GARANTIJA,
             "numeris": N.STULP_NUMERIS}
    s = Sarasas(kelias, N)
    for k, v in reiksmes.items():
        if k in stulp:
            s.irasyti(int(eilute), stulp[k], str(v).strip().upper())
    try:
        s.issaugoti()
    except PermissionError:
        raise Klaida("Excel failas atidarytas – neišsaugota.") from None
    log.info("Pataisyta %s eil.", eilute)


_KODO_RE = re.compile(r"^[A-Z0-9]{2,12}$")


def _sutvarkyti_nauja(e: dict) -> dict:
    """Įvesta ranka eilutė → reikšmės Excel'iui (kodas gali būti vienas laukas „A-B-C“ arba trys)."""
    vin = re.sub(r"[^A-Z0-9]", "", str(e.get("vin", "")).upper())
    kodas = [str(e.get(f"kodas{i}", "")).strip().upper() for i in (1, 2, 3)]
    if not any(kodas) and e.get("kodas"):
        dalys = [x for x in re.split(r"[\s\-–/]+", str(e["kodas"]).strip().upper()) if x]
        kodas = (dalys + ["", "", ""])[:3] if len(dalys) <= 3 else [dalys[0], dalys[1], "".join(dalys[2:])]
    if any(kodas):
        be = "".join(re.sub(r"[^A-Z0-9]", "", x) for x in kodas)
        if len(be) != 16:
            raise Klaida(f"{vin}: testo kodas turi būti 5-6-5 simboliai (dabar „{'-'.join(kodas)}“)")
        kodas = [be[:5], be[5:11], be[11:]]
    rez = {"vin": vin, "kodas": kodas, "numeris": re.sub(r"\s", "", str(e.get("numeris", "")).upper())}
    for k in ("pdi", "tech"):
        x = str(e.get(k, "")).strip().replace(",", ".").replace("/", ".").replace("-", ".")
        pilna = re.fullmatch(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", x)
        if pilna:
            x = f"{pilna.group(2)}.{pilna.group(3)}"
        if x:
            d = menuo_diena(x, dt.date.today())
            if d is None:
                raise Klaida(f"{vin or 'Eilutė'}: data „{x}“ turi būti MM.DD, pvz. 09.24")
            x = d.strftime("%m.%d")
        rez[k] = x
    if not robotas_vin_tinka(vin):
        raise Klaida(f"VIN „{vin}“ netinkamas – turi būti 17 simbolių (be I, O, Q).")
    return rez


def robotas_vin_tinka(vin: str) -> bool:
    from excel_eiles import VIN_RE
    return bool(VIN_RE.match(vin))


def prideti(eilutes: list[dict], bandymas: bool = False) -> dict:
    """Ranka įvestos mašinos įrašomos į roboto Excel (į pirmas laisvas eilutes, į nustatytus stulpelius)."""
    from excel_eiles import sukurti_sablona
    from openpyxl.utils import column_index_from_string
    naujos = [_sutvarkyti_nauja(e) for e in eilutes if str(e.get("vin", "")).strip()]
    if not naujos:
        raise Klaida("Nėra ką pridėti – įveskite bent vieną VIN.")
    if dirba():
        raise Klaida("Robotas dirba – pabandykite jam baigus.")
    kelias = _excel(bandymas)
    sukurtas = False
    if not kelias.is_file():
        kelias.parent.mkdir(parents=True, exist_ok=True)
        sukurti_sablona(kelias, N)
        sukurtas = True
    elif uzrakintas(str(kelias)):
        raise Klaida("Excel failas atidarytas – uždarykite jį ir bandykite dar kartą.")
    s = Sarasas(kelias, N)
    jau = {m.vin for m in s.visos()}
    stulpeliai = [N.STULP_VIN, *N.STULP_KODAS, N.STULP_PDI_DATA, N.STULP_GARANTIJA, N.STULP_NUMERIS, N.STULP_BUSENA]
    paskutine = 1
    for eil in range(1, s.ws.max_row + 1):
        if any(s.ws.cell(row=eil, column=column_index_from_string(c)).value not in (None, "") for c in stulpeliai):
            paskutine = eil
    prideta, praleista = [], []
    for m in naujos:
        if m["vin"] in jau:
            praleista.append(m["vin"])
            continue
        jau.add(m["vin"])
        paskutine += 1
        reiksmes = [(N.STULP_VIN, m["vin"]), *zip(N.STULP_KODAS, m["kodas"]), (N.STULP_PDI_DATA, m["pdi"]),
                    (N.STULP_GARANTIJA, m["tech"]), (N.STULP_NUMERIS, m["numeris"])]
        for st, x in reiksmes:
            c = s._r(st, paskutine)
            c.number_format = "@"  # kad Excel nepaverstų 09.10 į 9.1
            c.value = x or None
        prideta.append(paskutine)
    if prideta:
        try:
            s.issaugoti()
        except PermissionError:
            raise Klaida("Excel failas atidarytas – neišsaugota.") from None
    log.info("Pridėta ranka: %d eil. (praleista jau esančių: %d)", len(prideta), len(praleista))
    return {"prideta": len(prideta), "eilutes": prideta, "praleista": praleista, "sukurtas": sukurtas,
            "excel": str(kelias)}


def pasiulymas(vin: str, bandymas: bool = False) -> dict:
    """Ką jau žinome apie VIN (ankstesnės partijos, PDI lapai) – kad nereikėtų vesti iš naujo."""
    vin = re.sub(r"[^A-Z0-9]", "", vin.upper())
    rez: dict = {"jau_excel": False, "pdi_lapas": False}
    if len(vin) != 17:
        return rez
    kelias = _excel(bandymas)
    try:
        rez["jau_excel"] = kelias.is_file() and any(m.vin == vin for m in Sarasas(kelias, N).visos())
    except Exception:  # noqa: BLE001 – atidarytas Excel ir pan.
        pass
    try:
        info = vin_info(vin)
    except Klaida:
        return rez
    for d in info["masinos"]:
        if d["vin"] != vin:
            continue
        rez["pdi_lapas"] = bool(d["pdi"])
        for x in d["excel"]:
            if x["saltinis"] == "Roboto Excel":
                continue
            rez.update({"kodas": x["kodas"].split("-") if x["kodas"].strip("-") else [], "pdi": x["pdi"],
                        "tech": x["tech"], "numeris": x["numeris"], "saltinis": f"{x['saltinis']} ({x['failas']})"})
            break
    return rez


def spausdinti_is_naujo(eilutes: list[int], bandymas: bool = False) -> int:
    if dirba():
        raise Klaida("Robotas dirba – pabandykite jam baigus.")
    if bandymas:
        raise Klaida("Bandymo režime nespausdinama.")
    import spausdinimas
    sarasas_, _ = _perskaityti()
    pagal = {m.eilute: m for m in sarasas_}
    darbai = []
    for eil in eilutes:
        m = pagal.get(int(eil))
        if m is None:
            continue
        failai = {1: sorted(robotas.SPAUSDINTI.glob(f"*{m.vin}-1-*.pdf")),
                  2: sorted(robotas.SPAUSDINTI.glob(f"*{m.vin}-2-*.pdf"))}
        if not failai[1] or not failai[2]:
            log.info("✖ %s eil. (%s): aplanke „spausdinti“ nėra abiejų failų", m.eilute, m.numeris)
            continue
        darbai += [(failai[nr][-1], rusis) for nr, rusis in spausdinimas.planas()]
    if not darbai:
        raise Klaida("Nėra ką spausdinti (žr. žurnalą).")

    def darbas():
        for failas, rusis in darbai:
            try:
                spausdinimas.spausdinti(failas, rusis)
                log.info("✔ atspausdinta %s (%s)", failas.name, rusis)
            except Exception as e:  # noqa: BLE001
                log.error("✖ nepavyko %s (%s): %s", failas.name, rusis, e)
    threading.Thread(target=darbas, daemon=True).start()
    return len(darbai)


def diagnostika() -> None:
    log.info("Diagnostika: eikite per eNEWS langus ir kiekviename spauskite „Tęsti“.")
    _paleisti("diagnostika", robotas.diagnostika)


# --- PDI lapai -------------------------------------------------------------------------------

def _pdi_baze(bandymas: bool) -> Path:
    import netikras_enews
    return (netikras_enews.ARCH / "pdi_lapai") if bandymas else robotas.pdi_aplankas().parent


def pdi_info(tekstas: str, bandymas: bool = False) -> dict:
    vinai = robotas.vinai_is_teksto(tekstas)
    baze = _pdi_baze(bandymas)
    try:
        jau = robotas.jau_atsiusti_pdi(vinai, baze)
    except OSError:
        jau = {}
    siandien = baze / f"{dt.date.today():%Y-%m-%d}"
    failai = sorted(siandien.glob("PDI_*.pdf"), key=lambda p: p.stat().st_mtime, reverse=True) if siandien.is_dir() else []
    return {"vinai": vinai, "kartojasi": robotas.vin_kartojasi(tekstas),
            "jau": {v: p.parent.name for v, p in jau.items()}, "aplankas": str(siandien),
            "siandien": [{"vardas": p.name, "laikas": dt.datetime.fromtimestamp(p.stat().st_mtime).strftime("%H:%M")}
                         for p in failai[:200]]}


def pdi_pradeti(tekstas: str, praleisti_jau: bool, zingsniais: bool, bandymas: bool) -> dict:
    info = pdi_info(tekstas, bandymas)
    vinai = info["vinai"]
    if praleisti_jau:
        vinai = [v for v in vinai if v not in info["jau"]]
    if not vinai:
        raise Klaida("Nėra naujų VIN – visi jau atsisiųsti arba nieko neįklijuota.")
    V.zingsniais = zingsniais
    log.info("▶ PDI lapai: %d VIN.", len(vinai))
    _paleisti("pdi", robotas.vykdyti_pdi_lapus, vinai, bandymas, praleisti_jau)
    return {"pradeta": len(vinai)}


def vinai_is_excel(kelias: str) -> list[str]:
    try:
        return robotas.vinai_is_excel(kelias)
    except PermissionError:
        raise Klaida("Excel failas atidarytas – uždarykite jį.") from None


# --- Nustatymai ------------------------------------------------------------------------------

LAUKAI = ["EXCEL_FAILAS", "EXCEL_LAPAS", "STULP_VIN", "STULP_KODAS", "STULP_PDI_DATA", "STULP_GARANTIJA",
          "STULP_NUMERIS", "STULP_BUSENA", "PORTALO_ADRESAS", "NARSYKLE", "RIDA", "DATOS_FORMATAS",
          "LAUKTI_SEK", "SAUGOTI_DIENU", "PDI_APLANKAS", "ATSARGINIU_APLANKAS", "SPAUSDINTUVAS_PAPRASTAS", "SPAUSDINTUVAS_LIPNUS",
          "SPAUSDINIMO_PLANAS", "PAPRASTAS_SPALVOTAI", "KLAUSTI_PRIES_LIPNU", "TEKSTAI"]


def _spausdinimo_busena(rusis: str) -> str:
    try:
        import spausdinimas
        b = spausdinimas.busena(rusis)
    except Exception:  # noqa: BLE001
        return ""
    if b == "nenustatyta":
        return "Dar nenustatyta" if rusis == "lipnus" else "Spausdintuvo numatytosios + spalvotai"
    return b.replace("✔ ", "")


def nustatymai() -> dict:
    N.perkrauti()
    d = N.dabartines()
    try:
        import spausdinimas
        ankstesnes = {r: spausdinimas.yra_ankstesnes(r) for r in ("lipnus", "paprastas")}
    except Exception:  # noqa: BLE001
        ankstesnes = {"lipnus": False, "paprastas": False}
    return {
        "reiksmes": {k: d[k] for k in LAUKAI},
        "numatytieji_tekstai": N.NUMATYTIEJI["TEKSTAI"],
        "tekstu_pavadinimai": N.TEKSTU_PAVADINIMAI,
        "spausdintuvai": tikrinimas.spausdintuvai() or [],
        "spausdinimas": {r: {"busena": _spausdinimo_busena(r), "ankstesnes": ankstesnes[r]}
                         for r in ("lipnus", "paprastas")},
        "narsykles": {v: bool(tikrinimas.rasti_narsykle(v)) for v in ("chrome", "brave", "edge")},
    }


def issaugoti_nustatymus(reiksmes: dict) -> None:
    nauji = N.dabartines()
    for k, v in reiksmes.items():
        if k not in LAUKAI:
            continue
        if k == "STULP_KODAS":
            dalys = v if isinstance(v, list) else str(v).replace(";", ",").split(",")
            dalys = [str(x).strip().upper() for x in dalys if str(x).strip()]
            if len(dalys) != 3 or not all(x.isalpha() for x in dalys):
                raise Klaida("Midtronics kodui reikia 3 stulpelių raidžių, pvz. E, G, I")
            nauji[k] = dalys
        elif k in ("LAUKTI_SEK", "SAUGOTI_DIENU"):
            if not str(v).strip().isdigit():
                raise Klaida(f"Turi būti skaičius: {v!r}")
            nauji[k] = int(str(v).strip())
        elif k.startswith("STULP_"):
            if not str(v).strip().isalpha():
                raise Klaida(f"Stulpelis turi būti raidė: {v!r}")
            nauji[k] = str(v).strip().upper()
        elif k in ("PAPRASTAS_SPALVOTAI", "KLAUSTI_PRIES_LIPNU"):
            nauji[k] = bool(v)
        elif k == "TEKSTAI":
            nauji[k] = {kk: str(vv).strip() for kk, vv in dict(v).items() if kk in N.NUMATYTIEJI["TEKSTAI"]}
        else:
            nauji[k] = str(v).strip()
    nauji["NARSYKLE"] = (nauji["NARSYKLE"] or "auto").lower()
    if nauji["NARSYKLE"] not in ("auto", "chrome", "brave", "edge"):
        raise Klaida("Naršyklė turi būti: auto, chrome, brave arba edge")
    if not re.fullmatch(r"\s*[12]\s*:\s*(paprastas|lipnus)\s*(,\s*[12]\s*:\s*(paprastas|lipnus)\s*)*",
                        nauji["SPAUSDINIMO_PLANAS"].lower()):
        raise Klaida("„Ką kaip spausdinti“ turi būti pvz.: 1:lipnus, 2:lipnus")
    try:
        dt.date(2026, 9, 22).strftime(nauji["DATOS_FORMATAS"])
    except ValueError:
        raise Klaida("Neteisingas datos formatas") from None
    N.issaugoti(nauji)
    log.info("✔ Nustatymai išsaugoti.")


def nustatyti_spausdinima(rusis: str, is_naujo: bool) -> bool:
    import spausdinimas
    vardas = spausdinimas.spausdintuvo_vardas(rusis)
    log.info("Atidaromos spausdintuvo „%s“ nuostatos (%s)…", vardas, rusis)
    ok = spausdinimas.nustatyti_langu(rusis, 0, is_naujo=is_naujo)
    if ok:
        log.info("✔ %s spausdinimo nuostatos įsimintos.", rusis)
    return ok


def grazinti_spausdinima(rusis: str) -> None:
    import spausdinimas
    if not spausdinimas.grazinti_ankstesnes(rusis):
        raise Klaida("Ankstesnių nuostatų nėra.")
    log.info("↶ %s spausdinimo nuostatos grąžintos.", rusis)


def bandomasis_lapas(rusis: str) -> None:
    if dirba():
        raise Klaida("Robotas dirba – pabandykite jam baigus.")
    import netikras_enews
    import spausdinimas
    kelias = robotas.SPAUSDINTI / f"bandomasis-{rusis}.pdf"
    kelias.parent.mkdir(exist_ok=True)
    kelias.write_bytes(netikras_enews.pdf([f"BANDOMASIS LAPAS - {rusis.upper()}", "",
                                           f"Spausdintuvas: {spausdinimas.spausdintuvo_vardas(rusis)}",
                                           f"{dt.datetime.now():%Y-%m-%d %H:%M}"]))

    def darbas():
        try:
            spausdinimas.spausdinti(kelias, rusis)
            log.info("✔ Bandomasis lapas (%s) nusiųstas spausdintuvui.", rusis)
        except Exception as e:  # noqa: BLE001
            log.error("✖ Nepavyko atspausdinti (%s): %s", rusis, e)
    threading.Thread(target=darbas, daemon=True).start()


def pamirsti_prisijungima() -> int:
    if dirba():
        raise Klaida("Robotas dirba – sustabdykite jį ir uždarykite jo naršyklę.")
    istrinta = 0
    for aplankas in robotas.ARCH.glob("*_profilis"):
        if aplankas.name == "registratorius_profilis":
            continue
        try:
            shutil.rmtree(aplankas)
            istrinta += 1
        except OSError as e:
            raise Klaida(f"Nepavyko ištrinti {aplankas.name} – ar uždaryta roboto naršyklė? {e}") from None
    log.info("✔ B2B prisijungimas pamirštas (%d prof.).", istrinta)
    return istrinta


# --- Failo pasirinkimas (Windows langas) -----------------------------------------------------

def pasirinkti_faila(filtras: str = "Excel|*.xlsx;*.xlsm") -> str | None:
    """Windows failo pasirinkimo langas (per PowerShell – naršyklė pilno kelio neduoda)."""
    if sys.platform != "win32":
        raise Klaida("Failo pasirinkimas veikia tik Windows")
    ps = ("Add-Type -AssemblyName System.Windows.Forms;"
          "$f=New-Object System.Windows.Forms.OpenFileDialog;$f.Filter=$env:FILTRAS;"
          "$f.InitialDirectory=[Environment]::GetFolderPath('Desktop');"
          "$w=New-Object System.Windows.Forms.Form;$w.TopMost=$true;"
          "if($f.ShowDialog($w) -eq 'OK'){[Console]::OutputEncoding=[Text.Encoding]::UTF8;$f.FileName}")
    import os
    r = subprocess.run(["powershell", "-NoProfile", "-STA", "-Command", ps], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=dict(os.environ, FILTRAS=filtras), timeout=600,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    kelias = r.stdout.strip()
    return kelias or None


def atidaryti_excel(bandymas: bool = False) -> None:
    kelias = _excel(bandymas)
    if not kelias.is_file():
        raise Klaida(f"Nerastas {kelias}")
    if sys.platform == "win32":
        import os
        os.startfile(kelias)  # noqa: S606


# --- VIN kortelė -------------------------------------------------------------------------------

def vin_info(uzklausa: str) -> dict:
    """Viskas, ką robotas žino apie mašiną: roboto Excel ir partijų eilutės, žingsniai, PDI lapai,
    atsisiųsti sertifikatai. (CoC sandėlio duomenis prideda langas – jie naršyklės atmintyje.)"""
    q = re.sub(r"[^A-Z0-9]", "", uzklausa.upper())
    if len(q) < 4:
        raise Klaida("Įveskite bent 4 VIN pabaigos simbolius arba numerį.")
    N.perkrauti()
    rasta: dict[str, dict] = {}

    def irasas(vin: str) -> dict:
        return rasta.setdefault(vin, {"vin": vin, "excel": [], "zingsniai": "", "pdi": [], "failai": []})

    def tinka(m: Masina) -> bool:
        return m.vin.endswith(q) or (len(q) >= 6 and q in m.vin) or m.numeris.replace(" ", "") == q

    saltiniai = [(Path(N.EXCEL_FAILAS), "Roboto Excel")]
    partijos = robotas.darbalaukis() / "eNEWS partijos"
    if partijos.is_dir():
        saltiniai += [(p, f"Partija {p.stem.replace('partija_', '')}") for p in
                      sorted(partijos.glob("*.xlsx"), key=lambda p: p.stat().st_mtime, reverse=True)[:30]]
    for kelias, pav in saltiniai:
        if not kelias.is_file() or kelias.name.startswith("~$"):
            continue
        try:
            for m in Sarasas(kelias, N).visos():
                if tinka(m):
                    irasas(m.vin)["excel"].append({
                        "saltinis": pav, "failas": kelias.name, "eilute": m.eilute, "numeris": m.numeris,
                        "kodas": "-".join(m.kodas), "pdi": m.pdi_data.strftime("%m.%d") if m.pdi_data else "",
                        "tech": m.garantija.strftime("%m.%d") if m.garantija else "",
                        "zyma": _zyma(m, []), "busena": m.busena})
        except Exception:  # noqa: BLE001 – atidarytas ar svetimas Excel – praleidžiame
            continue
    pdi_baze = robotas.pdi_aplankas().parent
    if pdi_baze.is_dir():
        for f in pdi_baze.glob(f"*/PDI_*{q}*.pdf"):
            vin = f.stem[4:].upper()
            if vin.endswith(q) or q in vin:
                irasas(vin)["pdi"].append({"data": f.parent.name, "kelias": str(f)})
    if robotas.SPAUSDINTI.is_dir():
        for f in robotas.SPAUSDINTI.glob(f"*{q}*.pdf"):
            m = re.search(r"([A-HJ-NPR-Z0-9]{17})", f.name.upper())
            if m and (m.group(1).endswith(q) or q in m.group(1)):
                rusis = "Garantijos sertifikatas" if "-1-" in f.name else "TP planas" if "-2-" in f.name else f.name
                irasas(m.group(1))["failai"].append({"pavadinimas": rusis, "kelias": str(f),
                                                     "data": dt.datetime.fromtimestamp(f.stat().st_mtime).strftime("%Y-%m-%d")})
    e = _eiga(False)
    for vin, d in rasta.items():
        d["zingsniai"] = e.santrauka(vin)
    return {"q": q, "masinos": list(rasta.values())}
