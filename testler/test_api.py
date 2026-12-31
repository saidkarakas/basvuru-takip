from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from sunucu.depo import Depo
from sunucu.uygulama import bugun, olustur

ANAHTAR = "yalnizca-test-icin-anahtar"


@pytest.fixture
def c(tmp_path):
    with TestClient(olustur(Depo(str(tmp_path / "t.db")), ANAHTAR)) as c:
        c.headers["Authorization"] = f"Bearer {ANAHTAR}"
        yield c


def ekle(c, **k):
    r = c.post("/api/basvurular", json={"firma": "Örnek Yazılım", "pozisyon": "Backend stajyeri", **k})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.mark.parametrize("yol", ["/api/basvurular", "/api/ozet", "/takvim.ics", "/takvim.ics?anahtar=yanlis"])
def test_anahtarsiz_girilmez(c, yol):
    assert c.get(yol, headers={"Authorization": "Bearer yanlış".encode()}).status_code == 401


def test_kisa_anahtarla_acilmaz(tmp_path):
    with pytest.raises(RuntimeError):
        olustur(Depo(str(tmp_path / "t.db")), "kisa")


def test_ekle_ve_hatirlat(c):
    b = ekle(c, tarih=(bugun() - timedelta(days=9)).isoformat())
    assert b["durum"] == "gonderildi" and b["yapilacak"] == {"tur": "hatirlat", "gun": 9}


@pytest.mark.parametrize("bozuk", [
    {"firma": "   "}, {"durum": "belki"}, {"adres": "javascript:alert(1)"}, {"tarih": "31.02.2026"}, {"bilinmeyen": 1}])
def test_bozuk_veri_reddedilir(c, bozuk):
    assert c.post("/api/basvurular", json={"firma": "A", "pozisyon": "B", **bozuk}).status_code == 422
    assert c.get("/api/basvurular").json() == []


def test_durum_gecmisi(c):
    b = ekle(c, sonraki="2099-01-01", sonraki_is="Telefon görüşmesi")
    yol = f"/api/basvurular/{b['id']}/durum"
    c.post(yol, json={"durum": "gorusme"})
    b = c.post(yol, json={"durum": "gorusme"}).json()
    assert [g["durum"] for g in b["gecmis"]] == ["gonderildi", "gorusme"]
    assert b["sonraki"] is None


def test_kismi_degisiklik_digerlerini_silmez(c):
    b = ekle(c, notlar="Referans: okul")
    b = c.patch(f"/api/basvurular/{b['id']}", json={"firma": "Yeni Ad"}).json()
    assert (b["firma"], b["notlar"], b["pozisyon"]) == ("Yeni Ad", "Referans: okul", "Backend stajyeri")


def test_filtre_ve_silme(c):
    a, b = ekle(c), ekle(c, durum="hazirlik")
    assert [x["id"] for x in c.get("/api/basvurular?durum=hazirlik").json()] == [b["id"]]
    assert c.delete(f"/api/basvurular/{a['id']}").status_code == 204
    assert c.delete(f"/api/basvurular/{a['id']}").status_code == 404
    assert c.post(f"/api/basvurular/{a['id']}/durum", json={"durum": "ret"}).status_code == 404


def test_takvim(c):
    ekle(c, firma="A, B; C", sonraki="2027-02-28", sonraki_is="Görüşme")
    t = c.get(f"/takvim.ics?anahtar={ANAHTAR}").text
    assert "SUMMARY:Görüşme: A\\, B\\; C\r\n" in t and "DTEND;VALUE=DATE:20270301" in t


def test_veri_kalicidir(tmp_path):
    yol = str(tmp_path / "t.db")
    Depo(yol).ekle({"firma": "A", "pozisyon": "B", "adres": "", "notlar": "", "sonraki": None, "sonraki_is": ""}, "gonderildi", "2026-01-01")
    assert [b["firma"] for b in Depo(yol).hepsi()] == ["A"]
