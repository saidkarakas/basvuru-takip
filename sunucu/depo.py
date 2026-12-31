"""SQLite deposu. Durum geçmişi ayrı tabloda durur, başvurunun durumu her zaman son kayıttır."""
import sqlite3
import uuid
from contextlib import contextmanager

SEMA = """
CREATE TABLE IF NOT EXISTS basvuru (
  id TEXT PRIMARY KEY, firma TEXT NOT NULL, pozisyon TEXT NOT NULL,
  adres TEXT NOT NULL DEFAULT '', notlar TEXT NOT NULL DEFAULT '',
  sonraki TEXT, sonraki_is TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS gecmis (
  sira INTEGER PRIMARY KEY, basvuru_id TEXT NOT NULL REFERENCES basvuru(id) ON DELETE CASCADE,
  durum TEXT NOT NULL CHECK (durum IN ('hazirlik','gonderildi','gorusme','teklif','ret')), tarih TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS gecmis_basvuru ON gecmis(basvuru_id, sira);
"""
# Arayüzdeki düğmelerle aynı adımlar (arayuz/uygulama.js)
ILERI = {"hazirlik": ("gonderildi",), "gonderildi": ("gorusme", "ret"), "gorusme": ("teklif", "ret"), "teklif": (), "ret": ()}
ALANLAR = ("firma", "pozisyon", "adres", "notlar", "sonraki", "sonraki_is")


class GecersizAdim(ValueError):
    pass


class Depo:
    def __init__(self, yol: str):
        self.yol = yol
        c = sqlite3.connect(yol, timeout=10)
        try:
            c.execute("PRAGMA journal_mode = WAL")
            c.executescript(SEMA)
        finally:
            c.close()

    @contextmanager
    def baglan(self, islem: str = "DEFERRED"):
        """Bütün okuma ve yazmalar tek işlemde yapılır. Okuyup sonra yazan işlemler IMMEDIATE ister."""
        c = sqlite3.connect(self.yol, timeout=10)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys = ON")
        try:
            with c:
                c.execute(f"BEGIN {islem}")
                yield c
        finally:
            c.close()

    @staticmethod
    def _oku(c, id: str | None = None) -> list[dict]:
        kosul, deger = ("", ()) if id is None else (" WHERE {} = ?", (id,))
        kayit = {r["id"]: {**dict(r), "gecmis": []}
                 for r in c.execute("SELECT * FROM basvuru" + kosul.format("id"), deger)}
        for g in c.execute("SELECT * FROM gecmis" + kosul.format("basvuru_id") + " ORDER BY sira", deger):
            kayit[g["basvuru_id"]]["gecmis"].append({"durum": g["durum"], "tarih": g["tarih"]})
        for b in kayit.values():
            b["durum"] = b["gecmis"][-1]["durum"]
        return sorted(kayit.values(), key=lambda b: b["gecmis"][-1]["tarih"], reverse=True)

    def hepsi(self) -> list[dict]:
        with self.baglan() as c:
            return self._oku(c)

    def bir(self, id: str) -> dict | None:
        with self.baglan() as c:
            return next(iter(self._oku(c, id)), None)

    def ekle(self, veri: dict, durum: str, tarih: str) -> dict:
        id = uuid.uuid4().hex
        with self.baglan() as c:
            c.execute(f"INSERT INTO basvuru (id, {', '.join(ALANLAR)}) VALUES (?{', ?' * len(ALANLAR)})",
                      (id, *(veri[a] for a in ALANLAR)))
            c.execute("INSERT INTO gecmis (basvuru_id, durum, tarih) VALUES (?, ?, ?)", (id, durum, tarih))
            return self._oku(c, id)[0]

    def degistir(self, id: str, veri: dict) -> dict | None:
        alan = [a for a in ALANLAR if a in veri]
        with self.baglan("IMMEDIATE") as c:
            if alan:
                c.execute(f"UPDATE basvuru SET {', '.join(a + ' = ?' for a in alan)} WHERE id = ?",
                          (*(veri[a] for a in alan), id))
            return next(iter(self._oku(c, id)), None)

    def durum_yaz(self, id: str, durum: str, tarih: str) -> dict | None:
        """Durumu ilerletir. Aynı durum ikinci kez yazılmaz; eski randevu temizlenir."""
        with self.baglan("IMMEDIATE") as c:
            b = next(iter(self._oku(c, id)), None)
            if b is None or b["durum"] == durum:
                return b
            if durum not in ILERI[b["durum"]]:
                raise GecersizAdim(f"{b['durum']} durumundan {durum} durumuna geçilemez")
            if tarih < b["gecmis"][-1]["tarih"]:
                raise GecersizAdim("Tarih, önceki adımdan eski olamaz")
            c.execute("INSERT INTO gecmis (basvuru_id, durum, tarih) VALUES (?, ?, ?)", (id, durum, tarih))
            c.execute("UPDATE basvuru SET sonraki = NULL, sonraki_is = '' WHERE id = ?", (id,))
            return self._oku(c, id)[0]

    def sil(self, id: str) -> bool:
        with self.baglan() as c:
            return c.execute("DELETE FROM basvuru WHERE id = ?", (id,)).rowcount > 0
