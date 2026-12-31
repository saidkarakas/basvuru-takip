// sunucu/kurallar.py ile aynı kurallar. İkisi testler/ornekler.json ile sınanır.
export const YANIT = ["gorusme", "teklif", "ret"], SESSIZLIK = 7, GORUSME_SONRASI = 3;
export const gun = (a, b) => Math.round((Date.parse(b) - Date.parse(a)) / 864e5);

export function yapilacak(b, bugun) {
  if (b.durum === "teklif" || b.durum === "ret") return null;
  if (b.sonraki) { const f = gun(b.sonraki, bugun); return f >= 0 ? { tur: "randevu", gun: f } : null; }
  const son = gun(b.gecmis.at(-1).tarih, bugun);
  if (b.durum === "gonderildi" && son >= SESSIZLIK) return { tur: "hatirlat", gun: son };
  if (b.durum === "gorusme" && son >= GORUSME_SONRASI) return { tur: "sonuc_sor", gun: son };
  return null;
}

export function ozet(liste) {
  let gonderilen = 0, yanitlanan = 0; const s = [];
  for (const b of liste) {
    const ilk = b.gecmis.find((g) => g.durum !== "hazirlik"); if (!ilk) continue;
    gonderilen++;
    const y = b.gecmis.find((g) => YANIT.includes(g.durum));
    if (y) { yanitlanan++; s.push(Math.max(0, gun(ilk.tarih, y.tarih))); }
  }
  s.sort((a, b) => a - b); const o = s.length >> 1;
  return { gonderilen, yanitlanan, oran: gonderilen ? Math.floor(100 * yanitlanan / gonderilen + 0.5) : null, ortanca_gun: s.length ? (s.length % 2 ? s[o] : (s[o - 1] + s[o]) / 2) : null };
}
