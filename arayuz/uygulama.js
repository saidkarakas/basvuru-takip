import { gun, ozet, yapilacak } from "./kurallar.js";
import { bellekDeposu, claudeDeposu, sunucuDeposu } from "./depo.js";

const $ = (id) => document.getElementById(id);
const DURUM = { hazirlik: "Hazırlanıyor", gonderildi: "Gönderildi", gorusme: "Görüşme", teklif: "Teklif", ret: "Ret" };
const ILERI = { hazirlik: ["gonderildi"], gonderildi: ["gorusme", "ret"], gorusme: ["teklif", "ret"], teklif: [], ret: [] };
const bugun = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
const tarihYaz = (t) => new Date(t + "T12:00").toLocaleDateString("tr-TR", { day: "numeric", month: "long" });
const el = (ad, o = {}, ...c) => { const e = Object.assign(document.createElement(ad), o); e.append(...c); return e; };
const dugme = (yazi, is, sinif = "") => { const b = el("button", { type: "button", textContent: yazi, className: sinif }); b.addEventListener("click", is); return b; };

let depo = null, liste = [], suz = "", acik = null, duzenlenen = null, zaman;
const haber = (m) => { $("haber").textContent = m; $("haber").classList.add("ac"); clearTimeout(zaman); zaman = setTimeout(() => $("haber").classList.remove("ac"), 2600); };
const dene = async (is, tamam) => { try { await is(); if (tamam) haber(tamam); return true; } catch { haber("Kaydedilemedi. Bağlantını kontrol edip tekrar dene."); return false; } };

function isMetni({ tur, gun: g }, b) {
  if (tur === "randevu") return `${b.sonraki_is || "Görüşme"}, ${g === 0 ? "bugün" : `${g} gün geçti`}`;
  return tur === "hatirlat" ? `${g} gündür yanıt yok` : `Görüşmenin üstünden ${g} gün geçti`;
}
function hatirlatma(b) {
  const giris = b.durum === "gorusme"
    ? `${tarihYaz(b.gecmis.at(-1).tarih)} tarihinde ${b.pozisyon} pozisyonu için görüşmüştük. Zaman ayırdığınız için teşekkür ederim.\n\nDeğerlendirmenin ne aşamada olduğunu öğrenebilir miyim?`
    : `${tarihYaz(b.gecmis.find((g) => g.durum === "gonderildi")?.tarih || b.gecmis[0].tarih)} tarihinde ${b.pozisyon} pozisyonu için başvuru yapmıştım. İlgim sürüyor.\n\nBaşvurumun durumu hakkında bilgi alabilir miyim? İstediğiniz ek bir belge olursa gönderebilirim.`;
  return `Merhaba,\n\n${giris}\n\nİyi çalışmalar dilerim.`;
}
const kopyala = (b) => navigator.clipboard.writeText(hatirlatma(b)).then(() => haber("Hatırlatma metni kopyalandı"), () => haber("Kopyalanamadı"));
// Hatırlatma yazıldı: bir hafta sonra yeniden bak
const ertele = (b) => dene(() => depo.kaydet({ ...b, sonraki: kaldir(-7), sonraki_is: "Yanıtı kontrol et" }), "Bir hafta sonra hatırlatılacak");
const ilerlet = (b, durum) => dene(() => depo.kaydet({ ...b, durum, sonraki: null, sonraki_is: "", gecmis: [...b.gecmis, { durum, tarih: bugun() }] }), `${b.firma}: ${DURUM[durum]}`);

