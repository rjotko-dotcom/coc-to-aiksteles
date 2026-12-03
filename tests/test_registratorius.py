"""Registratoriaus vietinis serveris: puslapiai, CoC programa, API apsauga."""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "enews_robotas"))
import registratorius  # noqa: E402


@pytest.fixture(scope="module")
def srv():
    s = registratorius.paleisti_serveri(0)          # laisvas uostas
    yield s
    s.shutdown()


def _get(srv, kelias, **antrastes):
    req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}{kelias}", headers=antrastes)
    return urllib.request.urlopen(req, timeout=10)


def test_langas_ir_coc(srv):
    with _get(srv, "/") as a:
        assert b"Registratorius" in a.read()
        assert a.headers["Cross-Origin-Embedder-Policy"] == "require-corp"
    if registratorius.coc_aplankas() is None:
        pytest.skip("CoC programos failų nėra")
    with _get(srv, "/coc/sandelis/") as a:
        assert b"CoC" in a.read()
    with _get(srv, "/coc/js/main.js") as a:
        assert a.headers["Content-Type"].startswith("text/javascript")


def test_info(srv):
    with _get(srv, "/api/info") as a:
        i = json.loads(a.read())
    assert i["programa"] == "registratorius" and "versija" in i


def test_apsauga(srv):
    with pytest.raises(urllib.error.HTTPError) as e:   # svetimas Host (DNS rebinding)
        _get(srv, "/api/info", Host="evil.example:80")
    assert e.value.code == 403
    req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/api/robotas", data=b"{}", method="POST")
    with pytest.raises(urllib.error.HTTPError) as e:   # be X-Registratorius antraštės
        urllib.request.urlopen(req, timeout=10)
    assert e.value.code == 403
    with pytest.raises(urllib.error.HTTPError) as e:   # išėjimas iš aplanko
        _get(srv, "/coc/../../enews_robotas/nustatymai.py")
    assert e.value.code == 404


def test_siandien(srv, tmp_path, monkeypatch):
    with _get(srv, "/api/siandien") as a:
        d = json.loads(a.read())
    assert "excel" in d and "pdi_siandien" in d


def _post(srv, kelias, duomenys):
    req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}{kelias}", data=json.dumps(duomenys).encode(),
                                 method="POST", headers={"X-Registratorius": "1", "Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=20).read())


def test_roboto_api_bandymo_excel(srv):
    pytest.importorskip("playwright")
    import netikras_enews
    (netikras_enews.ARCH / "bandymui.xlsx").unlink(missing_ok=True)
    with _get(srv, "/api/v/masinos?bandymas=1") as a:
        d = json.loads(a.read())
    assert d["excel_pavadinimas"] == "bandymui.xlsx" and len(d["eilutes"]) == 6   # tikras Excel nepaliečiamas
    zymos = {e["eilute"]: e["zyma"] for e in d["eilutes"]}
    assert zymos[1] == "atlikta" and zymos[5] == "blokuota" and zymos[2] == "paruosta"
    with _get(srv, "/api/v/ivykiai?nuo=0") as a:
        assert json.loads(a.read())["dirba"] is False
    info = _post(srv, "/api/v/pdi_info", {"tekstas": "TESTA000000000002 TESTA000000000002 TESTA000000000003",
                                         "bandymas": True})
    assert info["vinai"] == ["TESTA000000000002", "TESTA000000000003"] and info["kartojasi"] == 1


def test_nustatymu_api(srv, monkeypatch, tmp_path):
    pytest.importorskip("playwright")
    import nustatymai
    monkeypatch.setattr(nustatymai, "JSON_FAILAS", tmp_path / "n.json")
    with _get(srv, "/api/v/nustatymai") as a:
        d = json.loads(a.read())
    assert d["reiksmes"]["STULP_KODAS"] == ["E", "G", "I"] and "validate" in d["tekstu_pavadinimai"]
    assert _post(srv, "/api/v/nustatymai", {"reiksmes": {"RIDA": "7", "STULP_KODAS": "E, G, I"}})["ok"]
    assert json.loads((tmp_path / "n.json").read_text(encoding="utf-8")) == {"RIDA": "7"}
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(srv, "/api/v/nustatymai", {"reiksmes": {"STULP_VIN": "1"}})
    assert e.value.code == 400 and "raidė" in json.loads(e.value.read())["klaida"]
    (tmp_path / "n.json").unlink()
    nustatymai.perkrauti()                              # atgal į numatytuosius
    assert nustatymai.RIDA == "5"


def test_profilis(srv, tmp_path, monkeypatch):
    import base64
    import io
    from PIL import Image
    monkeypatch.setattr(registratorius, "PROFILIO_APLANKAS", tmp_path / "profilis")
    assert _post(srv, "/api/profilis", {"vardas": "Vardenis Pavardenis"})["vardas"] == "Vardenis Pavardenis"
    buf = io.BytesIO()
    Image.new("RGB", (20, 20), "red").save(buf, "JPEG")
    d = _post(srv, "/api/profilis", {"nuotrauka": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()})
    assert d["nuotrauka"] is True
    with _get(srv, "/api/profilis/nuotrauka") as a:
        assert a.headers["Content-Type"] == "image/jpeg" and a.read() == buf.getvalue()
    assert _post(srv, "/api/profilis", {"nuotrauka": ""})["nuotrauka"] is False


def test_atsargine_kopija(srv, tmp_path, monkeypatch):
    import zipfile
    import nustatymai
    monkeypatch.setattr(registratorius, "kopiju_aplankas", lambda: tmp_path / "kop")
    excel = tmp_path / "masinos.xlsx"
    excel.write_bytes(b"xlsx")
    monkeypatch.setattr(nustatymai, "perkrauti", lambda: None)
    monkeypatch.setattr(nustatymai, "EXCEL_FAILAS", str(excel))
    assert _post(srv, "/api/kopija/coc", {"records": [{"id": "a1", "vin": "TESTA000000000002", "thumb": "x"}]})["irasu"] == 1
    req = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/api/kopija/coc_pdf/a1", data=b"%PDF-1.4 x",
                                 method="POST", headers={"X-Registratorius": "1"})
    assert json.loads(urllib.request.urlopen(req, timeout=10).read())["ok"]
    d = _post(srv, "/api/kopija/robotas", {})
    assert d["coc_pdf"] == ["a1"] and d["paskutine"]
    sandelis = json.loads((tmp_path / "kop" / "coc" / "sandelis.json").read_text(encoding="utf-8"))
    assert sandelis["version"] == 1 and "thumb" not in sandelis["records"][0]     # tas pats formatas kaip sandėlio aplankas
    assert "excel/masinos.xlsx" in zipfile.ZipFile(d["zip"]).namelist()
    bad = urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/api/kopija/coc_pdf/..%2Fx", data=b"%PDF",
                                 method="POST", headers={"X-Registratorius": "1"})
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(bad, timeout=10)


