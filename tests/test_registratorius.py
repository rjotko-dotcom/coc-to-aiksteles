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