function satir(b) {
  const son = b.gecmis.at(-1), g = gun(son.tarih, bugun());
  const ozetSatir = el("summary", {}, el("h3", { textContent: b.firma }), el("p", { textContent: `${b.pozisyon}, ${g <= 0 ? "bugün" : g + " gün önce"}` }), el("span", { className: "d " + b.durum, textContent: DURUM[b.durum] }));
  const ic = el("div", { className: "ic" }, el("div", { className: "yol" }, ...b.gecmis.map((x) => el("span", {}, el("b", { textContent: DURUM[x.durum] }), " " + tarihYaz(x.tarih)))));
  if (b.sonraki) ic.append(el("p", { textContent: `Sıradaki: ${b.sonraki_is || "Görüşme"}, ${tarihYaz(b.sonraki)}` }));
  if (/^https?:\/\//.test(b.adres)) ic.append(el("a", { href: b.adres, target: "_blank", rel: "noopener", textContent: "İlanı aç" }));
  if (b.notlar) ic.append(el("p", { className: "not", textContent: b.notlar }));
  const sil = dugme("Sil", () => { if (sil.dataset.emin) dene(() => depo.sil(b.id), "Silindi"); else { sil.dataset.emin = 1; sil.textContent = "Silmek için tekrar dokun"; } }, "sil");
  ic.append(el("div", { className: "dg" }, ...ILERI[b.durum].map((d) => dugme(`${DURUM[d]} olarak işaretle`, () => ilerlet(b, d), "koyu")), ...(["gonderildi", "gorusme"].includes(b.durum) ? [dugme("Hatırlatma metnini kopyala", () => kopyala(b))] : []), dugme("Düzenle", () => formAc(b)), sil));
  const d = el("details", { open: acik === b.id }, ozetSatir, ic); d.addEventListener("toggle", () => { if (d.open) acik = b.id; else if (acik === b.id) acik = null; });
  return el("li", {}, d);
}

function ciz() {
  const t = bugun(), o = ozet(liste), sayi = (n) => String(n).replace(".", ",");
  $("sayilar").replaceChildren(...[["gönderilen", o.gonderilen], ["yanıt oranı", o.oran === null ? "–" : "%" + o.oran], ["yanıt süresi", o.ortanca_gun === null ? "–" : sayi(o.ortanca_gun) + " gün"]].map(([a, d]) => el("div", {}, el("dt", { textContent: a }), el("dd", { textContent: d }))));
  const isler = liste.map((b) => [b, yapilacak(b, t)]).filter(([, y]) => y).sort((a, b) => (b[1].tur === "randevu") - (a[1].tur === "randevu") || b[1].gun - a[1].gun);
  $("isler").hidden = !isler.length;
  $("isListe").replaceChildren(...isler.map(([b, y]) => el("li", {}, el("div", {}, el("b", { textContent: b.firma }), isMetni(y, b)), y.tur === "randevu" ? dugme("Düzenle", () => formAc(b)) : el("span", { className: "dg" }, dugme("Metni kopyala", () => kopyala(b)), dugme("Yazdım", () => ertele(b))))));
  const adet = (d) => liste.filter((b) => b.durum === d).length;
  if (suz && !adet(suz)) suz = "";
  $("suz").replaceChildren(...["", ...Object.keys(DURUM).filter(adet)].map((d) => { const b = dugme(d ? `${DURUM[d]} ${adet(d)}` : `Hepsi ${liste.length}`, () => { suz = d; ciz(); }); b.setAttribute("aria-pressed", String(suz === d)); return b; }));
  $("hepsi").hidden = !liste.length;
  $("liste").replaceChildren(...liste.filter((b) => !suz || b.durum === suz).sort((a, b) => b.gecmis.at(-1).tarih.localeCompare(a.gecmis.at(-1).tarih) || a.firma.localeCompare(b.firma, "tr")).map(satir));
  $("bilgi").hidden = !!liste.length;
  $("bilgi").textContent = "Henüz başvuru yok. İlkini ekle; bir hafta yanıt gelmezse burada hatırlatılır.";
}

function formAc(b) {
  duzenlenen = b; $("form").reset(); $("fHata").textContent = "";
  $("fBaslik").textContent = b ? "Başvuruyu düzenle" : "Yeni başvuru";
  for (const a of ["firma", "pozisyon", "adres", "sonraki", "sonraki_is", "notlar"]) $(a).value = b?.[a] || "";
  $("durum").value = b?.durum || "gonderildi"; $("tarih").value = b ? b.gecmis.at(-1).tarih : bugun();
  $("durum").disabled = $("tarih").disabled = !!b; // var olan başvuruda durum, satırdaki düğmelerle ilerler
  $("pencere").showModal();
}
$("durum").append(...Object.entries(DURUM).map(([v, a]) => new Option(a, v)));
$("ekle").addEventListener("click", () => formAc(null)); $("vazgec").addEventListener("click", () => $("pencere").close());
$("form").addEventListener("submit", async (e) => {
  e.preventDefault(); const v = (a) => $(a).value.trim();
  if (!v("firma") || !v("pozisyon")) { $("fHata").textContent = "Firma ve pozisyon boş olamaz."; return; }
  const alan = Object.fromEntries(["firma", "pozisyon", "adres", "sonraki_is", "notlar"].map((a) => [a, v(a)])); alan.sonraki = v("sonraki") || null;
  const b = duzenlenen ? { ...duzenlenen, ...alan } : { id: crypto.randomUUID(), ...alan, durum: v("durum"), gecmis: [{ durum: v("durum"), tarih: v("tarih") }] };
  if (await dene(() => depo.kaydet(b), "Kaydedildi")) $("pencere").close();
});

const kaldir = (n) => { const d = new Date(Date.now() - n * 864e5); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`; };
const ORNEK = () => [
  ["Kuzey Yazılım", "Backend stajyeri", [["gonderildi", 9]]], ["Mavi Lojistik", "Junior Python geliştirici", [["gonderildi", 12], ["gorusme", 4]], kaldir(0), "Telefon görüşmesi"],
  ["Defne E-Ticaret", "Yarı zamanlı geliştirici", [["gonderildi", 2]]], ["Atlas Sağlık", "Django geliştirici", [["gonderildi", 20], ["ret", 11]]], ["Yıldız Medya", "Stajyer", [["hazirlik", 1]]],
].map(([firma, pozisyon, g, sonraki = null, sonraki_is = ""], i) => ({ id: "ornek" + i, firma, pozisyon, adres: "", notlar: "", sonraki, sonraki_is, durum: g.at(-1)[0], gecmis: g.map(([durum, n]) => ({ durum, tarih: kaldir(n) })) }));

function basla(d) {
  depo = d; let geldi = false;
  setTimeout(() => { if (!geldi) $("bilgi").textContent = "Kayıtlar henüz gelmedi. Bağlantını kontrol edip sayfayı yenile."; }, 10000);
  d.dinle((l, onbellek) => { if (onbellek && !l.length && !geldi) return; geldi = true; liste = l; $("giris").hidden = true; ciz(); }, (e) => { geldi = true; if (e?.kod === 401) anahtarSor("Anahtar yanlış. Tekrar dene."); else $("bilgi").textContent = "Kayıtlar okunamadı. Sayfayı yenile."; });
}
function anahtarSor(m) { depo = null; $("ekle").hidden = true; $("bilgi").hidden = false; $("bilgi").textContent = m; $("giris").hidden = false; }
$("giris").addEventListener("submit", (e) => { e.preventDefault(); $("ekle").hidden = false; basla(sunucuDeposu($("anahtar").value)); });

if (location.hash === "#ornek") basla(bellekDeposu(ORNEK()));
else if (window.claude?.use) {
  $("ekle").disabled = true;
  const [db, kisi] = await Promise.all([claude.use("db"), claude.use("user")]), id = kisi && await kisi.id().catch(() => null);
  if (db && id) { basla(claudeDeposu(db, id)); $("ekle").disabled = false; } else $("bilgi").textContent = "Kayıtların görünmesi için Claude hesabınla giriş yapmış olman gerekiyor.";
} else anahtarSor("Kayıtlarını görmek için sunucu anahtarını gir.");