def test_vin_kortele(srv, tmp_path, monkeypatch):
    pytest.importorskip("playwright")
    import robotas
    monkeypatch.setattr(robotas, "SPAUSDINTI", tmp_path)
    (tmp_path / "AAA009-TESTA000000000009-1-sertifikatas.pdf").write_bytes(b"%PDF")
    with _get(srv, "/api/v/vin?q=000009") as a:
        d = json.loads(a.read())
    m = next(x for x in d["masinos"] if x["vin"] == "TESTA000000000009")
    assert m["failai"][0]["pavadinimas"] == "Garantijos sertifikatas"
    with pytest.raises(urllib.error.HTTPError) as e:
        _get(srv, "/api/v/vin?q=12")
    assert e.value.code in (400, 500)


def test_ivedimas_be_excel(srv, monkeypatch, tmp_path):
    """Mašinos įvedamos lange – įrašomos į roboto Excel (sukuriamas, jei nėra), dubliai praleidžiami."""
    pytest.importorskip("playwright")
    import nustatymai
    import valdiklis
    excel = tmp_path / "naujas" / "masinos.xlsx"
    monkeypatch.setattr(valdiklis, "_excel", lambda bandymas=False: excel)
    r = _post(srv, "/api/v/prideti", {"eilutes": [
        {"vin": "testa000000000011", "kodas": "TST01-1T1T01-T0001", "pdi": "9.4", "tech": "2026-09-05", "numeris": "aaa 011"},
        {"vin": "TESTA000000000012", "kodas": "", "pdi": "", "tech": "", "numeris": ""},
        {"vin": "TESTA000000000011"}]})
    assert r["prideta"] == 2 and r["sukurtas"] and r["praleista"] == ["TESTA000000000011"]
    from excel_eiles import Sarasas
    m = Sarasas(excel, nustatymai).visos()
    assert [x.vin for x in m] == ["TESTA000000000011", "TESTA000000000012"]
    assert m[0].kodas == ("TST01", "1T1T01", "T0001") and m[0].numeris == "AAA011"
    assert m[0].pdi_data.strftime("%m.%d") == "09.04" and m[0].garantija.strftime("%m.%d") == "09.05"
    assert _post(srv, "/api/v/prideti", {"eilutes": [{"vin": "TESTA000000000013"}]})["eilutes"] == [4]
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(srv, "/api/v/prideti", {"eilutes": [{"vin": "TESTA0000000000I3"}]})
    assert e.value.code == 400 and "VIN" in json.loads(e.value.read())["klaida"]
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(srv, "/api/v/prideti", {"eilutes": [{"vin": "TESTA000000000014", "pdi": "13.45"}]})
    assert e.value.code == 400
    assert _post(srv, "/api/v/pasiulymas", {"vin": "TESTA000000000011"})["jau_excel"] is True


def test_ivedimas_kodas_5_6_5(srv, monkeypatch, tmp_path):
    pytest.importorskip("playwright")
    import valdiklis
    monkeypatch.setattr(valdiklis, "_excel", lambda bandymas=False: tmp_path / "m.xlsx")
    assert _post(srv, "/api/v/prideti", {"eilutes": [{"vin": "TESTA000000000031", "kodas": "TST011T1T01T0001"}]})["prideta"] == 1
    with pytest.raises(urllib.error.HTTPError) as e:
        _post(srv, "/api/v/prideti", {"eilutes": [{"vin": "TESTA000000000032", "kodas": "TST01-1T1T0-T0001"}]})
    assert "5-6-5" in json.loads(e.value.read())["klaida"]
