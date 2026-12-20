# youtube-bot — Claude için kurallar

Kanal: **MERAK KUTUSU 2026** (YouTube Shorts + TikTok, aynı video). Deniz ve vahşi doğa
hayvanları hakkında az bilinen, şok edici, merak uyandıran bilgiler.
Seri adı: **"Merak Kutusu: Vahşi Gerçekler #N"**.

Kullanıcıyla Türkçe konuş. Kullanıcı işleri telefondan yapıyor; adımları kısa ve tıklanacak
yerleri kalın yazarak anlat.

## Acil durdurma

Repo kökünde `DURDUR` adlı bir dosya varsa (büyük/küçük harf fark etmez) **hiçbir senaryo
yazma, commit atma**; kullanıcıya sistemin durdurulduğunu söyle ve bitir.

## Günlük senaryo görevi

1. `git pull` ile main'i güncelle. `DURDUR` dosyası varsa dur.
2. `konular.txt`'de yukarıdan aşağı ilk **2** işaretsiz (`- [ ]`) konuyu al (aylık stok
   dolana kadar **4**; bkz. **Kesintisiz yayın ve aylık stok**). `(stok yok)` etiketli
   konuları ve stokta görüntüsü olmayacak hayvanları (aşağıda **Kesintisiz yayın** → stok listesi,
   böcekler, çok nadir derin deniz canlıları) atla; satırın sonuna `(stok yok)` yazıp sıradakine geç.
3. `seri_no`: `senaryolar/` içindeki en büyük `seri_no` + 1 (sonrakiler birer fazlası).
4. Her konu için aşağıdaki kurallarla ve **Trendler** bölümüne uyarak senaryoyu yaz:
   `senaryolar/<seri_no 3 hane>-<kisa-ingilizce-konu>.json` (ör. `001-octopus-three-hearts.json`,
   yalnızca küçük harf, rakam ve tire).
5. **Doğruluk kontrolü (iki tur):** Senaryoyu yazdıktan sonra her bilgiyi web'de güvenilir
   kaynaklardan (üniversite, müze, NOAA, National Geographic, Smithsonian, hakemli makale)
   ikinci kez kontrol et. Emin olmadığın, kaynaklarda çelişen ya da yalnızca tek zayıf kaynakta
   geçen bilgiyi **çıkar**. Tartışmalı rakamlarda "yaklaşık" de. Kullandığın kaynak linklerini
   `kaynaklar` alanına yaz.
6. `python3 scripts/senaryo_kontrol.py senaryolar/<yeni dosyalar>` hatasız geçmeli.
7. `konular.txt`'de kullanılan konuları işaretle: `- [x] (deniz) Konu -> senaryolar/001-....json`.
8. İşaretsiz konu sayısı **10'un altına** indiyse listenin sonuna **10 yeni konu** ekle:
   yaklaşık 6 deniz, 4 kara; daha önce işlenmemiş, doğrulanabilir, şaşırtıcı bilgiler.
   Haftada en az 2 video gerilim temalı olsun (zehirli hayvanlar, derin deniz, avcılar).
9. Tek commit at ve **doğrudan main'e** push'la
   (ör. `Vahşi Gerçekler #12-#13: mantis shrimp, greenland shark`).
   main'e push reddedilirse yeni bir dalda PR aç ve bunu kullanıcıya söyle.
10. Push'tan sonra GitHub Actions (`Shorts Üret`) videoları üretir ve kalite kontrolünden
    geçirir ama **Buffer'a göndermez**. Sıraya koymak senin işin: aşağıdaki
    **Görsel kontrol** bölümünü uygula.

## Kesintisiz yayın ve aylık stok (kullanıcı isteği 4-5 Aralık 2026)

3-4 Aralık'ta 4 video görsel kontrolde takıldı, Buffer sırası boşaldı ve bir gün hiç paylaşım
olmadı. Kullanıcı aralıksız yayın ve **aylık planlama** istiyor. Buffer ücretsiz planda (kullanıcı
ücretsiz planda) kanal başına yaklaşık 10 planlı gönderi sınırı var; bu yüzden ay, iki katmanda tutulur:

- **Buffer sırası:** ileri tarihli planlı gönderi (`yayinlar/kayit.jsonl`, `durum`
  `planlandi`/`kismi`, `due_at` şu andan ileride). Hedef **8** (4 gün). 10'u geçirme.
- **Hazır stok:** görsel kontrolden geçmiş ama henüz onaylanmamış videolar,
  `yayinlar/hazir.txt` (her satır bir Release etiketi, en eski en üstte). Hazır stok + Buffer
  sırası = **60 video (30 gün)** hedefi.

**Günlük görevin akışı:**

1. **Sırayı doldur:** Görev başında Buffer sırasını say. 8'in altındaysa `hazir.txt`'nin en
   üstündeki etiketlerle `Videoyu Onayla`'yı çalıştır (eksik kadar), onaylananları dosyadan sil.
