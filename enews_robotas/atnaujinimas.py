"""Roboto atnaujinimas iš GitHub: parsisiunčia naujausius failus vietoj senų.

Jūsų nustatymai (nustatymai.json), Excel, Chrome profilis ir žurnalai neliečiami.
"""

from __future__ import annotations

import urllib.request
from pathlib import Path

ARCH = Path(__file__).resolve().parent
ADRESAS = ("https://raw.githubusercontent.com/rjotko-dotcom/coc-to-aiksteles/"
           "ccr-44a38a81-hew5zi/enews_robotas/")
FAILAI = [
    "robotas.py", "langas.py", "tikrinimas.py", "excel_eiles.py", "nustatymai.py",
    "netikras_enews.py", "atnaujinimas.py", "requirements.txt", "paleisti.bat", "README.md",
    "sablonas.xlsx", "bandymas/enews/hp_new.html", "bandymas/enews/pdi.html",
    "bandymas/enews/pranesimai.html", "spausdinimas.py", "eiga.py", "dokumentai.py",
    "registratorius.py", "valdiklis.py", "Registratorius.bat", "registratorius/index.html", "registratorius/app.js",
    "registratorius/app.css", "registratorius/ikona.ico", "registratorius/inter.woff2",
]
SAKA = "ccr-44a38a81-hew5zi"
ZIP_ADRESAS = f"https://codeload.github.com/rjotko-dotcom/coc-to-aiksteles/zip/refs/heads/{SAKA}"
VERSIJOS_ADRESAS = f"https://raw.githubusercontent.com/rjotko-dotcom/coc-to-aiksteles/{SAKA}/web/version.js"
COC = ARCH / "coc_web"


def atnaujinti_coc() -> bool:
    """CoC programa (web/ aplankas, ~50 MB) – tik jei pasikeitė jos versija. Grąžina True, jei atnaujinta.
    Pirma viskas išarchyvuojama į laikiną aplanką, tik tada pakeičiama – nutrūkus internetui sena lieka."""
    import io
    import shutil
    import zipfile
    with urllib.request.urlopen(VERSIJOS_ADRESAS, timeout=30) as ats:
        nauja_versija = ats.read()
    if (COC / "version.js").is_file() and (COC / "version.js").read_bytes() == nauja_versija:
        return False
    with urllib.request.urlopen(ZIP_ADRESAS, timeout=300) as ats:
        archyvas = zipfile.ZipFile(io.BytesIO(ats.read()))
    laikinas = ARCH / "coc_web.naujas"
    shutil.rmtree(laikinas, ignore_errors=True)
    kiek = 0
    for vardas in archyvas.namelist():
        dalys = vardas.split("/", 2)          # „coc-to-aiksteles-<šaka>/web/…“
        if len(dalys) < 3 or dalys[1] != "web" or vardas.endswith("/") or ".." in dalys[2]:
            continue
        tikslas = laikinas / dalys[2]
        tikslas.parent.mkdir(parents=True, exist_ok=True)
        tikslas.write_bytes(archyvas.read(vardas))
        kiek += 1
    if kiek < 20 or not (laikinas / "sandelis" / "index.html").is_file():
        shutil.rmtree(laikinas, ignore_errors=True)
        raise RuntimeError("CoC programos archyvas neišsamus")
    senas = ARCH / "coc_web.senas"
    shutil.rmtree(senas, ignore_errors=True)
    if COC.exists():
        COC.rename(senas)
    laikinas.rename(COC)
    shutil.rmtree(senas, ignore_errors=True)
    return True


def _adresas() -> str:
    """raw.githubusercontent kelias minutes rodo seną šakos turinį – imame konkretų naujausią „commit“,
    kad visi failai būtų iš tos pačios versijos."""
    try:
        req = urllib.request.Request(
            f"https://api.github.com/repos/rjotko-dotcom/coc-to-aiksteles/commits/{SAKA}",
            headers={"Accept": "application/vnd.github.sha", "User-Agent": "registratorius"})
        with urllib.request.urlopen(req, timeout=20) as ats:
            sha = ats.read().decode().strip()
        if len(sha) == 40 and all(c in "0123456789abcdef" for c in sha):
            return f"https://raw.githubusercontent.com/rjotko-dotcom/coc-to-aiksteles/{sha}/enews_robotas/"
    except Exception:  # noqa: BLE001 – tada šaka
        pass
    return ADRESAS


def failu_sarasas(adresas: str = ADRESAS) -> list[str]:
    """Failų sąrašas imamas iš NAUJOS atnaujinimas.py versijos – kad nauji failai atsirastų
    iš pirmo karto (nebereikia spausti „Atnaujinti“ du kartus)."""
    import ast
    try:
        with urllib.request.urlopen(adresas + "atnaujinimas.py", timeout=30) as ats:
            medis = ast.parse(ats.read())
        for mazgas in medis.body:
            if isinstance(mazgas, ast.Assign) and any(getattr(t, "id", "") == "FAILAI" for t in mazgas.targets):
                naujas = [x for x in ast.literal_eval(mazgas.value) if isinstance(x, str) and ".." not in x
                          and not x.startswith(("/", "\\"))]
                return list(dict.fromkeys(naujas + FAILAI))
    except Exception:  # noqa: BLE001 – tada naudojamas senas sąrašas
        pass
    return FAILAI


def atnaujinti() -> list[str]:
    """Grąžina pakeistų failų sąrašą. Pirma parsisiunčia viską, tik tada keičia –
    jei nutrūktų internetas, seni failai lieka sveiki."""
    nauji: dict[str, bytes] = {}
    adresas = _adresas()
    for f in failu_sarasas(adresas):
        with urllib.request.urlopen(adresas + f, timeout=30) as ats:
            turinys = ats.read()
        if not turinys:
            raise RuntimeError(f"tuščias failas {f}")
        if f.endswith(".py"):
            compile(turinys, f, "exec")  # sugadinto failo nerašome
        nauji[f] = turinys
    pakeisti = []
    for f, turinys in nauji.items():
        kelias = ARCH / f
        if kelias.exists() and kelias.read_bytes() == turinys:
            continue
        kelias.parent.mkdir(parents=True, exist_ok=True)
        kelias.write_bytes(turinys)
        pakeisti.append(f)
    try:
        if atnaujinti_coc():
            pakeisti.append("CoC programa")
    except Exception as e:  # noqa: BLE001 – robotas atnaujintas ir be CoC dalies
        pakeisti.append(f"(CoC programos atnaujinti nepavyko: {str(e)[:120]})")
    if "requirements.txt" in pakeisti:  # naujos bibliotekos (pvz. spausdinimui)
        import subprocess
        import sys
        r = subprocess.run([sys.executable, "-m", "pip", "install", "--disable-pip-version-check",
                            "-r", str(ARCH / "requirements.txt")], check=False, capture_output=True,
                           text=True, errors="replace",
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0:
            pakeisti.append("(bibliotekų įdiegti nepavyko – paleidus iš naujo bus bandoma dar kartą: "
                            + (r.stdout + r.stderr).strip().splitlines()[-1][:200] + ")")
    return pakeisti


if __name__ == "__main__":
    print("Pakeista:", ", ".join(atnaujinti()) or "nieko – jau naujausia versija")
