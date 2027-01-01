# Başvuru Takip

İş ve staj başvurularını tek listede tutar. Bir hafta yanıt gelmezse hatırlatma metnini hazırlar, görüşmeleri telefonun takvimine verir.

**Canlı dene (örnek kayıtlarla):** https://saidkarakas.com/uygulama/basvuru/

Python, FastAPI, SQLite ve Docker. 46 otomatik test.

## Çalıştırma

```bash
pip install -r requirements.txt
ANAHTAR=en-az-16-karakterlik-anahtar uvicorn --factory sunucu.uygulama:baslat
```

Arayüz `http://127.0.0.1:8000`, API belgesi `/docs`. Örnek kayıtlarla denemek için `/#ornek`.
Docker ile: `.env` dosyasına `ANAHTAR=...` yaz, sonra `docker compose up -d --build`.

## API

Her istek `Authorization: Bearer <ANAHTAR>` başlığı ister.

| İstek | Ne yapar |
|---|---|
| `GET /api/basvurular?durum=gorusme` | Listeler, isteğe bağlı süzer |
| `POST /api/basvurular` | Ekler |
| `PATCH /api/basvurular/{id}` | Yalnızca gönderilen alanları değiştirir |
| `POST /api/basvurular/{id}/durum` | Durumu ilerletir, geçmişe yazar |
| `DELETE /api/basvurular/{id}` | Siler |
| `GET /api/ozet` | Yanıt oranı ve ortanca yanıt süresi |
| `GET /api/takvim-adresi` | Takvim aboneliğinin adresini verir |
| `GET /takvim.ics?anahtar=...` | Takvim aboneliği; kendi salt okunur anahtarını taşır |

## Kararlar

- **Durum saklanmaz, geçmişten okunur.** Her değişiklik `gecmis` tablosuna satır olarak eklenir; yanıt süresi bu yüzden hesaplanabilir.
- **Kurallar iki dilde, sınama tek.** Hatırlatma kuralı Python'da ve arayüzde ayrı yazılı. İkisi de `testler/ornekler.json` dosyasındaki aynı örneklerle sınanır.
- **Tarihler Türkiye saatine göre.** Gece yarısından sonra yapılan kayıt bir önceki güne düşmez.
- **Tek kullanıcı, tek anahtar.** Anahtar sabit sürede karşılaştırılır; 16 karakterden kısa anahtarla sunucu açılmaz.
- **Takvimin ayrı anahtarı var.** Takvim uygulamaları başlık gönderemez, anahtar adreste durur. Bu yüzden ana anahtardan türetilen, yalnızca takvimi okuyan bir anahtar kullanılır.
- **Okuyup yazan işler tek veritabanı işleminde.** Düğmeye iki kez basılırsa ya da iki cihaz aynı anda yazarsa durum bir kez kaydedilir.

## Testler

```bash
pip install -r requirements-dev.txt
pytest
node --test testler/kurallar.test.mjs
```