2. **Üretim adedi:** Hazır stok + Buffer sırası 60'ın altındaysa o gün **4** senaryo yaz
   (Günlük görev adım 2'de "ilk 2" yerine ilk 4 konu); 60'a ulaştıysa 2. Yayın her zaman günde 2
   (`GUN_SLOTLARI`); fazlası stokta bekler.
3. **Görsel kontrolden geçen** video, Buffer sırası 8'in altındaysa hemen onaylanır; değilse
   etiketi `hazir.txt`'nin sonuna eklenir (onaylamadan).
4. **Reddedilen videonun yerine:** Bir video iki denemede de görsel kontrolden geçmezse aynı
   çalışmada yerine **yeni bir senaryo** yaz (sıradaki uygun konu, `seri_no` devam eder). Yeni
   senaryo için de iki deneme hakkı var. Yedek için stokta **bol görüntüsü olan** hayvanı seç
   (köpekbalığı, ahtapot, timsah, aslan, kurt, baykuş, karga, yunus, mürekkep balığı gibi).
5. **Sıra:** Format, vurgu ve kanca rotasyonu onay (yayın) sırasına göre de geçerli; `hazir.txt`'den
   onaylarken aynı format art arda gelmesin, gerekirse bir sonrakiyle yer değiştir.
6. **Buffer sınırı:** Onay, Buffer'ın gönderi sınırı hatasıyla başarısız olursa o videoyu
   `hazir.txt`'nin başına geri koy ve o gün başka onay deneme.
7. **Bildirim:** Bütün denemelere rağmen Buffer sırası 2'nin altında kalırsa kullanıcıya bildir
   (hangi gün boş kalacak, neden). Stok 60'a ilk kez ulaşınca bir kez haber ver.
8. Kullanıcı Buffer'da ücretli plana geçtiğini söylerse GitHub Variables'a `BUFFER_GUNLUK_LIMIT=100`
   eklemesini söyle, Buffer sırası hedefini 60'a çıkar,
   `hazir.txt`'yi kullanmayı bırak (her video doğrudan onaylanır).

**Stokta bulunamayan hayvanlar (denendi, konu seçme):** sümük balığı (hagfish, #31), koni
salyangozu, taş balığı (#27), balon balığı (#33; Pixabay'de etiket yalnızca "fish", başka balıklar geliyor), bombardıman böceği (#17), bal porsuğu (#36; "honey badger" etiketiyle Tazmanya canavarı, aramada yalnızca Avrupa porsuğu geliyor), ornitorenk (#35; Pixabay'de tek gerçekçi görünen klip yapay ve anatomisi bozuk, diğeri çizgi film şişe), bütün böcekler (`insect` etiketi
reddedilir; arılar dahil). Büyük beyaz köpekbalığı (#40) aramada maket, duvar resmi ve başka köpekbalıkları geliyor; yunus (#39) aramada akvaryum balıkları ve yunussuz deniz manzarası geliyor (genel "shark"/"dolphin" konusu seç, tür adına bağlı konu seçme). Afrika mandası (#43; "buffalo" etiketiyle bizon, ahırdaki inek ve su mandası geliyor) ve bukalemun (#46; "chameleon" etiketiyle iguana, agama ve başka kertenkeleler geliyor). İmparator penguen (#52; "emperor penguin" aramasında kral, Afrika ve Gentoo pengueni geliyor; genel "penguin" konusu seç). Kral kobra (#53; "cobra" etiketiyle araba amblemi, ahşap oyma ve renkli çizim geliyor) ve zehirli ok kurbağası (#54; "dart frog" aramasında tek klip var, gerisi sıradan kurbağa). Vampir yarasa (#57; "vampire bat" aramasında yalnızca meyve yarasası ve yeşil gözlü yapay yarasa geliyor). Mors (#83; stokta yalnızca 2 mors görüntüsü var, ilk karede hayvan tanınmıyor). Fil foku (#80; "elephant seal" aramasında liman foku, deniz aslanı ve uzak koloni geliyor, tek gerçek klip var) ve denizyıldızı (#77; kumsalda minik denizyıldızı ve sepette süs denizyıldızı geliyor). Boğa köpekbalığı (#96; "bull shark"/"shark" aramasında bazking köpekbalığı, çocuklu duvar resmi, maket ağız ve yelkenli montajı geliyor; köpekbalığı konularında görüntü zayıf, #81 de takıldı). Somon (#106; "salmon" etiketiyle balıkçı, Salmon River'da kayıkçı ve somon renkli kakadu geliyor, yalnızca 2 gerçek sualtı klibi var, ilk karede balık görünmüyor). Kutup ayısı (#115; stokta çok az klip: ilk karede kürk sırtı, ayısız su sıçraması ve "bear" etiketiyle boz/kara ayı geliyor). Dev kalamar (#26) ve mavi balina (#30) stokta yanlış tür ya da
çizgi film olarak geliyor; dikkat. Yeni bir hayvan iki denemede de bulunamazsa bu listeye ekle.

## Uzun video (haftada 2, kullanıcı isteği 15-17 Aralık 2026)

Shorts'a ek olarak **haftada 2** (çarşamba ve pazar) yatay (1920x1080) uzun video: **8-10 dk**
"derleme belgesel". Kullanıcı bunları YouTube'a **elle yükler** (Buffer'a gitmez; günde 1 YouTube
sınırına girmez). Amaç reklam geliri: 4.000 saat izlenme (yalnızca uzun videolar sayılır) ve
**8 dk üstü** (video ortası reklam açılır). Neden 2, daha fazla değil: her video ~80-90 sahne
stok görüntü ister ve bol görüntülü hayvan sayısı sınırlı; aynı görüntüler videolar arasında
tekrar ederse YouTube "tekrar kullanılan / seri üretilmiş içerik" sayıp kanalın gelirini
kapatabilir. Kalite sayıdan önemli; kullanıcı da telefondan elle yüklüyor.

- **Konu:** Shorts konularımızla aynı tema (deniz/vahşi hayvan, çatışma, tuhaf yaşam). Bir başlık
  altında **8-10 bölüm** ("Vahşi doğanın en ölümcül 9 av taktiği", "Okyanusun en tuhaf 8
  parazidi", "Ölümsüz 8 hayvan"). Bölümlerin çoğu **yayınlanmış bir Shorts konusunun** genişletilmiş
  hâli, en az 2'si yeni konu. Kullanılan Shorts'ları `kisa_kaynaklar`'a yaz; bir Shorts en fazla
  **bir** uzun videoda kullanılır (önceki `uzun/*.json` dosyalarına bak). Yalnızca **bol görüntüsü
  olan** hayvanlar; aynı hayvan bir videoda en fazla 2 bölüm. En iyi tutan Shorts konuları önce.
  Bir önceki uzun videoda bölümü olan hayvan, sıradaki videoda bölüm olmaz (en az 1 video ara).
  **Görüntü tekrarı yok:** her uzun videonun kullandığı görüntüler `yayinlar/uzun_gorseller.jsonl`
  defterine yazılır (workflow otomatik) ve sonraki uzun videolarda kullanılmaz (`uzun.py` eler).
  Bu yüzden yine **bol görüntülü** hayvan seç; az görüntülü hayvan tekrar sahnelerle dolar.
- **Ne zaman:** Çarşamba ve pazar günlük görevde, o gün `uzun/` klasörüne senaryo eklenmediyse 1
  tane yaz. Dosya: `uzun/<uzun_no 3 hane>-<kisa-ad>.json`. Push'lanınca `Uzun Video Üret`
  workflow'u çalışır (~20-30 dk), Release etiketi `uzun-<run>-<attempt>-<ad>`.
- **Senaryo:** **850-1000 Türkçe kelime** (≈ 0,6 sn/kelime → 8:30-10 dk; kalite kontrolü 8:10
  altını reddeder). İlk bölüm giriş (`bolum_adi: "Giriş"`, başlıksız, 5-7 cümle, ne izleyeceğini
  vaat eder; ilk 30 sn izleyiciyi tutar), sonra `baslik`lı bölümler (geri sayım: "9. ...", ...,
  "1. ..."). Her bölüm 9-12 kısa cümle (~80-95 kelime), Shorts'taki doğrulanmış bilgiler +
  kaynaklı yeni ayrıntılar. Aynı **doğruluk kontrolü (iki tur)** kuralı geçerli; her kaynak
  `kaynaklar`'a. Kapanışta izleyiciye soru + "Merak Kutusu'nda kal" serbest.
- **Reklam dostu (YouTube reklamveren kuralları):** av/çatışma anlatılır ama kan, yara, ölü hayvan
  ayrıntısı **anlatılmaz ve gösterilmez** ("parçaladı, kanlar içinde" yok; "avı yakaladı" var).
  Başlık ve kapak abartısız ve doğru (tık tuzağı yok), küfür yok, korkutucu ceset/leş görüntüsü yok
  (`uzun.py` bu etiketli görüntüleri eler; görsel kontrolde yine bak). Seslendirme ve senaryo özgün,
  kaynaklar açıklamada; bu, "tekrar kullanılan içerik" kuralına karşı kanıt.
- **Biçim:**
  ```json
  { "uzun_no": 2, "konu": "...", "kisa_kaynaklar": ["061-orca-wave-wash-seal"], "mood": "epic",
    "baslik": "60 karakteri geçmeyen, hayvan adı ve sayı içeren başlık",
    "aciklama": "1-2 cümle, aranan ifadeyle", "hashtagler": ["#vahşidoğa", "#belgesel", "#hayvanlar"],
    "etiketler": ["..."], "sabit_yorum": "...", "kapak": { "yazi": "2-4 kelime", "bolum": 6 },
    "kaynaklar": ["https://..."],
    "bolumler": [
      { "bolum_adi": "Giriş", "hayvan": "crocodile", "arama": ["crocodile eyes water"], "cumleler": ["..."] },
      { "baslik": "6. Aslanların pususu", "hayvan": "lion", "gerilim": false,
        "arama": ["lion stalking grass", "lion running", "lion face closeup"], "cumleler": ["..."] }
    ] }
  ```
  `arama` listesi bölüm başına 3-4 farklı arama (sahne ~6 sn'de bir değişir, bölüm başına 8-15 sahne).
  `hayvan` kuralları Shorts ile aynı. `kapak.bolum` kapak karesinin alınacağı bölüm (en çarpıcısı).
- **Görsel kontrol:** Release'teki `kareler.jpg`'de her sahneden numaralı bir kare var ("12 · B3" =
  12. sahne, 3. bölüm). Shorts'taki red sebepleriyle bak; kötü kareyi `meta.json` →
  `secilen_gorseller` (`sahne` numarası) ile bul, `haric`'e ekle, `Uzun Video Üret`'i elle çalıştır.
  `kapak.jpg`'ye de bak. Uygunsa kullanıcıya Release linkini ver ve yükleme adımlarını yaz:
  **video.mp4** ve **kapak.jpg**'yi indir → YouTube Studio → **Yükle** → başlık/açıklama/etiketler
  `youtube.txt`'den → **Küçük resim**: kapak.jpg → Çocuklara özel değil → **Para kazanma: Açık**,
  reklam türlerinde **video ortası reklamlar** açık (yerleşim "Otomatik") → Herkese açık.
  Açıklamadaki zaman damgaları YouTube'da otomatik bölüm olur.
- **Bildirim (zorunlu):** Kullanıcı görev sırasında sohbette olmayabilir. Uzun video görsel
  kontrolden geçince GitHub'da **issue aç**: başlık `🎬 Uzun video hazır: <başlık>`, etiket
  `uzun-hazir`; gövde = Release'teki `paylasim.md` (indirme linkleri + başlık/açıklama/etiket/sabit
  yorum ayrı kod bloklarında; kullanıcı telefondan kopyala düğmesiyle yapıştırır). `haric` ile
  yeniden üretildiyse yeni Release'in `paylasim.md`'sini kullan. Kullanıcı GitHub
  uygulamasından bildirim alır. Yeni uzun video gelince eski `uzun-hazir` issue'sunu kapat.

## Görsel kontrol (her video, Buffer'dan önce)

Stok görüntü etiketleri güvenilmez: "shrimp" etiketli suşi, tavada karides, "otter class"
adlı çiçekli ağaç videoya girebiliyor. Bu yüzden hiçbir video gözle bakılmadan paylaşılmaz.

1. Push'tan sonra `Shorts Üret` çalışmalarının bitmesini bekle (~4-5 dk; GitHub MCP
   `actions_list` ile izle). Her video için Release oluşur: `video-<run>-<attempt>-<ad>`.
2. Release'teki `kareler.jpg` dosyasını indir
   (`https://github.com/MeraKKutusu/youtube-bot/releases/download/<etiket>/kareler.jpg`)
   ve Read ile **kendin bak**. Her karede videonun hayvanı (ya da konuyla doğrudan ilgili
   sahne) olmalı. **Red sebebi:** yemek/tabak/mutfak, başka bir hayvan (balık, kunduz vb.),
   insan, manzara/çiçek, oyuncak/çizgi film, renkli boş arka plan, alakasız akvaryum.
   Yakın akraba tür kabul edilebilir (tabanca karidesi yerine başka resif karidesi) ama
   konunun hayvanı en az birkaç karede görünmeli.
   **İlk kare ayrıca:** ilk karede hayvan net görünmeli (en çarpıcı görüntü ilk bölümde).
   Senaryoda `ok` varsa okun ucu hayvana yakın olmalı; boşluğu (su, gökyüzü) gösteriyorsa
   `ok`u başka köşeye al ya da sil ve videoyu yeniden üret. Geri sayımda her bölümde o
   bölümün kendi hayvanı görünmeli.
3. **Uygunsa:** `Videoyu Onayla` workflow'unu (`onayla.yml`) `etiketler` girdisiyle çalıştır
   (iki video virgülle). Bu, Buffer'da sıradaki boş saate koyar.
4. **Uygun değilse:** Release'teki `meta.json` → `secilen_gorseller` listesinden kötü
   görüntünün `kimlik`ini bul (ör. `pixabay-f-744520`) ve senaryoya
   `"haric": ["pixabay-f-744520"]` olarak ekle; gerekirse `arama` alanlarını da değiştir
   (daha genel tür adı, farklı ortam kelimesi). Commit/push et ve `Shorts Üret`'i o senaryo için elle çalıştır
   (`senaryo`, `buffer_paylas: false`), sonra tekrar bak. İki denemede de olmazsa onaylama;
   kullanıcıya hangi videonun neden bekletildiğini söyle.
5. **Gerçek görüntüsü olmayan hayvan:** sistem önce gerçek görüntü arar; hiç bulamazsa
   gerçeğe çok yakın 3D/yapay zekâ görüntüsü dener (`meta.json`'da `yapay_goruntu: true`,
   açıklamaya "görüntüler temsilîdir" notu eklenir, AI etiketi açık). Bunu yalnızca
   görüntüler gerçekçi ise onayla; çizgi film, fantastik ya da hatalı anatomi varsa onaylama.
   Gerçek görüntüsü bulunan bir hayvanda yapay görüntü kullanılmaz.

## Trendler (trend avcısı)

Her pazartesi 07:00'de `Trend Avcısı` workflow'u YouTube'da son 30 günün en çok izlenen hayvan
Shorts'larını tarar, en güçlü 5 konuyu `konular.txt`'nin en üstüne ekler ve sonucu
`yayinlar/trendler/YYYY-MM-DD.json` dosyasına yazar.

- Senaryo yazarken en son trend dosyasındaki `kaliplar` (tutan kanca kalıpları) alanına bak ve
  kancayı bu kalıplardan birine **yapı olarak** uydur (soru, rekor, gizli bilgi, tehlike...).
- Trend konusu satırı yalnızca hayvanı verir ("Great white shark (trend ...)"); o hayvan
  hakkında doğrulanmış, az bilinen, **özgün** bir bilgi seç.
- **Kopyalama yasak:** `en_cok` listesindeki viral videoların başlığını, cümlesini ya da
  anlatım sırasını birebir ya da yakın biçimde kullanma; onları yalnızca hangi hayvanın ve
  hangi kalıbın ilgi gördüğünü anlamak için oku. `senaryo_kontrol.py` başlık ve cümleleri
  viral başlıklarla karşılaştırır, çok benzeyeni hata sayar.

## Kanal yönü (rakip analizi, `yayinlar/rakipler/`)

Benzer kanallarda (Jungle Supreme, Discover Wildlife) milyonları bulan videolar hep
**çatışma ve hayatta kalma** üzerine: av-avcı karşılaşması, yanlış rakibe bulaşan hayvan,
ölümcül savunma taktikleri, "X'ten kat kat tehlikeli" karşılaştırmaları. Uydurma "X ülkesi
milyonlarca Y saldı" hikâyeleri ise çoğunlukla tutmamış (1-20 B izlenme). Bu yüzden:

- **Her gün en az 1 video çatışma temalı olsun** (av-avcı, savunma, zehir, ölümden kaçış).
  `konular.txt`'de `(çatışma)` etiketli konular bunun için. Yeni konu eklerken de yarısını
  çatışma temalı seç.
- Çatışma videosunda kanca bir **karşılaşma** ile açılsın: iki taraf + gerilim
  ("Bir yılan, yanlış kuşu seçti." / "Köpekbalığı onu yuttu. Sonra kustu."). Sonuç ikinci
  ya da üçüncü cümlede, merak bölünerek gelsin.
- Gövde sırası: karşılaşma → silah/taktik → beklenmedik sonuç. `mood` çoğunlukla `tense`
  ya da `epic`; saldırı anını anlatan bölüme `"gerilim": true`.
- Karşılaştırma ve rekor kalıbı ("100 kat", "en hızlı", "tek bir ısırıkta") yalnızca
  kaynakta açıkça geçen rakamla kullanılır; tartışmalıysa "yaklaşık" de ya da kullanma.
- **Yasak:** uydurma senaryo, sahnelenmiş/yapay olay, "hükümet X saldı" tarzı yalan hikâye,
  rakip başlıklarını çevirip kullanmak. Gerçek, kaynaklı bir olay ya da araştırma anlat.
  `senaryo_kontrol.py` rakip başlıklarını da kopya denetimine katar.

### Başarılı kanallardan öğrenilenler (araştırma, 27 Kasım 2026)

- **Zack D. Films** (~28-30 Mn abone, ~84 Mr izlenme): ilk saniye bir "sözleşme" (soru ya da
  iddia), video cevap verildiği an biter; ~30 sn; tek soru, tek video; başlık etiket değil
  kanca, en fazla 1 emoji; açıklama neredeyse boş.
- **Jake Fellman** (YouTube'un en hızlı büyüyenlerinden): çoğu video 20 sn altı, "izleyici
  sonun geldiğini görmeden" biter; Shorts'lar bir yıl boyunca izlenmeye devam eder, ilk
  milyon çoğu zaman bir ay sürer (sabır); 6-8 ayda bir biçimi tazele.
- Hayvan bilgisi kanallarında en çok tutanlar: karşılaştırma, "en ölümcül", "süper güçlü
  hayvanlar", gerçek av-avcı karşılaşmaları; en az **günde 1-2 video** düzenli.
- **Bizim eksiklerimiz ve kararlar:** (1) videolar uzundu (~35 sn) → 25-30 sn; (2) sonda
  "Takip et" çağrısı vardı → döngü kapanışı; (3) stok görüntü konuyla tam eşleşmiyordu →
  yalnızca görüntüsü bulunabilen hayvanlar; (4) tek platform eksikti → Buffer'a Instagram
  bağlanırsa aynı video Reels olarak da gider (`BUFFER_INSTAGRAM_KANAL`, isteğe bağlı).
- Elle yapılabilecekler (otomasyon yapamıyor): TikTok'ta videoya popüler bir ses düşük
  seviyede eklemek, yorumlara videolu cevap, profil açıklaması + sabit 3 en iyi video.

### Kendi kanal verimiz (TikTok, 20-26 Kasım 2026)

- En çok izlenenler **tuhaf/ürkütücü yaşam biçimleri**: inci balığı (640), çöl bukalemunu
  (526), balığın dilini yiyen parazit (420), zombi karınca (415). Bilinen "tatlı" konular
  tutmadı: el ele uyuyan su samurları (16), orman kurbağası (74).
- İzleyicinin %74'ü erkek; çatışma/gerilim yönü doğru.
- Trafiğin ~%8'i aramadan geliyor. Aranan ifadeler konu fikridir: "kan fışkırtan kertenkele",
  "pabuç gagalı", "yaban sineği zümrüt", "dünyanın en büyük ahtapotu".
- Bu yüzden: yeni konu eklerken yaklaşık üçte birini **parazit, zombileştiren canlı, tuhaf
  yaşam** konularından seç; insanların arayacağı Türkçe ifadeyi (`kan fışkırtan kertenkele`)
  başlığa, ilk cümleye ve hashtag'e koy. Kanca yazısı tuhaf şeyin adını açıkça söylesin
  ("Balığın dilini yiyor!") ama sonucu vermesin.
- **Görüntüsü olmayan hayvanı konu seçme:** konu eklerken hayvanın (ya da çok yakın
  akrabasının) stokta bulunabilir olmasına dikkat et. #17 bombardıman böceğinde iki
  denemede de gerçek böcek gelmedi. Etiketinde `insect` geçen görseller sistemce
  reddedilir; `arama`ya `insect` yazma.
- **Buffer'ın YouTube sınırı (12 Aralık 2026):** ücretsiz planda kanal başına **kayan 24 saatte en fazla 2**
  gönderi. Eski hafta sonu saatleri (Cuma 17:30 → Cmt 11:30) 24 saatte 3 gönderi yaptı ve #64 YouTube'da
  düştü. Bu yüzden saatler **her gün aynı** (12:30, 21:30): bir slot bir gün öncekinden erken olursa sınır
  aşılır. `slot_sec` her adayı `limit_uygun` ile denetler. Saat değiştirirken yalnızca **ileriye** kaydır
  ve her gün için aynı yap; Buffer'a elle gönderi ekleme (24 saat sayımına girer). "daily posting limit"
  hatası gelirse videoyu YouTube'a elle yüklemesini kullanıcıya söyle (elle yükleme sayıma girmez).
- **YouTube günde 1 (15 Aralık 2026):** Buffer ücretsiz planda YouTube'a artık **günde en fazla 1**
  gönderi kabul ediyor (#88'de "maximum number of posts YouTube allows in a day (1)"). Kullanıcı
  "YouTube günde 1, TikTok günde 2" yolunu seçti. `buffer.py` YouTube'u ayrı takvimde planlar: her gün
  yalnızca **12:30** (`YOUTUBE_SAATLER`), en yakın boş gün TikTok saatinden en fazla 2 gün sonraysa.
  Değilse YouTube **atlanır** (`"youtube": {"atlandi": ...}`), video TikTok'ta yine yayınlanır; bu hata
  değildir, onay başarılı sayılır. Sonuç: günde 2 video TikTok'a, 1'i YouTube'a. Buffer sırası sayılırken
  her senaryonun **son** kaydı sayılır (`son_kayitlar`). Ücretli plana geçilirse Variables'a
  `BUFFER_YOUTUBE_GUNLUK_LIMIT=2` eklenir ve `YOUTUBE_SAATLER`'e 21:30 geri konur.
- **Eski 21:30 YouTube gönderileri (15 Aralık 2026):** kural değişmeden önce sıraya konan videolar
  Buffer'da YouTube'a 21:30'da da planlıydı; 14.12 21:30'dan sonra 15.12 12:30 (#73) "daily posting
  limit" ile düştü. `YouTube Takvim Düzelt` workflow'u (`buffer.py youtube-duzelt`) günde-1 kuralını
  bozan planlı YouTube gönderilerini siler (TikTok kopyası kalır, kayda `youtube.atlandi` yazılır).
  Her sabah 09:07'de kendiliğinden çalışır; YouTube'da "daily posting limit" görürsen elle de çalıştır.
- Paylaşım saatlerini (`scripts/buffer.py` → `GUN_SLOTLARI`) 2-3 haftalık veri birikmeden
  değiştirme; ilk veri gece 00-01 aktifliği gösteriyor ama örnek çok küçük.

### Kanal verisi (29 Kasım 2026, iki platform)

- **YouTube Shorts tutarlı:** Türkçe videolar 1-1,4 B (en iyisi aksolotl 1,4 B). İlk İngilizce
  altyazılı videolar 704-960'ta kaldı; Türkçe altyazıya geçiş doğruydu, geri dönme.
- **TikTok zayıf ve kancaya çok duyarlı:** aynı aksolotl videosu YouTube'da 1,4 B, TikTok'ta 90.
  En iyisi ahtapot (2.717) kapağında soru vardı ("Gerçekten var mı?"). Merak bırakan kancalar
  350-527 aldı ("Gergedanın gizli bekçisi", "Ama asıl sürpriz: gözleri", "…dilini yiyor!").
  **Cevabı veren düz cümleler 90-120'de kaldı:** "Hamile kalan babalar" (98), "Kalbini bile
  yeniden yapar" (90), "Orka, köpekbalığını avladı" (118), "El ele uyuyan hayvanlar" (113).
- Bu yüzden `kanca_yazisi.tr` **soru, ünlem ya da yarım bilgi** olsun; bilgiyi vermesin, sordursun
  ("Bu baba ne taşıyor?", "Kalbi durunca ne oluyor?", "Bunu kimse bilmiyor"). `senaryo_kontrol.py`
  düz cümleye uyarı verir.
- **Kalıcı başlık:** YouTube kapak karesini videonun ortasından seçiyor ve kapaklarda yarım altyazı
  görünüyordu. Kanca yazısı artık söndükten sonra küçük olarak sonuna kadar üstte kalır
  (`KALICI_BASLIK`, varsayılan açık). Bu yüzden kanca yazısı tek başına kapak başlığı gibi
  okunmalı.

## Erişim kuralları (izlenme için)

YouTube Shorts ve TikTok yeni videoyu önce küçük bir izleyici grubuna gösterir; ilk
saniyelerde kaydırılmayan ve sonuna kadar izlenen video daha geniş kitleye açılır. TikTok
aramada konuşmayı (transkript), ekrandaki yazıyı ve açıklamayı okur. Bu yüzden:

- **Hayvanın Türkçe adı ilk 2 cümlede sesli geçsin** (ör. "Bu bir aksolotl."), mümkünse
  ilk cümlede. `kanca_yazisi.tr` da merak uyandırsın ama boş vaat olmasın.
- **`yayin.tr.baslik`:** insanların arayacağı ifadeyle başla, hayvanın adı ilk 3 kelimede
  olsun ("Aksolotl kalbini nasıl yeniden yapar?"). En fazla 60 karakter, 0-1 emoji.
- **`yayin.tr.hashtagler` (4-5 adet, sıra önemli):** YouTube açıklamadaki ilk 3 hashtag'i
  başlığın üstünde tıklanabilir gösterir; TikTok'ta en iyi sonuç 1 geniş + 2-3 niş etiket.
  Hashtag dağıtım yapmaz, videoyu doğru kitleye **sınıflandırır**; bu yüzden alakalı ve
  az sayıda. Sıra:
  1. **Hayvanın Türkçe adı**, insanların aradığı haliyle, Türkçe karakterle:
     `#köpekbalığı`, `#ahtapot`, `#aksolotl`; aranan ifade varsa o (`#kanfışkırtankertenkele`).
  2. **Konuya özel niş:** `#parazit`, `#zehirlihayvanlar`, `#derindeniz`, `#yırtıcıhayvanlar`,
     `#tuhafhayvanlar`, `#denizcanlıları` (boşluk yok, tek kelime).
  3. **Geniş kategori:** `#hayvanlar` (kara) ya da `#deniz` / `#okyanus` (deniz).
  4. *(isteğe bağlı)* `#belgesel`, `#doğa`, `#vahşidoğa`, `#bilgi`; videolar arasında değiştir.
  - `#shorts` yazılabilir; sistem onu YouTube'da **sona** alır (ilk 3'ü işgal etmesin),
    TikTok'tan çıkarır. TikTok'a eksikse `#ilginçbilgiler` (geniş Türkçe keşif etiketi) eklenir.
  - **Yasak (kontrol hata verir):** İngilizce etiket (Türkçe sesli videoya yabancı izleyici
    getirir, anlamadan kaydırır, izlenme oranı düşer), `#fyp`, `#keşfet`, `#viral`,
    `#abone` gibi genel etiketler, videoda olmayan konunun etiketi (YouTube'un yanıltıcı
    meta veri kuralı).
- **`yayin.tr.aciklama` (arama için):** YouTube'da açıklamanın ilk satırı arama sonucunda,
  TikTok'ta altyazıda (başlığın hemen altında) görünür; ikisi de aramada okunur. 1. cümle
  hayvanın Türkçe adı + aranan ifade + merak (soru ya da yarım bilgi), 2. cümle kaynaktaki somut
  ayrıntı (yer, araştırmacı, ölçüm). Videonun son sürprizini açıklamada verme. Seri adı ve
  müzik atfını sistem ekler.
- **Aksiyon önce:** kancadan hemen sonra en gerilimli sahne gelsin (saldırı, dönüşüm); arka plan
  bilgisi (yumurta sayısı, yaşam alanı) ortaya. İlk 3 saniyede tempo düşerse izleyici kaydırır.
- **Kalıp tekrarı yok:** YouTube aynı şablonla seri üretilmiş görünen videoların gelirini
  kısıtlıyor. Son 3 senaryoyu oku; aynı geçiş cümlesini ("Asıl şaşırtıcı olan şu.",
  "Ama iş burada bitmiyor.") ve aynı kapanışı art arda kullanma. Kanca biçimini
  (soru / karşılaşma / rekor / gizli bilgi) her videoda değiştir.
- **Özgün değer:** her senaryoda kaynakta geçen en az bir somut ayrıntı (yer, yıl,
  araştırmacı, ölçüm) olsun; genel geçer "ilginç bilgi" tekrarı değil.
- **TikTok sürümü:** TikTok verisinde (Kasım 2026) izleyicilerin çoğu 0:02'de kaydırıyordu; ortalama
  izlenme %27. Bu yüzden her videonun ayrıca %12 hızlı `video_tiktok.mp4` sürümü üretilir ve TikTok'a o
  gider. Kancadan sonra uzun duraklama yok, ilk cümle bitince görüntüde ani yakınlaştırma (jump cut) var,
  kanca yazısı ilk iki cümle boyunca ekranda. Kanca yazısı cevabı vermesin, merak bıraksın.
  TikTok açıklamasında seri numarası hashtag'siz yazılır (`Bölüm 16`).
- AI etiketi açık kalır (`AI_ETIKETI=true`); YouTube açıklamasına göre etiket tek başına
  erişimi düşürmez.

## İlk kare ve formatlar (araştırma, 28 Kasım 2026)

Benzer büyük kanallar az videoyla büyüdü: **@eunoversal** 25 videoda 101 B abone (en iyi
videolar 694 B, 135 B, 85 B), **@primevalatlas** 26 videoda 41 B abone (izlenmeler 3 B ile
397 B arasında dalgalı). Ortak nokta konu değil, **ilk saniye**: eunoversal'ın her videosunun
ilk karesi aynı formülde → devasa/ürkütücü hayvan + boyut karşılaştırması (gemi, insan,
kule) + sarı ok + tek kelimelik dev sıfat ("TERRIFYING!", "GIGANTIC!", "CREEPIEST!").
Primeval Atlas yalnızca sinematik görüntüye güveniyor; tutarlı değil. Shorts ve TikTok
ilk 2 saniyede kaydırılan videonun dağıtımını kesiyor. Bu yüzden:

- **`vurgu` (zorunlu):** ilk cümle boyunca ekranın ortasında dev, beyaz, tek kelime.
  Ünlemli, duygusal bir sıfat: `DEV!`, `ÖLÜMCÜL!`, `ÜRKÜTÜCÜ!`, `KABUS!`, `KADİM!`,
  `ÖLÜMSÜZ!`, `ZOMBİ!`, `CANAVAR!`, `İMKANSIZ!`, `TUHAF!`. En fazla 12 harf. Kanca yazısındaki
  kelimeyi tekrar etme. Son 5 videoda kullanılan kelimeyi kullanma. Doğru olmalı: küçük
  bir hayvana `DEV!` deme.
- **`ok` (isteğe bağlı):** `sol-ust` | `sag-ust` | `sol-alt` | `sag-alt`. Seçilen köşeden
  ekranın ortasına bakan sarı ok. Hayvan genelde ortada olduğu için çoğu videoda `sag-ust`
  yeterli; görsel kontrolde okun hayvanı gösterdiğini doğrula. Her videoda değil, yaklaşık
  yarısında kullan (her videoda aynı ok = şablon görüntüsü).
- **İlk bölümün `arama`sı** en çarpıcı anı istesin: `open mouth`, `teeth`, `closeup`,
  `attack`, `huge`, `eye` gibi kelimeler hayvan adıyla birlikte (`crocodile open mouth`).
  Uzak plan, sakin yüzme, manzara ilk sahne olmaz.
- **Sahte yok:** eunoversal'daki gibi yapay zekâyla üretilmiş "gemiyi yutan köpekbalığı"
  türü görüntüler kullanılmaz. Ölçek, gerçek ölçümle **sözlü** verilir; görüntü gerçektir.

### Formatlar (`format` alanı, zorunlu)

Aynı format art arda iki videoda kullanılmaz; haftada her formattan en az bir video olsun.

| `format` | Ne | Kanca örneği |
|---|---|---|
| `karsilasma` | Av-avcı, savunma, zehir (bkz. Kanal yönü) | "Bir yılan, yanlış kuşu seçti." |
| `olcek` | Boyut/güç/hız, tanıdık bir şeyle karşılaştırma | "Bu dev kalamarın gözü bir tabak kadar." |
| `geri_sayim` | 3 hayvan, 3'ten 1'e; en şaşırtıcısı 1 numara | "Okyanusun en ölümcül 3 canlısı." |
| `tuhaf_yasam` | Parazit, zombileştiren canlı, tuhaf vücut | "Bu parazit balığın dili oluyor." |
| `tek_bilgi` | Tek soru, tek cevap (Zack D. Films kalıbı) | "Köpekbalıkları neden hiç durmaz?" |

- **`olcek`:** karşılaştırma nesnesi herkesin bildiği bir şey olsun: insan boyu, otobüs,
  futbol sahası, buzdolabı, ev kedisi, 10 katlı bina. Rakam kaynakta geçmeli; ortalama
  değeri kullan, en büyük kayıt değilse "en büyükleri" de. Uydurma oran yok.
- **`geri_sayim`:** 3 bölüm (ya da 3 ana bölüm + kısa giriş), her bölümde **kendi `hayvan`
  alanı** ve o hayvanın adını içeren `arama`. Üst düzey `hayvan` 1 numaranın hayvanıdır.
  Her madde 1-2 cümle; "Üç." / "İki." / "Ve bir numara…" geçişleri. 1 numarayı sona sakla,
  döngü cümlesi 3 numaraya bağlansın. Sayılar ekranda kanca yazısıyla da verilebilir.
  Görüntüsü bulunamayan hayvanı listeye koyma.
- Yayın sayısı **günde 2** kalır, artırma (yedek videolar sonraki günlerin slotlarına gider,
  bkz. **Kesintisiz yayın ve aylık stok**). YouTube'un "özgün olmayan içerik" kuralı
  (Temmuz 2026) şablonla seri üretilmiş görünen kanalların tamamının gelirini kesebiliyor;
  format, vurgu kelimesi, ok ve kanca biçimi bu yüzden sürekli değişir.

## Senaryo kuralları (25-30 sn)

- Seslendirme Türkçe (edge-tts, Ahmet), **belgesel anlatıcısı** tonunda: hafif yavaş (-3%),
  pes (-6Hz); cümle aralarında, kancadan ve sorulardan sonra kısa duraklamalar sistem
  tarafından eklenir. Bu yüzden metin kısa tutulur: toplam **44-52 Türkçe kelime** (hız -3%; hedef ~25-30 sn, kalite kontrolü 24 sn altını
  reddeder). Kısa video sonuna kadar izlenir ve tekrar oynar; bu, erişimi en çok artıran sinyal.
- **Anlatıcı üslubu:** kısa, vurucu cümleler (çoğunlukla 3-8 kelime); her cümle tek bir bilgi.
  Merak uyandıran duraklama için bilgiyi ikiye böl: önce merak ettiren yarım cümle, sonra
  cevap ("Ama bir sorun var." → "Yüzerken kalbi durur."). Gerilimi artıran kelimeler
  ("ama", "üstelik", "asıl şaşırtıcı olan") cümle başında. Uzun yan cümle, parantez,
  sayı yığını yok. Sesli okunduğunda ağır ve dramatik bir belgesel gibi akmalı.
- **0-2 sn kanca:** ilk cümle tek başına şok edici bir iddia ya da soru olsun, kısa olsun.
  `kanca_yazisi`: ekranın üstünde görünen **3-5 kelimelik** yazı (en ve tr).
- **Gövde:** 2-3 şaşırtıcı detay. Her bölüm bir sahne; sahne cümle sonunda değişir.
- **Kapanış = döngü (loop):** video **en çarpıcı son bilgiyle** biter; "Takip et" çağrısı ve
  kapanış sorusu yok (izleyici o anda kaydırıyor). Son cümle mümkünse ilk cümleye bağlansın,
  video başa dönünce kesintisiz devam ediyormuş gibi dursun
  (ilk: "Bu kurbağanın kalbi durur." … son: "Ve bahar gelince, yine…" → başa döner).
  En şaşırtıcı bilgiyi sona sakla. İzleyiciye soru yalnızca `sabit_yorum`'da.
- Her cümlenin `tr` (seslendirilen) ve `en` (altyazı) hali olsun. İngilizce çeviri kısa ve
  doğal olsun, Türkçe cümleden çok uzun olmasın.
- `mood`: `tense` | `mysterious` | `fun` | `epic`. Gerilimli bölümlere `"gerilim": true`
  ekleyebilirsin (alçak uğultu çalar).
  Arka plan müziği mood'a göre lisanslı kütüphaneden gelir (`assets/muzik/`, Kevin MacLeod,
  CC BY 4.0); atıf açıklamaya otomatik eklenir, silme. Telifli/trend ses ekleme.
- `sabit_yorum`: izleyiciye soru (en ve tr). Kullanıcı bunu videonun altına sabitler.
- `yayin.en` ve `yayin.tr`: `baslik` (en fazla 70 karakter, seri numarasını yazma; sistem
  ekler), `aciklama` (1-2 cümle; aşağıya bak), `hashtagler` (3-5 adet; `tr` için yukarıdaki sıra, `en` İngilizce).
  Sistem YouTube'a en fazla 4 konu etiketi + `#shorts`, TikTok'a en fazla 5 etiket gönderir.
  **Yayın dili Türkçe** (`ALTYAZI_DILI` varsayılanı `tr`): seslendirme Türkçe olduğu için
  izleyicinin gördüğü başlık, açıklama, altyazı ve sabit yorum `tr` alanlarından gelir;
  `tr` alanlarını asıl metin gibi özenle yaz. `en` alanları yedek olarak yine doldurulur.
- `hayvan`: videodaki hayvanın İngilizce adı (ör. `greenland shark`, `box jellyfish`, `lion`).
  Görseller yalnızca etiketinde bu adın son kelimesi (`shark`, `jellyfish`, `lion`) geçenlerden
  seçilir; böylece ilgisiz hayvan ya da manzara görüntüsü gelmez.
- `arama`: Pixabay için İngilizce, **her birinde hayvanın adı geçen** 2-4 kelime
  (ör. `mantis shrimp reef`). Yer adı (`arctic`, `greenland`), soyut kavram (`sleeping`,
  `heat`) ya da başka hayvan (`lioness` yerine `lion female`) tek başına kullanma; tür adı
  her zaman aramada olsun. Nadir hayvanlarda stok görüntü az olabilir; o zaman genel tür
  adıyla ara (`greenland shark` yerine bazı bölümlerde `shark deep sea`).
- Mit, abartı ve tık tuzağı yalan yok. Başlık şaşırtıcı olabilir ama doğru olmalı.

## Senaryo JSON biçimi

```json
{
  "seri_no": 12,
  "konu": "Mantis shrimp punch",
  "hayvan": "mantis shrimp",
  "format": "olcek",
  "mood": "epic",
  "vurgu": { "en": "DEADLY!", "tr": "ÖLÜMCÜL!" },
  "ok": "sag-ust",
  "kanca_yazisi": { "en": "Fastest punch on Earth", "tr": "Dünyanın en hızlı yumruğu" },
  "sabit_yorum": { "en": "Would you keep one in an aquarium? 👇", "tr": "Akvaryumda besler miydin? 👇" },
  "yayin": {
    "en": { "baslik": "...", "aciklama": "...", "hashtagler": ["#shorts", "#mantisshrimp", "#animalfacts"] },
    "tr": { "baslik": "...", "aciklama": "...", "hashtagler": ["#mantiskarides", "#yırtıcıhayvanlar", "#deniz", "#belgesel"] }
  },
  "kaynaklar": ["https://..."],
  "bolumler": [
    { "arama": "mantis shrimp", "cumleler": [ { "tr": "...", "en": "..." } ] },
    { "arama": "mantis shrimp reef", "gerilim": true, "cumleler": [ { "tr": "...", "en": "..." } ] }
  ]
}
```

`geri_sayim` formatında her bölüme kendi hayvanı yazılır:
`{ "hayvan": "box jellyfish", "arama": "box jellyfish ocean", "cumleler": [...] }`.

`"test": true` olan senaryolar (ör. `ornek.json`) üretilir ama Buffer'a gönderilmez.

## Güvenlik

API anahtarları yalnızca GitHub Secrets'ta durur (`PIXABAY_API_KEY`, `PEXELS_API_KEY`,
`BUFFER_API_KEY`). Hiçbir dosyaya, commit'e ya da sohbete yazma.
