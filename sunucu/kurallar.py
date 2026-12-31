"""Başvuru kuralları: ne zaman hatırlatma gerekir, yanıt oranı nedir.

Aynı kurallar arayüzde de var (arayuz/kurallar.js). İkisi testler/ornekler.json ile aynı örneklerden sınanır.
"""
from datetime import date
from statistics import median

DURUMLAR = ("hazirlik", "gonderildi", "gorusme", "teklif", "ret")
YANIT = {"gorusme", "teklif", "ret"}
SESSIZLIK = 7  # gün
GORUSME_SONRASI = 3


def gun(a: str, b: str) -> int:
    return (date.fromisoformat(b) - date.fromisoformat(a)).days


def yapilacak(b: dict, bugun: str) -> dict | None:
    """Başvuru için bugün yapılması gereken iş; yoksa None."""
    if b["durum"] in ("teklif", "ret"):
        return None
    if b.get("sonraki"):
        fark = gun(b["sonraki"], bugun)
        return {"tur": "randevu", "gun": fark} if fark >= 0 else None
    son = gun(b["gecmis"][-1]["tarih"], bugun)
    if b["durum"] == "gonderildi" and son >= SESSIZLIK:
        return {"tur": "hatirlat", "gun": son}
    if b["durum"] == "gorusme" and son >= GORUSME_SONRASI:
        return {"tur": "sonuc_sor", "gun": son}
    return None


def ozet(liste: list[dict]) -> dict:
    gonderilen = yanitlanan = 0
    sureler = []
    for b in liste:
        ilk = next((g["tarih"] for g in b["gecmis"] if g["durum"] != "hazirlik"), None)
        if ilk is None:
            continue
        gonderilen += 1
        yanit = next((g["tarih"] for g in b["gecmis"] if g["durum"] in YANIT), None)
        if yanit:
            yanitlanan += 1
            sureler.append(max(0, gun(ilk, yanit)))
    return {
        "gonderilen": gonderilen,
        "yanitlanan": yanitlanan,
        "oran": int(100 * yanitlanan / gonderilen + 0.5) if gonderilen else None,
        "ortanca_gun": median(sureler) if sureler else None,
    }
