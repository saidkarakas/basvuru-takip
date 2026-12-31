"""Başvuru Takip API'si. Tek kullanıcılıdır: her istek ANAHTAR ortam değişkenindeki anahtarı taşır."""
import hashlib
import hmac
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from .depo import Depo, GecersizAdim
from .kurallar import ozet, yapilacak

Durum = Literal["hazirlik", "gonderildi", "gorusme", "teklif", "ret"]
Kisa = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]

# Çok uzak tarihler takvim hesabını bozar, yazım hatasıdır
Gun = Annotated[date, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))]
AZAMI_GOVDE = 64 * 1024
CSP = ("default-src 'self'; style-src 'self' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
       "img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")


def bugun() -> date:
    return datetime.now(ZoneInfo("Europe/Istanbul")).date()


class Degisiklik(BaseModel):
    model_config = ConfigDict(extra="forbid")
    firma: Kisa = None
    pozisyon: Kisa = None
    adres: str = Field("", max_length=500)
    notlar: str = Field("", max_length=4000)
    sonraki: Gun | None = None
    sonraki_is: str = Field("", max_length=200)

    @field_validator("adres")
    @classmethod
    def yalniz_web(cls, v: str) -> str:
        if v and not v.startswith(("https://", "http://")):
            raise ValueError("Adres https:// ile başlamalı")
        return v


class Yeni(Degisiklik):
    firma: Kisa
    pozisyon: Kisa
    durum: Durum = "gonderildi"
    tarih: Gun | None = None


class DurumDegisikligi(BaseModel):
    durum: Durum
    tarih: Gun | None = None


def katla(satir: str) -> str:
    """RFC 5545: takvim satırı en çok 75 bayt olur, devamı boşlukla başlayan yeni satıra geçer."""
    parca, uzunluk = [""], 0
    for h in satir:
        n = len(h.encode())
        if uzunluk + n > 75:
            parca.append(" ")
            uzunluk = 1
        parca[-1] += h
        uzunluk += n
    return "\r\n".join(parca)


def ics(metin: str) -> str:
    metin = "".join(h for h in metin if h == "\n" or h.isprintable())
    return metin.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def olustur(depo: Depo, anahtar: str) -> FastAPI:
    if len(anahtar) < 16:
        raise RuntimeError("ANAHTAR en az 16 karakter olmalı")

    def dogru(gelen: str | None) -> bool:
        return secrets.compare_digest((gelen or "").encode(), anahtar.encode())

    # Takvim adresi telefonda ve sunucu günlüğünde açık durur. Ayrı, yalnızca takvimi okuyan bir anahtar taşır.
    takvim_anahtari = hmac.new(anahtar.encode(), b"takvim", hashlib.sha256).hexdigest()[:32]

    def yetki(authorization: Annotated[str | None, Header()] = None):
        if not dogru((authorization or "").removeprefix("Bearer ")):
            raise HTTPException(401, "Anahtar yanlış", {"WWW-Authenticate": "Bearer"})

    def goster(b: dict | None) -> dict:
        if b is None:
            raise HTTPException(404, "Başvuru bulunamadı")
        return {**b, "yapilacak": yapilacak(b, bugun().isoformat())}

    api = APIRouter(prefix="/api", dependencies=[Depends(yetki)])

    @api.get("/basvurular")
    def listele(durum: Durum | None = None):
        return [goster(b) for b in depo.hepsi() if durum in (None, b["durum"])]

    @api.post("/basvurular", status_code=201)
    def ekle(y: Yeni):
        veri = y.model_dump(mode="json")
        return goster(depo.ekle(veri, y.durum, (y.tarih or bugun()).isoformat()))

    @api.patch("/basvurular/{id}")
    def degistir(id: str, d: Degisiklik):
        return goster(depo.degistir(id, d.model_dump(mode="json", exclude_unset=True)))

    @api.post("/basvurular/{id}/durum")
    def durum_yaz(id: str, d: DurumDegisikligi):
        try:
            return goster(depo.durum_yaz(id, d.durum, (d.tarih or bugun()).isoformat()))
        except GecersizAdim as e:
            raise HTTPException(409, str(e)) from None

    @api.delete("/basvurular/{id}", status_code=204)
    def sil(id: str):
        if not depo.sil(id):
            raise HTTPException(404, "Başvuru bulunamadı")

    @api.get("/ozet")
    def ozet_ver():
        return ozet(depo.hepsi())

    @api.get("/takvim-adresi")
    def takvim_adresi():
        return {"yol": f"/takvim.ics?anahtar={takvim_anahtari}"}

    app = FastAPI(title="Başvuru Takip", version="1.0.0")
    app.include_router(api)

    @app.middleware("http")
    async def koru(istek: Request, sonraki):
        boy = istek.headers.get("content-length", "0")
        if "transfer-encoding" in istek.headers or not boy.isdigit() or int(boy) > AZAMI_GOVDE:
            return JSONResponse({"detail": "İstek çok büyük"}, 413)
        yanit = await sonraki(istek)
        yanit.headers["X-Content-Type-Options"] = "nosniff"
        yanit.headers["Referrer-Policy"] = "no-referrer"
        if istek.url.path != "/docs":  # API belgesi kendi betiklerini dışarıdan yükler
            yanit.headers["Content-Security-Policy"] = CSP
        return yanit

    @app.get("/takvim.ics")
    def takvim(anahtar: Annotated[str, Query()] = ""):
        if not hmac.compare_digest(anahtar.encode(), takvim_anahtari.encode()):
            raise HTTPException(401, "Anahtar yanlış")
        an = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        s = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Basvuru Takip//TR", "X-WR-CALNAME:Başvurular"]
        for b in depo.hepsi():
            if b["sonraki"] and b["durum"] not in ("teklif", "ret"):
                g = date.fromisoformat(b["sonraki"])
                s += ["BEGIN:VEVENT", f"UID:{b['id']}@basvuru-takip", f"DTSTAMP:{an}",
                      f"DTSTART;VALUE=DATE:{g:%Y%m%d}", f"DTEND;VALUE=DATE:{g + timedelta(days=1):%Y%m%d}",
                      f"SUMMARY:{ics((b['sonraki_is'] or 'Görüşme') + ': ' + b['firma'])}",
                      f"DESCRIPTION:{ics(b['pozisyon'])}", "END:VEVENT"]
        return Response("\r\n".join([*map(katla, s), "END:VCALENDAR", ""]), media_type="text/calendar; charset=utf-8")

    @app.get("/saglik")
    def saglik():
        return {"durum": "ok"}

    app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "arayuz", html=True))
    return app


def baslat() -> FastAPI:
    return olustur(Depo(os.environ.get("VERITABANI", "basvuru.db")), os.environ.get("ANAHTAR", ""))
