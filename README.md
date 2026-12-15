# Merak Kutusu: Vahşi Gerçekler 🐙🦈

**MERAK KUTUSU 2026** kanalları (YouTube Shorts + TikTok) için tam otomatik video sistemi.
Her gün 2 video: deniz ve vahşi doğa hayvanları hakkında az bilinen, şaşırtıcı bilgiler.

## Nasıl çalışır?

```
09:00  Claude (zamanlanmış görev) konular.txt'den 2 konu alır, senaryoları yazar,
       bilgileri iki kez kontrol eder ve main'e commit eder
  ↓    senaryolar/ klasörüne yeni dosya gelir
       GitHub Actions videoyu üretir: Türkçe belgesel anlatıcısı sesi (Ahmet), Türkçe altyazı,
       kanca yazısı, ilk karede dev vurgu kelimesi + sarı ok, Pixabay görüntüleri, mood'a göre müzik ve efektler, -14 LUFS
  ↓    Kalite kontrolü: süre 24-45 sn, ses seviyesi, siyah kare, altyazı
  ↓    Geçerse: Release + kare özeti (kareler.jpg); Claude kareleri gözle kontrol eder,
       uygunsa "Videoyu Onayla" ile Buffer'da sıradaki boş saate konur (TikTok her gün 12:30 ve 21:30; YouTube Buffer ücretsiz
       planı nedeniyle günde 1, yalnızca 12:30 — `YouTube Takvim Düzelt` her sabah bunu denetler)
       Geçmezse: paylaşılmaz, sana GitHub Issue açılır
Pazar  Haftalık özet Issue'su ("Bu hafta viral olanlar" bölümüyle)
Pzt    Trend avcısı: YouTube'da son 30 günün en çok izlenen hayvan Shorts'larını tarar,
       en güçlü 5 konuyu konular.txt'nin en üstüne ekler
```

**Senin işin:** Buffer'dan gelen paylaşımları kontrol etmek, videonun altına sabit yorumu
eklemek ve pazar özetine göz atmak.

---

## 📱 Telefondan kurulum (bir kez)

Ayarlar GitHub mobil uygulamasında yok; **tarayıcıdan github.com**'u kullan
(gerekirse tarayıcı menüsünden **Masaüstü sitesi**).

### 1. Secret'lar
**Settings** → **Secrets and variables** → **Actions** → **New repository secret**

| Name | Nereden | Zorunlu mu |
|---|---|---|
| `PIXABAY_API_KEY` | pixabay.com/api/docs → `key` | Önerilir (yoksa renkli arka plan) |
| `BUFFER_API_KEY` | publish.buffer.com/settings/api → **Create API key** | Paylaşım için evet |
| `PEXELS_API_KEY` | pexels.com/api | Hayır |
| `YOUTUBE_API_KEY` | Aşağıdaki **YouTube API anahtarı** adımları | Trend avcısı için evet |

> 🔒 Anahtarları başka hiçbir yere yazma: ne dosyaya, ne sohbete. Yalnızca Secret'ta dursun.

### YouTube API anahtarı (trend avcısı için)
1. Tarayıcıda **console.cloud.google.com**'u aç, Google hesabınla gir.
2. Üstteki proje seçiciden **New project** → ad: `merak-kutusu` → **Create**.
3. Arama kutusuna **YouTube Data API v3** yaz → aç → **Enable**.
4. **Credentials** (Kimlik bilgileri) → **Create credentials** → **API key**. Çıkan anahtarı kopyala.
5. Önerilir: anahtara tıkla → **API restrictions** → **Restrict key** → yalnızca
   **YouTube Data API v3**'ü seç → **Save**.
6. GitHub'da `YOUTUBE_API_KEY` adıyla secret olarak ekle.

Ücretsizdir; günlük 10.000 birimlik kotanın haftada bir ~810 birimi kullanılır.

### 2. Buffer kanalları
- Buffer'da **YouTube** ve **TikTok** kanallarını bağla. TikTok için Buffer **TikTok Business**
  hesabı ister (TikTok uygulamasında: Profil → ☰ → Hesap → İşletme hesabına geç).
