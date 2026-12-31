# Başvuru Takip

İş ve staj başvurularını tek listede tutar. Bir hafta yanıt gelmezse hatırlatma metnini hazırlar, görüşmeleri telefonun takvimine verir.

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
| `GET /takvim.ics?anahtar=...` | Takvim aboneliği |

## Kararlar

- **Durum saklanmaz, geçmişten okunur.** Her değişiklik `gecmis` tablosuna satır olarak eklenir; yanıt süresi bu yüzden hesaplanabilir.
- **Kurallar iki dilde, sınama tek.** Hatırlatma kuralı Python'da ve arayüzde ayrı yazılı. İkisi de `testler/ornekler.json` dosyasındaki aynı örneklerle sınanır.
- **Tarihler Türkiye saatine göre.** Gece yarısından sonra yapılan kayıt bir önceki güne düşmez.
- **Tek kullanıcı, tek anahtar.** Anahtar sabit sürede karşılaştırılır; 16 karakterden kısa anahtarla sunucu açılmaz.
- **Takvim adresi anahtarı taşır**, çünkü takvim uygulamaları başlık gönderemez. Bu adresi paylaşma.

## Testler

```bash
pip install -r requirements-dev.txt
pytest
node --test testler/kurallar.test.mjs
```
