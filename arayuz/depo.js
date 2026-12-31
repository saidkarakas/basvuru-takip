// Kayıtların durduğu yer. Üç seçenek de aynı arayüzü verir: dinle(cb), kaydet(b), sil(id)
const temiz = (b) => ({ id: b.id, firma: b.firma, pozisyon: b.pozisyon, adres: b.adres || "", notlar: b.notlar || "", sonraki: b.sonraki || null, sonraki_is: b.sonraki_is || "", durum: b.durum, gecmis: b.gecmis });

/** Örnek kayıtlar; yalnızca bellekte durur. */
export function bellekDeposu(ilk) {
  let l = ilk, cb = () => {}; const yay = () => cb([...l]);
  return { dinle(f) { cb = f; yay(); }, async kaydet(b) { l = [...l.filter((x) => x.id !== b.id), temiz(b)]; yay(); }, async sil(id) { l = l.filter((x) => x.id !== id); yay(); } };
}

/** Claude sayfasında: kişinin kendi özel alanı, bütün cihazlarında aynı. */
export function claudeDeposu(db, kisi) {
  const k = db.collection("data/users/" + kisi);
  return {
    dinle(f, hata) { k.onSnapshot((s) => f(s.docs.map((d) => ({ ...d.data(), id: d.id })), s.metadata?.fromCache), hata); },
    kaydet: (b) => db.doc(`data/users/${kisi}/${b.id}`).set(temiz(b)),
    sil: (id) => db.doc(`data/users/${kisi}/${id}`).delete(),
  };
}

/** Kendi sunucusunda: FastAPI. */
export function sunucuDeposu(anahtar) {
  let cb = () => {}, son = new Map();
  const iste = async (yol, o = {}) => {
    const r = await fetch("api/" + yol, { ...o, headers: { Authorization: "Bearer " + anahtar, "Content-Type": "application/json" }, body: o.body && JSON.stringify(o.body) });
    if (!r.ok) throw Object.assign(new Error("Sunucu " + r.status), { kod: r.status });
    return r.status === 204 ? null : r.json();
  };
  const oku = async () => { const l = await iste("basvurular"); son = new Map(l.map((b) => [b.id, b])); cb(l.map(temiz)); };
  return {
    dinle(f, hata) { cb = f; oku().catch(hata); },
    async kaydet(b) {
      const { id, durum, gecmis, ...alan } = temiz(b), eski = son.get(id);
      if (!eski) await iste("basvurular", { method: "POST", body: { ...alan, durum, tarih: gecmis.at(-1).tarih } });
      else {
        if (eski.durum !== durum) await iste(`basvurular/${id}/durum`, { method: "POST", body: { durum, tarih: gecmis.at(-1).tarih } });
        await iste(`basvurular/${id}`, { method: "PATCH", body: alan });
      }
      await oku();
    },
    async sil(id) { await iste("basvurular/" + id, { method: "DELETE" }); await oku(); },
  };
}