- Ücretsiz plan yeter: 3 kanal, kanal başına aynı anda 10 planlı gönderi. Sistem en fazla
  ~2 günlük (kanal başına 4) gönderi biriktirir.

### 3. İsteğe bağlı ayarlar (Variables)
**Settings** → **Secrets and variables** → **Actions** → **Variables** sekmesi → **New repository variable**

| Name | Değer | Ne işe yarar |
|---|---|---|
| `ALTYAZI_DILI` | `en` ya da `tr` | Otomatik videoların altyazı/başlık dili (varsayılan `tr`) |
| `AI_ETIKETI` | `true` ya da `false` | YouTube/TikTok "AI ile üretildi" işareti (varsayılan `true`) |
| `BUFFER_YOUTUBE_KANAL` | Buffer'daki kanal adı | Birden çok YouTube kanalın varsa |
| `BUFFER_TIKTOK_KANAL` | Buffer'daki kanal adı | Birden çok TikTok kanalın varsa |
| `BUFFER_GUNLUK_LIMIT` | `100` | Yalnızca Buffer'da ücretli plana geçersen (ücretsiz planda boş bırak = 2) |
| `BUFFER_YOUTUBE_GUNLUK_LIMIT` | `2` | YouTube'a günde en fazla gönderi (boş = 1; Buffer ücretsiz planı YouTube'a günde 1 izin veriyor, ikinci video yalnızca TikTok'a gider) |

### 4. Zamanlanmış görev
Her sabah senaryoları yazan Claude görevi **claude.ai/code** → **Scheduled** bölümündedir.
Kurulum adımları PR açıklamasında; kapatmak için aşağıdaki **Acil durdurma**'ya bak.

---

## 📱 Günlük kullanım (kısa rehber)

| Ne yapmak istiyorsun? | Nereye dokun |
|---|---|
| Bugünün videolarını izle | **Code** → **Releases** (ya da `github.com/MeraKKutusu/youtube-bot/releases`) |
| Sabit yorumu al | Release sayfasında **PINNED COMMENT / SABİT YORUM** satırı → YouTube'da yoruma yapıştır, **⋮ → Sabitle** |
| Sorunlu video var mı? | **Issues** sekmesi (`kalite`, `buffer` etiketleri) |
| Ne zaman paylaşılacak? | Buffer uygulaması → **Queue** |
| Bir videoyu elle üret | **Actions** → **Shorts Üret** → **Run workflow** → senaryo adı (ör. `ornek`), dil, ses → **Run workflow** |
| Elle üretilen videoyu da paylaş | Aynı ekranda **buffer_paylas** kutusunu işaretle |
| Yeni konu ekle | `konular.txt` → ✏️ → listeye `- [ ] (deniz) Konu` satırı ekle → **Commit changes** |
| Haftalık özet | **Issues** → `haftalik-ozet` etiketi (her pazar 20:00) |
| Trendleri şimdi tara | **Actions** → **Trend Avcısı** → **Run workflow** |

Elle çalıştırmada senaryo adı büyük/küçük harften ve `.json` uzantısından etkilenmez
(`ORNEK`, `ornek.json` da olur). `ornek.json` bir test senaryosudur, hiçbir zaman paylaşılmaz.

### 📊 Haftada 5 dakika: hangi video neden tuttu?

Otomasyon bu iki sayıyı okuyamıyor (YouTube bunları yalnızca kanal sahibine gösteriyor);
pazar özetine bakarken sen bak ve sonucu Claude'a yaz:

1. **YouTube Studio** uygulaması → **İçerik** → **Shorts** → videoya dokun → **Analiz**.
2. **"İzlemeyi seçenler" / "Viewed vs swiped away"**: **%70'in altındaysa** ilk kare ya da
   kanca zayıf (vurgu kelimesini, oku ya da ilk sahneyi değiştir).
