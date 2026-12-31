import threading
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
    {"firma": "   "}, {"durum": "belki"}, {"adres": "javascript:alert(1)"}, {"tarih": "31.02.2026"}, {"tarih": "2999-01-01"},
    {"sonraki": "9999-12-31"}, {"bilinmeyen": 1}])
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


def takvim_yolu(c):
    return c.get("/api/takvim-adresi").json()["yol"]


def test_takvim(c):
    ekle(c, firma="A, B; C", sonraki="2027-02-28", sonraki_is="Görüşme")
    t = c.get(takvim_yolu(c)).text
    assert "SUMMARY:Görüşme: A\\, B\\; C\r\n" in t and "DTEND;VALUE=DATE:20270301" in t


def test_veri_kalicidir(tmp_path):
    yol = str(tmp_path / "t.db")
    Depo(yol).ekle({"firma": "A", "pozisyon": "B", "adres": "", "notlar": "", "sonraki": None, "sonraki_is": ""}, "gonderildi", "2026-01-01")
    assert [b["firma"] for b in Depo(yol).hepsi()] == ["A"]


def test_takvim_anahtari_yalnizca_takvimi_acar(c):
    yol = takvim_yolu(c)
    assert ANAHTAR not in yol
    assert c.get(f"/takvim.ics?anahtar={ANAHTAR}").status_code == 401
    assert c.get("/api/basvurular", headers={"Authorization": "Bearer " + yol.split("=")[1]}).status_code == 401


def test_takvim_satirlari_75_bayti_asmaz(c):
    ekle(c, firma="Ş" * 110, sonraki="2027-01-05")
    t = c.get(takvim_yolu(c)).text
    assert max(len(s.encode()) for s in t.split("\r\n")) <= 75
    assert "Ş" * 110 in t.replace("\r\n ", "")


def test_gecersiz_adimlar_reddedilir(c):
    b = ekle(c, tarih="2026-12-20")
    yol = f"/api/basvurular/{b['id']}/durum"
    assert c.post(yol, json={"durum": "hazirlik"}).status_code == 409
    assert c.post(yol, json={"durum": "gorusme", "tarih": "2026-12-01"}).status_code == 409
    assert len(c.get("/api/basvurular").json()[0]["gecmis"]) == 1


def test_buyuk_istek_ve_guvenlik_basliklari(c):
    assert c.post("/api/basvurular", content=b"x" * 70000).status_code == 413
    r = c.get("/")
    assert r.status_code == 200 and "default-src 'self'" in r.headers["content-security-policy"]


KAYIT = {"firma": "A", "pozisyon": "B", "adres": "", "notlar": "", "sonraki": None, "sonraki_is": ""}


def birlikte(*isler):
    hatalar = []

    def sar(f):
        try:
            f()
        except Exception as e:
            hatalar.append(e)
    t = [threading.Thread(target=sar, args=(f,)) for f in isler]
    [x.start() for x in t]
    [x.join() for x in t]
    assert not hatalar


def test_ayni_anda_okuma_ve_yazma(tmp_path):
    d = Depo(str(tmp_path / "t.db"))

    def yaz():
        for _ in range(60):
            d.sil(d.ekle(KAYIT, "gonderildi", "2026-01-01")["id"])

    def oku():
        for _ in range(200):
            d.hepsi()
    birlikte(yaz, yaz, oku, oku)


def test_ayni_anda_iki_kez_basilinca_tek_kayit(tmp_path):
    d = Depo(str(tmp_path / "t.db"))
    for _ in range(15):
        id = d.ekle(KAYIT, "gonderildi", "2026-01-01")["id"]
        kapi = threading.Barrier(4)

        def bas():
            kapi.wait()
            d.durum_yaz(id, "gorusme", "2026-01-02")
        birlikte(*[bas] * 4)
        assert len(d.bir(id)["gecmis"]) == 2
