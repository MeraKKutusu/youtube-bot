#!/usr/bin/env python3
"""Buffer API (GraphQL, https://api.buffer.com) ile videoları YouTube ve TikTok'ta sıraya koyar.

Komutlar:
  sirala   : kalite kontrolünden geçen videoyu ertesi günün boş slotuna
             (her gün 12:30 ve 21:30 Europe/Istanbul; Buffer'ın kayan 24 saat sınırına uyar) iki kanala da planlar
  kanallar : bağlı Buffer kanallarını listeler (kurulum kontrolü için)

Ortam değişkenleri:
  BUFFER_API_KEY          (zorunlu, GitHub Secret)
  BUFFER_ORG_ID           (isteğe bağlı; yoksa hesaptaki ilk organizasyon)
  BUFFER_YOUTUBE_KANAL    (isteğe bağlı; birden çok YouTube kanalı varsa adı)
  BUFFER_TIKTOK_KANAL     (isteğe bağlı; birden çok TikTok kanalı varsa adı)
  BUFFER_INSTAGRAM_KANAL  (isteğe bağlı; Instagram bağlıysa Reels olarak da paylaşılır)
  BUFFER_GUNLUK_LIMIT     ("2" varsayılan = ücretsiz plan; kayan 24 saatteki en fazla gönderi)
  AI_ETIKETI              ("true" varsayılan; YouTube ve TikTok'ta "AI ile üretildi" işareti)
  YOUTUBE_KATEGORI        ("15" varsayılan = Pets & Animals)

Medya olarak GitHub Release asset URL'si verilir. Buffer videoyu paylaşım anında
indirdiği için Release'ler paylaşımdan önce silinmemelidir.
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

API = "https://api.buffer.com"
SAAT_DILIMI = ZoneInfo("Europe/Istanbul")
# Gün bazlı paylaşım saatleri (İstanbul). weekday(): 0=Pazartesi ... 6=Pazar
#
# ÖNEMLİ (12 Aralık 2026): Buffer ücretsiz planda YouTube kanalına **kayan 24 saatte en fazla 2**
# gönderi izin veriyor (takvim günü değil). Eskiden Cuma 17:30/21:30 + Cumartesi 11:30 vardı;
# Cumartesi 11:30'daki gönderi 24 saat içindeki 3. gönderi olduğu için YouTube'da düştü (#64).
# Günde 2 gönderiyle bu sınıra hiç takılmamanın tek yolu her gün AYNI saatler: bir saat bir gün
# öncekinden erken olursa o 24 saatte 3 gönderi olur. Bu yüzden her gün 12:30 ve 21:30.
# slot_sec() ayrıca her adayı 24 saat penceresiyle denetler (bkz. limit_uygun); saatler ileride
# değiştirilse bile sınırı aşan slot seçilmez.
GUNLUK_SAATLER = ((12, 30), (21, 30))
GUN_SLOTLARI = {g: GUNLUK_SAATLER for g in range(7)}
PENCERE = timedelta(hours=24)
# Kayan 24 saatteki en fazla gönderi. Ücretsiz plan: 2. Ücretli plana geçilirse GitHub'da
# Variables → BUFFER_GUNLUK_LIMIT = 100 yapılır.
try:
    GUNLUK_LIMIT = max(1, int(os.environ.get("BUFFER_GUNLUK_LIMIT", "2")))
except ValueError:
    GUNLUK_LIMIT = 2
SLOTLAR = GUN_SLOTLARI[0]  # geriye dönük uyumluluk

# YOUTUBE (15 Aralık 2026): Buffer ücretsiz planda YouTube'a artık GÜNDE EN FAZLA 1 gönderi kabul
# ediyor ("maximum number of posts YouTube allows in a day (1)", #88). TikTok/Instagram günde 2
# devam eder. YouTube'un kendi takvimi var: her gün yalnızca 12:30. Her video YouTube'da en yakın
# boş 12:30'a gider; bu, TikTok saatinden en fazla YT_MAX_GECIKME sonra değilse YouTube atlanır
# (videonun kendisi TikTok'ta yine yayınlanır; istenirse YouTube'a elle yüklenir, elle yükleme
# Buffer sayımına girmez). Böylece YouTube'da birikme olmaz ve sıra hiçbir zaman şişmez.
YOUTUBE_SAATLER = ((12, 30),)
try:
    YOUTUBE_LIMIT = max(1, int(os.environ.get("BUFFER_YOUTUBE_GUNLUK_LIMIT", "1")))
except ValueError:
    YOUTUBE_LIMIT = 1
YT_MAX_GECIKME = timedelta(days=2)
EN_AZ_ONCE = timedelta(hours=2)   # slot en az bu kadar ileride olmalı


class BufferHatasi(RuntimeError):
    pass


def _anahtar():
    a = os.environ.get("BUFFER_API_KEY", "").strip()
    if not a:
        raise BufferHatasi("BUFFER_API_KEY secret'ı eklenmemiş")
    return a


def gql(sorgu, degiskenler=None, deneme=4):
    import requests

    for i in range(1, deneme + 1):
        try:
            r = requests.post(API, json={"query": sorgu, "variables": degiskenler or {}},
                              headers={"Authorization": f"Bearer {_anahtar()}",
                                       "Content-Type": "application/json"}, timeout=60)
        except requests.RequestException as e:
            if i == deneme:
                raise BufferHatasi(f"Buffer'a bağlanılamadı: {type(e).__name__}")
            time.sleep(5 * i)
            continue
        if r.status_code in (401, 403):
            raise BufferHatasi(f"Buffer anahtarı reddedildi (HTTP {r.status_code}); "
                               "BUFFER_API_KEY secret'ını yenileyin")
        try:
            veri = r.json()
        except ValueError:
            veri = {}
        hatalar = veri.get("errors") or []
        bekle = None
        for h in hatalar:
            ek = h.get("extensions") or {}
            if ek.get("code") == "RATE_LIMIT_EXCEEDED":
                bekle = int(ek.get("retryAfter") or 60)
        if r.status_code == 429 or bekle:
            bekle = bekle or 60
            if bekle > 180 or i == deneme:
                raise BufferHatasi(f"Buffer istek sınırı aşıldı; {bekle} sn sonra yeniden deneyin")
            time.sleep(bekle)
            continue
        if r.status_code >= 500 and i < deneme:
            time.sleep(5 * i)
            continue
        if hatalar:
            raise BufferHatasi("; ".join(str(h.get("message")) for h in hatalar)[:800])
        if r.status_code >= 400:
            raise BufferHatasi(f"Buffer HTTP {r.status_code}")
        return veri.get("data") or {}
    raise BufferHatasi("Buffer isteği başarısız")


def organizasyon_id():
    if os.environ.get("BUFFER_ORG_ID", "").strip():
        return os.environ["BUFFER_ORG_ID"].strip()
    veri = gql("query { account { organizations { id name } } }")
    orglar = (veri.get("account") or {}).get("organizations") or []
    if not orglar:
        raise BufferHatasi("Buffer hesabında organizasyon bulunamadı")
    return orglar[0]["id"]


def kanallari_getir(org):
    veri = gql("""query K($org: OrganizationId!) {
      channels(input: { organizationId: $org }) {
        id name displayName service isDisconnected isLocked
      }
    }""", {"org": org})
    return veri.get("channels") or []


def kanal_sec(kanallar, servis, istenen_ad=""):
    adaylar = [k for k in kanallar if str(k.get("service")).lower() == servis
               and not k.get("isDisconnected") and not k.get("isLocked")]
    if istenen_ad:
        ad = istenen_ad.strip().lower()
        adaylar = [k for k in adaylar if ad in (str(k.get("name", "")).lower(),
                                                str(k.get("displayName", "")).lower())] or []
    if not adaylar:
        raise BufferHatasi(f"Buffer'da bağlı ve aktif bir {servis} kanalı bulunamadı")
    return adaylar[0]


# ---------------------------------------------------------------- kayıt ve slot

def kayitlari_oku(yol):
    kayitlar = []
    if Path(yol).is_file():
        for satir in Path(yol).read_text(encoding="utf-8").splitlines():
            satir = satir.strip()
            if satir:
                try:
                    kayitlar.append(json.loads(satir))
                except json.JSONDecodeError:
                    pass
    return kayitlar


def son_kayitlar(kayitlar):
    """Her senaryonun yalnızca en son kaydı (kısmi kayıt sonradan tamamlanınca çift sayılmasın)."""
    son = {}
    for k in kayitlar:
        son[k.get("senaryo") or id(k)] = k
    return list(son.values())


def youtube_zamani(k):
    """Kayıttaki YouTube gönderisinin saati (UTC datetime) ya da None."""
    yt = k.get("youtube") or {}
    if "id" not in yt or k.get("durum") not in ("planlandi", "kismi"):
        return None
    return _zaman(yt.get("due_at") or k.get("due_at"))


def kayit_ekle(yol, kayit):
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "a", encoding="utf-8") as f:
        f.write(json.dumps(kayit, ensure_ascii=False) + "\n")


def _zaman(iso):
    try:
        return datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except ValueError:
        return None


def limit_uygun(zamanlar, aday, limit=None, pencere=PENCERE):
    """aday eklendiğinde, adayı içeren hiçbir 24 saatlik pencerede `limit`ten fazla gönderi olmamalı.

    Pencere uçları dahil sayılmaz; tam 24 saat arayla gönderi serbesttir (her gün aynı saat).
    Yalnızca adayı içeren pencereler denetlenir; geçmişteki bir sorun yeni slotları kilitlemez.
    """
    limit = limit or GUNLUK_LIMIT
    ts = sorted(t for t in zamanlar if abs(t - aday) < pencere)
    ts.append(aday)
    ts.sort()
    i = ts.index(aday)
    # adayı içeren her (limit+1)'lik ardışık grup 24 saatten kısa sürede sığıyorsa sınır aşılır
    for bas in range(max(0, i - limit), i + 1):
        son = bas + limit
        if son < len(ts) and ts[son] - ts[bas] < pencere:
            return False
    return True


def slot_sec(kayitlar, simdi=None):
    """Bugünden başlayarak GUN_SLOTLARI saatlerinden, Buffer'ın kayan 24 saat sınırını aşmayan
    ilk boş olanı (UTC) döndürür."""
    simdi = simdi or datetime.now(timezone.utc)
    kayitlar = son_kayitlar(kayitlar)
    dolu = {k.get("due_at") for k in kayitlar if k.get("durum") in ("planlandi", "kismi")}
    zamanlar = [t for t in (_zaman(i) for i in dolu) if t]
    gunluk = {}   # yerel tarih -> o gün planlı gönderi sayısı
    for t in zamanlar:
        d = t.astimezone(SAAT_DILIMI).date()
        gunluk[d] = gunluk.get(d, 0) + 1
    bugun = simdi.astimezone(SAAT_DILIMI).date()
    for gun in range(0, 31):   # bugün de olur (en az EN_AZ_ONCE ileride ise)
        tarih = bugun + timedelta(days=gun)
        if gunluk.get(tarih, 0) >= len(GUN_SLOTLARI[tarih.weekday()]):
            continue
        for saat, dakika in GUN_SLOTLARI[tarih.weekday()]:
            yerel = datetime(tarih.year, tarih.month, tarih.day, saat, dakika, tzinfo=SAAT_DILIMI)
            utc = yerel.astimezone(timezone.utc)
            iso = utc.strftime("%Y-%m-%dT%H:%M:%S.000Z")
            if iso in dolu or utc - simdi < EN_AZ_ONCE:
                continue
            if not limit_uygun(zamanlar, utc):
                continue
            return iso, yerel
    raise BufferHatasi("30 gün içinde Buffer'ın günlük sınırına uyan boş slot bulunamadı")


def youtube_slot_sec(kayitlar, ana_utc, simdi=None):
    """YouTube için en yakın boş 12:30 (UTC iso, yerel) ya da None (atla).

    ana_utc: videonun TikTok saati. YouTube saati bundan en fazla YT_MAX_GECIKME sonra olabilir.
    """
    simdi = simdi or datetime.now(timezone.utc)
    zamanlar = [t for t in (youtube_zamani(k) for k in son_kayitlar(kayitlar)) if t]
    dolu = {t.strftime("%Y-%m-%dT%H:%M") for t in zamanlar}
    bugun = simdi.astimezone(SAAT_DILIMI).date()
    son_tarih = (ana_utc + YT_MAX_GECIKME).astimezone(SAAT_DILIMI).date()
    gun = 0
    while bugun + timedelta(days=gun) <= son_tarih:
        tarih = bugun + timedelta(days=gun)
        gun += 1
        for saat, dakika in YOUTUBE_SAATLER:
            yerel = datetime(tarih.year, tarih.month, tarih.day, saat, dakika, tzinfo=SAAT_DILIMI)
            utc = yerel.astimezone(timezone.utc)
            if utc - simdi < EN_AZ_ONCE or utc - ana_utc > YT_MAX_GECIKME:
                continue
            if utc.strftime("%Y-%m-%dT%H:%M") in dolu:
                continue
            if not limit_uygun(zamanlar, utc, limit=YOUTUBE_LIMIT):
                continue
            return utc.strftime("%Y-%m-%dT%H:%M:%S.000Z"), yerel
    return None


def url_kontrol(url, deneme=6):
    import requests

    for i in range(1, deneme + 1):
        try:
            r = requests.head(url, allow_redirects=True, timeout=30)
            if r.status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(5 * i)
    raise BufferHatasi(f"video adresine erişilemiyor: {url}")


# ---------------------------------------------------------------- gönderi

GONDERI = """mutation G($input: CreatePostInput!) {
  createPost(input: $input) {
    __typename
    ... on PostActionSuccess { post { id dueAt } }
    ... on MutationError { message }
  }
}"""


def gonderi_olustur(girdi):
    try:
        veri = gql(GONDERI, {"input": girdi})
    except BufferHatasi as e:
        # Şema bu alanı tanımıyorsa onsuz bir kez daha dene
        if "aiAssisted" in str(e) and "aiAssisted" in girdi:
            girdi = {k: v for k, v in girdi.items() if k != "aiAssisted"}
            veri = gql(GONDERI, {"input": girdi})
        else:
            raise
    sonuc = veri.get("createPost") or {}
    if sonuc.get("post"):
        return sonuc["post"]["id"]
    raise BufferHatasi(sonuc.get("message") or f"beklenmeyen yanıt: {sonuc}")


def _dogru_mu(deger, varsayilan=True):
    if deger is None or str(deger).strip() == "":
        return varsayilan
    return str(deger).strip().lower() in ("1", "true", "evet", "yes", "on")


def sirala(args):
    meta = json.loads(Path(args.meta).read_text(encoding="utf-8"))
    kayitlar = kayitlari_oku(args.kayit)
    for k in kayitlar:
        if k.get("senaryo") == meta["senaryo"] and k.get("durum") == "planlandi":
            print(f"{meta['senaryo']} zaten planlanmış ({k.get('saat_ist')}); atlanıyor")
            return 0

    ai = _dogru_mu(os.environ.get("AI_ETIKETI"), True)
    kategori = os.environ.get("YOUTUBE_KATEGORI", "").strip() or "15"
    # Daha önce yalnızca bir kanala gidebilmişse (kismi): aynı saate yalnızca eksik kanalı ekle
    onceki = next((k for k in reversed(kayitlar)
                   if k.get("senaryo") == meta["senaryo"] and k.get("durum") == "kismi"
                   and k.get("due_at")), None)
    if onceki:
        due_at = onceki["due_at"]
        yerel = datetime.fromisoformat(due_at.replace("Z", "+00:00")).astimezone(SAAT_DILIMI)
        print(f"Kısmi kayıt bulundu; eksik kanal aynı saate ekleniyor: {yerel:%Y-%m-%d %H:%M}")
    else:
        due_at, yerel = slot_sec(kayitlar)
    print(f"Slot: {yerel:%Y-%m-%d %H:%M} (İstanbul) = {due_at}")

    url_kontrol(args.video_url)
    if args.tiktok_video_url:
        url_kontrol(args.tiktok_video_url)
    org = organizasyon_id()
    kanallar = kanallari_getir(org)

    ortak = {"schedulingType": "automatic", "mode": "customScheduled", "dueAt": due_at,
             "aiAssisted": True, "assets": [{"video": {"url": args.video_url}}]}
    hedefler = {
        "youtube": (os.environ.get("BUFFER_YOUTUBE_KANAL", ""), {
            "text": meta["youtube_aciklama"],
            "metadata": {"youtube": {
                "title": meta["youtube_baslik"][:100], "categoryId": kategori,
                "privacy": "public", "madeForKids": False, "notifySubscribers": True,
                "isAiGenerated": ai}}}),
        "tiktok": (os.environ.get("BUFFER_TIKTOK_KANAL", ""), {
            "text": meta["tiktok_metin"],
            # TikTok'a daha hızlı tempolu sürüm gider (varsa)
            "assets": [{"video": {"url": args.tiktok_video_url or args.video_url}}],
            "metadata": {"tiktok": {"isAiGenerated": ai}}}),
    }
    # Instagram Reels: Buffer'a bir Instagram hesabı bağlıysa aynı (hızlı) video Reel olarak da
    # gider. Bağlı değilse sessizce atlanır, hata sayılmaz.
    ig_ad = os.environ.get("BUFFER_INSTAGRAM_KANAL", "")
    try:
        kanal_sec(kanallar, "instagram", ig_ad)
        hedefler["instagram"] = (ig_ad, {
            "text": meta["tiktok_metin"],
            "assets": [{"video": {"url": args.tiktok_video_url or args.video_url}}],
            "metadata": {"instagram": {"type": "reel", "shouldShareToFeed": True,
                                       "isAiGenerated": ai}}})
    except BufferHatasi:
        print("Instagram kanalı bağlı değil; yalnızca YouTube ve TikTok")

    sonuc, hatalar = {}, []
    if onceki:
        for servis in list(hedefler):
            if "id" in (onceki.get(servis) or {}):
                sonuc[servis] = onceki[servis]          # zaten planlı; tekrar gönderme
                del hedefler[servis]

    # YouTube kendi takviminde: günde 1, her gün 12:30
    yt_saat = None
    if "youtube" in hedefler:
        ana_utc = datetime.fromisoformat(due_at.replace("Z", "+00:00"))
        yt = youtube_slot_sec(kayitlar, ana_utc)
        if yt:
            yt_saat = yt
            ad, ek = hedefler["youtube"]
            hedefler["youtube"] = (ad, {**ek, "dueAt": yt[0]})
        else:
            del hedefler["youtube"]
            sonuc["youtube"] = {"atlandi": "YouTube günlük sınırı (günde 1); elle yüklenebilir"}
            print("YouTube: yakın boş gün yok, bu video YouTube'a gönderilmiyor (atlandı)")

    for servis, (ad, ek) in hedefler.items():
        try:
            kanal = kanal_sec(kanallar, servis, ad)
            post_id = gonderi_olustur({**ortak, **ek, "channelId": kanal["id"]})
            sonuc[servis] = {"id": post_id, "kanal": kanal.get("name")}
            if servis == "youtube" and yt_saat:
                sonuc[servis].update(due_at=yt_saat[0], saat_ist=f"{yt_saat[1]:%Y-%m-%d %H:%M}")
            print(f"✓ {servis}: {kanal.get('name')} -> {post_id}")
        except BufferHatasi as e:
            sonuc[servis] = {"hata": str(e)}
            hatalar.append(f"{servis}: {e}")
            print(f"✗ {servis}: {e}", file=sys.stderr)

    basarili = sum(1 for v in sonuc.values() if "id" in v)
    durum = "planlandi" if not hatalar else ("kismi" if basarili else "hata")
    kayit_ekle(args.kayit, {
        "zaman": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "senaryo": meta["senaryo"], "seri_no": meta.get("seri_no"), "konu": meta.get("konu"),
        "release": args.release_url, "video_url": args.video_url, "tiktok_video_url": args.tiktok_video_url or None,
        "due_at": due_at if durum != "hata" else None, "saat_ist": f"{yerel:%Y-%m-%d %H:%M}",
        "durum": durum, **sonuc,
    })

    md = [f"### Buffer: {'✅ planlandı' if not hatalar else '⚠️ sorun var'}", "",
          f"**{meta.get('release_adi')}** → {yerel:%d.%m.%Y %H:%M} (İstanbul)", ""]
    for servis, s in sonuc.items():
        if "id" in s:
            ek = f" ({s['saat_ist'][8:10]}.{s['saat_ist'][5:7]} {s['saat_ist'][11:]})" if s.get("saat_ist") else ""
            md.append(f"- {servis}: ✅ {s.get('kanal')}{ek}")
        elif "atlandi" in s:
            md.append(f"- {servis}: ⏭️ atlandı ({s['atlandi']})")
        else:
            md.append(f"- {servis}: ❌ {s['hata']}")
    md += ["", f"📌 Sabit yorum: {meta.get('sabit_yorum', '')}"]
    Path(args.rapor).write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return 0 if not hatalar else 2


def sil_komutu(args):
    """Planlı Buffer gönderilerini siler (uygulamada silinemeyenler için)."""
    hata = 0
    for pid in [x.strip() for x in args.id.split(",") if x.strip()]:
        try:
            veri = gql("""mutation S($input: DeletePostInput!) {
              deletePost(input: $input) { __typename ... on MutationError { message } }
            }""", {"input": {"id": pid}})
            print(f"✓ {pid}: {veri.get('deletePost')}")
        except BufferHatasi as e:
            hata = 2
            print(f"✗ {pid}: {e}", file=sys.stderr)
    if hata:
        # Şema farklıysa mevcut mutation adlarını göster
        try:
            sema = gql('query { __schema { mutationType { fields { name args { name type { name kind ofType { name } } } } } } }')
            for f in sema["__schema"]["mutationType"]["fields"]:
                if "post" in f["name"].lower() or "delete" in f["name"].lower():
                    print("mutation:", f["name"], [(a["name"], a["type"].get("name") or (a["type"].get("ofType") or {}).get("name")) for a in f["args"]])
        except Exception as e:  # noqa: BLE001
            print(f"şema okunamadı: {e}", file=sys.stderr)
    return hata


def youtube_duzelt_plani(kayitlar, simdi=None):
    """Planlı YouTube gönderilerinden günde-1 kuralını bozanları bulur.

    Kural: YouTube gönderisi yalnızca YOUTUBE_SAATLER saatinde olur ve kayan 24 saatte YOUTUBE_LIMIT'i
    aşmaz. Son 24 saatte saati geçmiş gönderiler gitmiş sayılır (temkinli). Gelecektekiler saat
    sırasıyla tek tek denenir; uymayan silinecekler listesine girer.
    Dönüş: (kalanlar, silinecekler) — her öğe (utc, kayit).
    """
    simdi = simdi or datetime.now(timezone.utc)
    izinli = {(s, d) for s, d in YOUTUBE_SAATLER}
    gecmis, gelecek = [], []
    for k in son_kayitlar(kayitlar):
        t = youtube_zamani(k)
        if not t:
            continue
        if t <= simdi:
            if simdi - t < PENCERE:
                gecmis.append(t)
        else:
            gelecek.append((t, k))
    gelecek.sort(key=lambda x: x[0])
    tutulan, kalanlar, silinecekler = list(gecmis), [], []
    for t, k in gelecek:
        yerel = t.astimezone(SAAT_DILIMI)
        if (yerel.hour, yerel.minute) in izinli and limit_uygun(tutulan, t, limit=YOUTUBE_LIMIT):
            tutulan.append(t)
            kalanlar.append((t, k))
        else:
            silinecekler.append((t, k))
    return kalanlar, silinecekler


def youtube_duzelt_komutu(args):
    """Günde-1 YouTube kuralını bozan planlı YouTube gönderilerini Buffer'dan siler.

    Video TikTok'ta planlandığı gibi kalır; yalnızca YouTube kopyası kalkar. --uygula olmadan
    yalnızca ne yapılacağını gösterir.
    """
    kayitlar = kayitlari_oku(args.kayit)
    kalanlar, silinecekler = youtube_duzelt_plani(kayitlar)
    md = ["### YouTube takvim kontrolü (günde 1, 12:30)", ""]
    for t, k in kalanlar:
        md.append(f"- ✅ #{k.get('seri_no')} {t.astimezone(SAAT_DILIMI):%d.%m %H:%M} kalıyor")
    if not silinecekler:
        md.append("")
        md.append("Sorun yok; günde 1 YouTube kuralını bozan planlı gönderi yok.")
    hata = 0
    for t, k in silinecekler:
        yt = k["youtube"]
        satir = f"#{k.get('seri_no')} {t.astimezone(SAAT_DILIMI):%d.%m %H:%M}"
        if not args.uygula:
            md.append(f"- 🗑️ {satir} silinecek (deneme modu)")
            continue
        try:
            veri = gql("""mutation S($input: DeletePostInput!) {
              deletePost(input: $input) { __typename ... on MutationError { message } }
            }""", {"input": {"id": yt["id"]}})
            sonuc = veri.get("deletePost") or {}
            if sonuc.get("message"):
                raise BufferHatasi(sonuc["message"])
        except BufferHatasi as e:
            # Gönderi zaten yoksa (silinmiş/başarısız) yine de kayıttan düş
            if "not found" not in str(e).lower():
                hata = 2
                md.append(f"- ❌ {satir} silinemedi: {e}")
                continue
        yeni = {key: v for key, v in k.items() if key != "youtube"}
        yeni.update(zaman=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    youtube={"atlandi": "YouTube günde 1 kuralı; YouTube gönderisi silindi, "
                                        "istenirse elle yüklenir", "silinen_id": yt["id"]})
        if yeni.get("durum") == "kismi" and not any(
                "hata" in (yeni.get(s) or {}) for s in ("tiktok", "instagram")):
            yeni["durum"] = "planlandi"
        kayit_ekle(args.kayit, yeni)
        md.append(f"- 🗑️ {satir} YouTube gönderisi silindi (TikTok aynen duruyor)")
    Path(args.rapor).write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    return hata


def kanallar_komutu(_args):
    org = organizasyon_id()
    print(f"Organizasyon: {org}")
    for k in kanallari_getir(org):
        durum = "bağlantı kopuk" if k.get("isDisconnected") else ("kilitli" if k.get("isLocked") else "aktif")
        print(f"- {k.get('service')}: {k.get('name')} ({durum})")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    s = alt.add_parser("sirala")
    s.add_argument("--meta", default="cikti/meta.json")
    s.add_argument("--video-url", required=True)
    s.add_argument("--tiktok-video-url", default="",
                   help="TikTok'a gidecek (hızlı) sürüm; boşsa --video-url kullanılır")
    s.add_argument("--release-url", default="")
    s.add_argument("--kayit", default="yayinlar/kayit.jsonl")
    s.add_argument("--rapor", default="cikti/buffer.md")
    alt.add_parser("kanallar")
    sl = alt.add_parser("sil")
    sl.add_argument("--id", required=True, help="Buffer gönderi id'leri, virgülle")
    yd = alt.add_parser("youtube-duzelt", help="günde-1 YouTube kuralını bozan planlı gönderileri sil")
    yd.add_argument("--kayit", default="yayinlar/kayit.jsonl")
    yd.add_argument("--rapor", default="cikti/youtube-duzelt.md")
    yd.add_argument("--uygula", action="store_true", help="olmadan yalnızca deneme (silmez)")
    args = ap.parse_args()
    if args.komut == "youtube-duzelt":
        Path(args.rapor).parent.mkdir(parents=True, exist_ok=True)
        try:
            return youtube_duzelt_komutu(args)
        except BufferHatasi as e:
            print(f"HATA: {e}", file=sys.stderr)
            return 2
    if args.komut == "sil":
        try:
            return sil_komutu(args)
        except BufferHatasi as e:
            print(f"HATA: {e}", file=sys.stderr)
            return 2
    try:
        return sirala(args) if args.komut == "sirala" else kanallar_komutu(args)
    except BufferHatasi as e:
        print(f"HATA: {e}", file=sys.stderr)
        if args.komut == "sirala":
            Path(args.rapor).write_text(f"### Buffer: ❌ gönderilemedi\n\n{e}\n", encoding="utf-8")
        return 2


if __name__ == "__main__":
    sys.exit(main())