3. **Ortalama izlenme yüzdesi**: oran yüksek ama izlenme **%60'ın altındaysa** videonun
   ortası sıkıcı (daha kısa cümle, daha erken şok bilgi).
4. En iyi 3 videonun **formatını** (`karsilasma`, `olcek`, `geri_sayim`...) Claude'a söyle;
   o hafta o formata ağırlık verilir. Hiç tutmayan formatı 2 hafta dinlendir.

---

## ⛔ Acil durdurma

**Her şeyi tek dokunuşla durdur** (senaryo yazımı, video üretimi ve Buffer'a gönderim):
1. Repo ana sayfasında **Add file** → **Create new file**
2. Dosya adı: `DURDUR` (içine bir şey yazman gerekmez)
3. **Commit changes** → **Commit changes**

Tekrar başlatmak için: `DURDUR` dosyasını aç → **⋮** → **Delete file** → **Commit changes**.

**Zaten sıraya konmuş paylaşımlar** Buffer'da durur; onları iptal etmek için:
Buffer uygulaması → **Queue** → gönderiye dokun → **Delete**
(ya da Buffer'da kanalın **Pause Queue** düğmesi).

**Daha kesin durdurma:**
- Zamanlanmış görev: **claude.ai/code** → **Scheduled** → görevi aç → kapat (toggle).
- Workflow: **Actions** → **Shorts Üret** (ve **Trend Avcısı**) → **⋯** → **Disable workflow**.
- Buffer bağlantısını kes: Secret'lardan `BUFFER_API_KEY`'i sil (ya da Buffer'da anahtarı iptal et).

---

## Sorun giderme

| Ne görüyorsun | Ne yap |
|---|---|
| Issue: **Kalite kontrolü geçmedi** | Tablodaki ❌ satırına bak. Süre sorunuysa Claude'a "şu senaryoyu kısalt/uzat" de; dosya değişince yeni ad vermesi gerekir (otomatik çalışma yalnızca **yeni** dosyalarda tetiklenir). Elle de üretebilirsin. |
| Issue: **Buffer'a gönderilemedi** | Mesajı oku. "anahtar reddedildi" → `BUFFER_API_KEY`'i yenile. "kanal bulunamadı" → Buffer'da kanalın bağlı mı bak. Video Release'te duruyor, elle de paylaşabilirsin. |
| Sarı uyarı: `BUFFER_API_KEY secret'ı yok` | Video üretildi ama paylaşıma gönderilmedi. Kurulum adım 1. |
| Sarı uyarı: `PIXABAY_API_KEY yok` | Görüntüler yerine renkli arka plan kullanıldı. |
| `edge-tts seslendirmesi ... başarısız` | Ücretsiz servis anlık hata vermiş olabilir. İşi aç → **Re-run jobs**. |
| Sabah senaryo gelmedi | claude.ai/code → **Scheduled** → görevin son çalışmasına bak. |

> ℹ️ Buffer videoyu paylaşım anında Release'ten indirir. **Paylaşılmamış videoların
> Release'lerini silme.** Repo herkese açık olduğu için Release'ler de herkese açıktır.

---

## Teknik ayrıntılar

| Dosya | Görevi |
|---|---|
| `scripts/uret.py` | Seslendirme, görüntü, altyazı, kanca yazısı, montaj |
| `scripts/ses.py` | Mood müziği, efektler, ducking, -14 LUFS |
| `scripts/kalite.py` | Kalite kontrolü |
| `scripts/uzun.py` | Haftalık yatay uzun video (uzun/*.json → `Uzun Video Üret`, Release; YouTube'a elle yüklenir) |
| `scripts/buffer.py` | Buffer GraphQL API ile sıraya koyma (`kanallar` komutu kurulumu kontrol eder) |
| `scripts/ozet.py` | Haftalık özet |
| `scripts/trend.py` | Trend avcısı (YouTube Data API; yalnızca başlık, kanal, izlenme, tarih) |
| `yayinlar/trendler/` | Haftalık trend taramaları (konular, kanca kalıpları) |
| `scripts/senaryo_kontrol.py` | Senaryo kurallarını denetler |
| `CLAUDE.md` | Claude için senaryo kuralları, JSON biçimi ve günlük görev adımları |
| `konular.txt` | Konu listesi (kullanılanlar `[x]`) |
| `yayinlar/kayit.jsonl` | Buffer'a gönderilen videoların kaydı (slot seçimi ve özet için) |
| `assets/muzik/` | Lisanslı müzik kütüphanesi (`katalog.json`, Müzik İndir workflow'u) ve isteğe bağlı kendi müziğin |

**Video:** 1080x1920, 30 fps. Altyazı alt kenarı yüksekliğin %75'inde (TikTok'un alttaki
480 px'lik açıklama alanının hemen üstü), soldan %8 boşluk, sağda butonlar için 140 px;
büyük, kalın, beyaz, siyah kenarlık; en fazla 2 satır. Her Türkçe cümle okunurken karşılığı ekranda. Kanca yazısı ilk cümle boyunca üstte (sarı).
Sahne geçişleri cümle sonlarında, ilk sahnede hafif zoom. Görüntü sırası: Pixabay video →
Pixabay foto → Pexels (anahtar varsa) → renkli hareketli arka plan.

**Ses:** Türkçe seslendirme (edge-tts Ahmet, isteğe bağlı Emel) belgesel anlatıcısı tonunda:
hız -3%, ton -6Hz, hafif bas ve sıkıştırma. Cümleler ayrı seslendirilip aralarına duraklama
konur: kancadan sonra 0.7 sn, sorudan sonra 0.6 sn, sahne sonunda 0.45 sn, diğer cümlelerde
0.3 sn. Mood (`tense`, `mysterious`, `fun`, `epic`) müziği ffmpeg ile sentezlenir, konuşmada
sidechain ile kısılır. Kancada vurgu, gerilimde alçak uğultu, kapanışta yükselen ses
(sahne geçişlerinde efekt yok). Müzik ve efektler her videoda anlatıcının 12 LU altına otomatik dengelenir. Müzik lisanslı kütüphaneden (Kevin MacLeod, CC BY 4.0; atıf açıklamaya otomatik eklenir), efektler sentez; telifli ses yok.
İki geçişli loudnorm ile -14 LUFS, en fazla -1.5 dBTP.

**Yayın metinleri:** `youtube.txt` (başlık + "| Vahşi Gerçekler #N", açıklama, hashtag'ler,
etiketler, sabit yorum, "Footage/Görüntüler: Pixabay") ve `tiktok.txt` (en fazla 5 hashtag).
Altyazı diliyle aynı dilde. Release adı: `Vahşi Gerçekler #N - konu`.

**Trend avcısı:** 8 arama (4 İngilizce, 4 Türkçe; `search.list` 100 birim) + izlenme/süre
(`videos.list` 1 birim) ≈ 810 birim/hafta; betik 1.500 birimi asla aşmaz. 3 dakikadan uzun
videolar ve evcil hayvanlar elenir. Video indirilmez; başlıklar yalnızca hangi hayvanın ve kanca
kalıbının tuttuğunu görmek için kullanılır. Senaryo denetleyicisi viral başlıklara çok benzeyen
başlık/cümleleri reddeder.

**Buffer:** GraphQL API (`https://api.buffer.com`), `createPost` + `customScheduled`.
YouTube kategorisi 15 (Pets & Animals), herkese açık, çocuklara yönelik değil.
Buffer API'si YouTube'da yorum sabitlemeyi desteklemediği için sabit yorumu sen eklersin.

## Güvenlik

- API anahtarları yalnızca GitHub Secrets'ta durur; hata mesajlarında `***` ile gizlenir.
- `.gitignore` gizli dosyaların repoya girmesini engeller.
- `.claude/hooks/gizli-koru.py` Claude Code'un gizli dosyalara ya da dosyalara açık anahtar
  yazmasını engeller.
