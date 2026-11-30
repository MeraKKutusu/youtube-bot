#!/usr/bin/env python3
"""Senaryo JSON dosyasından 1080x1920 Shorts/TikTok videosu üretir:
Türkçe seslendirme, İngilizce (ya da Türkçe) altyazı, mood'a göre müzik ve efektler.

Adımlar:
  1. edge-tts ile Türkçe seslendirme (Ahmet varsayılan, Emel) + kelime zamanlamaları
  2. Her bölüm için görüntü, bu sırayla denenir:
       a. Pixabay video (dikey olanlar önce), yoksa Pixabay dikey fotoğraf
       b. Pexels video/fotoğraf (isteğe bağlı; yalnızca anahtar varsa)
       c. Hiçbiri olmazsa ffmpeg ile renkli, hareketli arka plan
     Sahne geçişleri cümle sonlarında; ilk sahnede hafif yakınlaşma (zoom).
  3. Altyazı: her Türkçe cümle seslendirilirken seçilen dildeki karşılığı (en/tr)
     alt üçte birde, büyük kalın beyaz yazı + siyah kenarlık. Kanca yazısı
     (3-5 kelime) ilk iki cümle boyunca ekranın üstünde; ilk cümle boyunca ortada
     tek kelimelik dev vurgu ("DEV!") ve isteğe bağlı sarı ok (ilk kare durdurucu).
  4. Ses: scripts/ses.py (müzik, ducking, efektler, -14 LUFS)
  5. Çıktılar: video.mp4, youtube.txt, tiktok.txt, meta.json, altyazi.ass

API anahtarları yalnızca ortam değişkenlerinden okunur (PIXABAY_API_KEY,
PEXELS_API_KEY); GitHub Actions'ta Secret'lardan gelir. Kodda ya da repoda
tutulmaz ve loglara yazılmaz.

Kullanım:
  python scripts/uret.py --senaryo ornek --ses Ahmet --altyazi-dili tr \
      --cikti cikti --calisma calisma
"""
import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from senaryo_kontrol import kontrol as senaryo_denetle, YASAK_HASHTAGLER  # noqa: E402
from ses import ses_tasarimi, muzik_sec, SesHatasi  # noqa: E402

GENISLIK, YUKSEKLIK, FPS = 1080, 1920, 30
SERI_ADI = "Merak Kutusu: Vahşi Gerçekler"
SERI_KISA = "Vahşi Gerçekler"
ALTYAZI_DILLERI = ("en", "tr")
SURE_HEDEF = (24.0, 34.0)   # seslendirme hedefi (kalite kontrolü 24-45 sn video ister)
TIKTOK_EN_FAZLA_HASHTAG = 5
GORUNTU_SATIRI = {"en": "Footage", "tr": "Görüntüler"}
MUZIK_SATIRI = {"en": "Music", "tr": "Müzik"}

# Kanca yazısı (ekranın üstü): Shorts/TikTok'un üstteki arama/kamera ikonlarının altında
KANCA_FONT_BOYUTU = 104
KANCA_UST_BOSLUK = 300
KANCA_EN_AZ, KANCA_EN_COK = 2.5, 5.5   # ekranda kalma süresi (sn): ilk 2 cümle boyunca
# Kalıcı başlık (29 Kasım 2026): YouTube Shorts kapak karesini videonun ortasından seçiyor;
# kanalda kapaklarda yarım altyazı cümlesi görünüyordu ("2023'te bir araştırmacı").
# Büyük kanca söndükten sonra aynı yazı küçük olarak sonuna kadar üstte kalır; böylece
# hangi kare kapak olursa olsun merak uyandıran başlık görünür. KALICI_BASLIK=0 kapatır.
KALICI_BASLIK = os.environ.get("KALICI_BASLIK", "1").strip().lower() not in ("0", "false", "hayir", "hayır")
BASLIK_FONT_BOYUTU = 70
# İlk kare "durdurucu" (rakip analizi, 28 Kasım 2026): en çok izlenen hayvan Shorts'larının
# (ör. @eunoversal, 25 videoda 101 B abone) ilk karesinde tek kelimelik dev bir sıfat
# ("DEV!", "ÜRKÜTÜCÜ!") ve hayvanı gösteren sarı bir ok var. Shorts/TikTok ilk 2 saniyede
# kaydırılıp kaydırılmamaya göre dağıtım yapıyor; bu ikisi o 2 saniye için.
VURGU_FONT_BOYUTU = 190
VURGU_GENISLIK = 960        # vurgu kelimesi bundan genişse font küçültülür
VURGU_ALT_KENAR = 1190      # yazının alt kenarı (y); altyazı alanının (y<=1440) üstünde
VURGU_EN_AZ, VURGU_EN_COK = 1.4, 2.6   # ekranda kalma süresi (sn): ilk cümle boyunca
# Sarı ok: belirtilen köşeden ekranın ortasına (dikey kırpılmış stok görüntüde hayvanın
# çoğunlukla durduğu yer) doğru bakar; ucu hayvanın üstüne binmesin diye merkezden önce biter.
OK_YONLERI = {"sol-ust": (110, 640), "sag-ust": (970, 640),
              "sol-alt": (110, 1230), "sag-alt": (970, 1230)}
OK_HEDEF = (540, 900)
OK_UZUNLUK = 330
# Kanal logosu (assets/logo.png): sol üstte küçük, yarı saydam filigran. Kanca yazısının
# (y=300) üstünde, TikTok/Shorts'un en üstteki ikon satırının altında kalır. Videolar başka
# hesaplarda paylaşıldığında da kanal tanınır.
LOGO_DOSYASI = Path(__file__).resolve().parent.parent / "assets" / "logo.png"
LOGO_BOYUT, LOGO_X, LOGO_Y, LOGO_SAYDAMLIK = 100, 40, 185, 0.85
GIRIS_ZOOM = 0.08                       # ilk sahnede %8 yakınlaşma
# İlk cümle bitince aynı sahnede ani yakınlaştırma (jump cut): TikTok verisinde izleyicilerin
# çoğu 0:02'de, görüntü ve ses durağanken kaydırıyordu.
GIRIS_KESME_ZOOM = 0.22
# TikTok sürümü: aynı video %12 hızlı (ses perdesi korunur). TikTok ilk testte izlenme
# oranına bakıyor; belgesel temposu YouTube'da iyi, TikTok'ta yavaş kalıyor.
TIKTOK_HIZ = 1.12
# Türkçe seslendirenler: Ahmet (erkek, varsayılan) ve Emel (kadın)
SESLER = {"Ahmet": "tr-TR-AhmetNeural", "Emel": "tr-TR-EmelNeural"}
VARSAYILAN_SES = "Ahmet"
# Belgesel anlatıcısı: biraz yavaş ve daha pes; cümle aralarında duraklama
ANLATICI_HIZ = "-3%"
ANLATICI_TON = "-6Hz"
DURAKLAMA = {"kanca": 0.2, "soru": 0.6, "sahne": 0.45, "cumle": 0.3}   # saniye
TTS_ORNEKLEME = 24000

# Altyazı ayarları
FONT_DIZINI = "/usr/share/fonts/truetype/dejavu"
FONT_ADI = "DejaVu Sans"
FONT_DOSYASI = f"{FONT_DIZINI}/DejaVuSans-Bold.ttf"
FONT_BOYUTU = 84
KENARLIK = 7               # siyah kenarlık kalınlığı (piksel)
YAN_BOSLUK = 150           # kanca yazısının yan boşluğu
# Altyazı kutusu: soldan %8; sağda Shorts/TikTok'un beğen/yorum butonları
# bulunduğu için biraz daha fazla boşluk.
ALTYAZI_SOL = round(GENISLIK * 0.08)    # 86 px
ALTYAZI_SAG = 140
ALTYAZI_GENISLIK = GENISLIK - ALTYAZI_SOL - ALTYAZI_SAG
ALTYAZI_EN_FAZLA_SATIR = 2
# Altyazının alt kenarı yüksekliğin %75'inde (y=1440) sabit durur: TikTok alttan
# 480 px'i açıklama/kullanıcı adı için kullanır. İki satıra taşarsa yukarı doğru
# büyür; böylece Shorts/TikTok'un alttaki başlık alanına inmez.
ALTYAZI_ALT_KENAR = round(YUKSEKLIK * 0.75)  # 1440
ALT_BOSLUK = YUKSEKLIK - ALTYAZI_ALT_KENAR  # ASS MarginV (alttan uzaklık)
# libass yazı boyutunu satır yüksekliğine göre ölçekler (DejaVu: 2384/2048 em)
ASS_OLCEK = 2048 / 2384

PIXABAY_VIDEO = "https://pixabay.com/api/videos/"
PIXABAY_FOTO = "https://pixabay.com/api/"
PEXELS_VIDEO = "https://api.pexels.com/v1/videos/search"
PEXELS_FOTO = "https://api.pexels.com/v1/search"
EN_BUYUK_VIDEO = 80 * 1024 * 1024   # bundan büyük video dosyalarını indirme

# Görüntü bulunamazsa kullanılacak hareketli arka plan renkleri
RENK_PALETLERI = [
    ("0x1e3a8a", "0x7c3aed", "0x06b6d4"),
    ("0x0f766e", "0x22c55e", "0xfacc15"),
    ("0x9d174d", "0xf97316", "0xfde047"),
    ("0x312e81", "0xdb2777", "0xf472b6"),
    ("0x14532d", "0x0ea5e9", "0x6366f1"),
    ("0x7f1d1d", "0xea580c", "0xa855f7"),
]


class KomutHatasi(RuntimeError):
    pass


def hata(mesaj):
    print(f"HATA: {mesaj}", file=sys.stderr)
    sys.exit(1)


def uyari(mesaj):
    # GitHub Actions bu biçimi sarı uyarı olarak gösterir
    print(f"::warning::{mesaj}")


def calistir(komut):
    sonuc = subprocess.run(komut, capture_output=True, text=True)
    if sonuc.returncode != 0:
        print(sonuc.stderr[-3000:], file=sys.stderr)
        raise KomutHatasi(f"komut başarısız oldu: {komut[0]}")
    return sonuc.stdout


# ---------------------------------------------------------------- senaryo

def senaryo_yolu_bul(girdi, klasor="senaryolar"):
    """'ornek', 'Ornek', 'ORNEK.JSON', 'senaryolar/ornek.json' gibi girdileri
    gerçek dosya yoluna çevirir. Önce birebir eşleşme, sonra harf duyarsız arar."""
    girdi = str(girdi).strip()
    if Path(girdi).is_file():
        return Path(girdi)
    ad = re.sub(r"\.json$", "", Path(girdi).name, flags=re.IGNORECASE)
    tam = Path(klasor) / f"{ad}.json"
    if tam.is_file():
        return tam
    for dosya in sorted(Path(klasor).glob("*")):
        if dosya.is_file() and dosya.suffix.lower() == ".json" and dosya.stem.lower() == ad.lower():
            return dosya
    hata(f"senaryo bulunamadı: {girdi} ({klasor}/ klasöründe {ad}.json yok)")


def senaryo_oku(yol):
    yol = senaryo_yolu_bul(yol)
    try:
        veri = json.loads(Path(yol).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        hata(f"senaryo okunamadı ({yol}): {e}")
    veri["_dosya"] = str(yol)
    veri["_ad"] = Path(yol).stem
    yeni = "yayin" in veri or "mood" in veri
    if not yeni:
        for alan in ("baslik", "aciklama", "etiketler"):
            if alan not in veri:
                hata(f"senaryoda '{alan}' alanı eksik")
    if "bolumler" not in veri:
        hata("senaryoda 'bolumler' alanı eksik")
    hatalar, uyarilar = senaryo_denetle(veri, str(yol))
    for u in uyarilar:
        uyari(f"Senaryo: {u}")
    for h in hatalar:
        # Kurallara uymayan ama üretilebilir senaryo videoyu durdurmaz;
        # asıl ölçüt kalite kontrolündeki gerçek süredir.
        uyari(f"Senaryo kuralı: {h}")
    if not veri["bolumler"]:
        hata("senaryoda hiç bölüm yok")
    for i, b in enumerate(veri["bolumler"], 1):
        if not str(b.get("arama", "")).strip():
            hata(f"{i}. bölümde 'arama' boş")
        if "cumleler" in b:
            if not isinstance(b["cumleler"], list) or not b["cumleler"]:
                hata(f"{i}. bölümde 'cumleler' boş bir liste olamaz")
            for j, c in enumerate(b["cumleler"], 1):
                if not isinstance(c, dict) or not str(c.get("tr", "")).strip():
                    hata(f"{i}. bölümün {j}. cümlesinde 'tr' (Türkçe metin) boş")
                if not str(c.get("en", "")).strip():
                    hata(f"{i}. bölümün {j}. cümlesinde 'en' (İngilizce çeviri) boş")
        elif str(b.get("metin", "")).strip():
            # Eski biçim: çevirisiz tek metin
            b["cumleler"] = [{"tr": b["metin"], "en": ""}]
        else:
            hata(f"{i}. bölümde 'cumleler' (ya da eski biçimde 'metin') yok")
    return veri


def buyuk_harf(yazi, dil):
    if dil == "tr":
        yazi = yazi.replace("i", "İ").replace("ı", "I")
    return yazi.upper()


def yayin_bilgisi(veri, dil):
    """Seçilen dildeki başlık/açıklama/hashtag/sabit yorum/kanca yazısını döndürür."""
    def secim(alan):
        deger = veri.get(alan)
        if isinstance(deger, dict):
            return str(deger.get(dil) or deger.get("en") or deger.get("tr") or "").strip()
        return str(deger or "").strip()

    yayin = (veri.get("yayin") or {}).get(dil) or {}
    if yayin:
        baslik = str(yayin.get("baslik", "")).strip()
        aciklama = str(yayin.get("aciklama", "")).strip()
        hashtagler = [str(h).strip() for h in yayin.get("hashtagler", []) if str(h).strip()]
        etiketler = [str(e).strip() for e in yayin.get("etiketler", []) if str(e).strip()]
    else:  # eski biçim
        baslik = str(veri.get("baslik", "")).strip()
        aciklama = str(veri.get("aciklama", "")).strip()
        hashtagler = re.findall(r"#[^\s#]+", aciklama)
        aciklama = re.sub(r"\s*#[^\s#]+", "", aciklama).strip()
        etiketler = veri.get("etiketler", [])
        if isinstance(etiketler, str):
            etiketler = [e.strip() for e in etiketler.split(",")]
    hashtagler = [h if h.startswith("#") else f"#{h}" for h in hashtagler]
    if not etiketler:
        etiketler = [h.lstrip("#") for h in hashtagler if h.lower() != "#shorts"]
    return {
        "baslik": baslik,
        "aciklama": aciklama,
        "hashtagler": list(dict.fromkeys(hashtagler)),
        "etiketler": etiketler,
        "sabit_yorum": secim("sabit_yorum"),
        "kanca_yazisi": secim("kanca_yazisi"),
        "vurgu": secim("vurgu"),
    }


def _tek_satir(yazi):
    return " ".join(str(yazi).split())


def tam_metin_ve_konumlar(bolumler, dil="en"):
    """Türkçe cümleleri tek metinde birleştirir.

    Döndürür: (metin, bölüm_başlangıç_konumları, cümleler)
    cümleler: her biri {"bas", "son", "bolum", "alt"}; bas/son cümlenin metindeki
    konumu, alt ekranda gösterilecek altyazı (seçilen dilde; yoksa Türkçe).
    """
    parcalar, bolum_konumlari, cumleler, konum = [], [], [], 0
    for bi, b in enumerate(bolumler):
        bolum_konumlari.append(konum)
        for c in b["cumleler"]:
            tr = _tek_satir(c["tr"])
            alt = _tek_satir(c.get(dil, "")) or tr
            cumleler.append({"bas": konum, "son": konum + len(tr), "bolum": bi,
                             "alt": alt, "ceviri_var": bool(_tek_satir(c.get(dil, "")))})
            parcalar.append(tr)
            konum += len(tr) + 1
    return " ".join(parcalar), bolum_konumlari, cumleler


# ---------------------------------------------------------------- seslendirme

async def _seslendir(metin, ses, mp3_yolu, hiz, ton):
    import edge_tts

    try:
        iletisim = edge_tts.Communicate(metin, ses, rate=hiz, pitch=ton, boundary="WordBoundary")
    except TypeError:  # eski sürümler kelime sınırlarını zaten varsayılan verir
        iletisim = edge_tts.Communicate(metin, ses, rate=hiz, pitch=ton)
    sinirlar = []
    with open(mp3_yolu, "wb") as f:
        async for parca in iletisim.stream():
            if parca["type"] == "audio":
                f.write(parca["data"])
            elif parca["type"] in ("WordBoundary", "SentenceBoundary"):
                sinirlar.append((parca["type"], parca["offset"] / 1e7,
                                 parca["duration"] / 1e7, parca["text"]))
    return sinirlar


def _cumle_seslendir(metin, ses, mp3_yolu, hiz, ton):
    for deneme in range(1, 4):
        try:
            sinirlar = asyncio.run(_seslendir(metin, ses, mp3_yolu, hiz, ton))
            if sinirlar and Path(mp3_yolu).stat().st_size > 0:
                return sinirlar
            print(f"Seslendirme boş döndü (deneme {deneme})", file=sys.stderr)
        except Exception as e:  # ağ hataları vb.
            print(f"Seslendirme hatası (deneme {deneme}): {e}", file=sys.stderr)
        time.sleep(5 * deneme)
    hata("edge-tts seslendirmesi 3 denemede de başarısız oldu; workflow'u yeniden çalıştırın")


def duraklama_suresi(bolumler, bi, ci):
    """Bölüm bi'deki ci. cümleden sonra eklenecek sessizlik (sn)."""
    son_bolum = bi == len(bolumler) - 1
    son_cumle = ci == len(bolumler[bi]["cumleler"]) - 1
    if son_bolum and son_cumle:
        return 0.0
    metin = str(bolumler[bi]["cumleler"][ci]["tr"]).strip()
    if bi == 0 and ci == 0:
        return DURAKLAMA["kanca"]
    if metin.endswith("?"):
        return DURAKLAMA["soru"]
    if son_cumle:
        return DURAKLAMA["sahne"]
    return DURAKLAMA["cumle"]


def seslendir(bolumler, ses, wav_yolu, calisma, hiz=ANLATICI_HIZ, ton=ANLATICI_TON):
    """Cümleleri ayrı ayrı belgesel tonunda seslendirir, aralarına duraklama koyup
    tek wav'da birleştirir. (tür, başlangıç_sn, süre_sn, yazı) listesi döndürür."""
    import wave

    klasor = Path(calisma) / "tts"
    klasor.mkdir(parents=True, exist_ok=True)
    tum_sinirlar, kareler, t = [], [], 0.0
    sira = 0
    for bi, b in enumerate(bolumler):
        for ci, c in enumerate(b["cumleler"]):
            metin = _tek_satir(c["tr"])
            mp3 = klasor / f"c{sira:02d}.mp3"
            wav = klasor / f"c{sira:02d}.wav"
            sira += 1
            sinirlar = _cumle_seslendir(metin, ses, mp3, hiz, ton)
            calistir(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3),
                      "-ac", "1", "-ar", str(TTS_ORNEKLEME), "-c:a", "pcm_s16le", str(wav)])
            with wave.open(str(wav), "rb") as w:
                veri = w.readframes(w.getnframes())
            # Sondaki boşluğu kırp: son kelime biter bitmez (küçük bir payla) kes
            son = max(bas + sure for _, bas, sure, _ in sinirlar) + 0.08
            veri = veri[:min(len(veri), int(son * TTS_ORNEKLEME) * 2)]
            for tur, bas, sure, yazi in sinirlar:
                tum_sinirlar.append((tur, t + bas, sure, yazi))
            dur = duraklama_suresi(bolumler, bi, ci)
            kareler.append(veri + b"\x00\x00" * int(dur * TTS_ORNEKLEME))
            t += len(veri) / 2 / TTS_ORNEKLEME + dur
    with wave.open(str(wav_yolu), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TTS_ORNEKLEME)
        w.writeframes(b"".join(kareler))
    return tum_sinirlar


def kelimeleri_cikar(metin, sinirlar):
    """Her kelime için [başlangıç_sn, bitiş_sn, metindeki_konum] listesi."""
    kelimeler, imlec = [], 0
    for tur, bas, sure, yazi in sinirlar:
        yazi = yazi.strip()
        if not yazi:
            continue
        konum = metin.find(yazi, imlec)
        if konum < 0:
            continue
        if tur == "WordBoundary":
            kelimeler.append([bas, bas + sure, konum])
        else:
            # Yalnızca cümle zamanları geldiyse süreyi harf sayısına göre dağıt
            parcalar = [(m.start(), m.end()) for m in re.finditer(r"\S+", yazi)]
            toplam = sum(e - s for s, e in parcalar) or 1
            t = bas
            for s, e in parcalar:
                d = sure * (e - s) / toplam
                kelimeler.append([t, t + d, konum + s])
                t += d
        imlec = konum + len(yazi)
    if not kelimeler:
        hata("seslendirmeden kelime zamanlamaları alınamadı")
    return kelimeler


# ---------------------------------------------------------------- altyazı

def _ass_zaman(sn):
    sn = max(0.0, sn)
    s = int(sn // 3600)
    d = int(sn % 3600 // 60)
    return f"{s}:{d:02d}:{sn % 60:05.2f}"


def _ass_kacis(yazi):
    return yazi.replace("\\", "").replace("{", "(").replace("}", ")")


def _ass_basligi():
    # Alignment 2 = alt orta (MarginV alttan uzaklık). Bold -1 = kalın.
    # BorderStyle 1 + Outline = kenarlık.
    return f"""[Script Info]
ScriptType: v4.00+
PlayResX: {GENISLIK}
PlayResY: {YUKSEKLIK}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Ana,{FONT_ADI},{FONT_BOYUTU},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{KENARLIK},2,2,{ALTYAZI_SOL},{ALTYAZI_SAG},{ALT_BOSLUK},1
Style: Vurgu,{FONT_ADI},{VURGU_FONT_BOYUTU},&H00FFFFFF,&H00FFFFFF,&H00000000,&H99000000,-1,0,0,0,100,100,0,0,1,{KENARLIK + 6},5,2,40,40,{YUKSEKLIK - VURGU_ALT_KENAR},1
Style: Ok,{FONT_ADI},20,&H0000E5FF,&H0000E5FF,&H00000000,&H99000000,0,0,0,0,100,100,0,0,1,9,4,7,0,0,0,1
Style: Kanca,{FONT_ADI},{KANCA_FONT_BOYUTU},&H0000E5FF,&H0000E5FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{KENARLIK + 2},3,8,{YAN_BOSLUK - 40},{YAN_BOSLUK - 40},{KANCA_UST_BOSLUK},1
Style: Baslik,{FONT_ADI},{BASLIK_FONT_BOYUTU},&H0000E5FF,&H0000E5FF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,{KENARLIK},2,8,{YAN_BOSLUK - 40},{YAN_BOSLUK - 40},{KANCA_UST_BOSLUK},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def _dialog(bas, bit, yazi, stil="Ana", efekt=""):
    """yazi bir metin ya da satır listesi olabilir (satırlar \\N ile ayrılır)."""
    if isinstance(yazi, (list, tuple)):
        metin = "\\N".join(_ass_kacis(s) for s in yazi)
    else:
        metin = _ass_kacis(yazi)
    return f"Dialogue: 0,{_ass_zaman(bas)},{_ass_zaman(bit)},{stil},,0,0,0,,{efekt}{metin}"


def kanca_satiri(yazi, bit):
    """Ekranın üstündeki kanca yazısı: küçükten büyüyerek gelir, sonunda söner."""
    efekt = r"{\fscx70\fscy70\t(0,180,\fscx108\fscy108)\t(180,300,\fscx100\fscy100)\fad(0,250)}"
    return _dialog(0.0, bit, yazi, "Kanca", efekt)


def baslik_satiri(yazi, bas, bit):
    """Kanca söndükten sonra üstte kalan küçük başlık (YouTube kapak karesi için)."""
    return _dialog(bas, bit, yazi, "Baslik", r"{\fad(200,0)}")


def vurgu_satiri(yazi, bit):
    """Ekranın ortasının altında tek kelimelik dev vurgu: büyükten çarparak oturur, sonunda söner."""
    boyut = VURGU_FONT_BOYUTU
    try:
        from PIL import ImageFont
        font = ImageFont.truetype(FONT_DOSYASI, max(1, round(boyut * ASS_OLCEK)))
        genislik = font.getlength(yazi) + 2 * (KENARLIK + 6)
        if genislik > VURGU_GENISLIK:
            boyut = max(90, int(boyut * VURGU_GENISLIK / genislik))
    except Exception:
        boyut = min(boyut, int(VURGU_FONT_BOYUTU * 8 / max(8, len(yazi))))
    efekt = (rf"{{\fs{boyut}\frz3\fscx135\fscy135\t(0,150,\fscx94\fscy94)"
             rf"\t(150,260,\fscx100\fscy100)\fad(0,220)}}")
    return _dialog(0.0, bit, yazi, "Vurgu", efekt)


def ok_satiri(yon, bit):
    """Belirtilen köşeden ekranın ortasına bakan sarı ok (ASS vektör çizimi)."""
    import math
    bas_x, bas_y = OK_YONLERI[yon]
    aci = math.atan2(OK_HEDEF[1] - bas_y, OK_HEDEF[0] - bas_x)
    cos_, sin_ = math.cos(aci), math.sin(aci)
    # +x yönüne bakan ok; kuyruk x=-L, uç (0,0)
    L = OK_UZUNLUK
    yerel = [(0, 0), (-125, -100), (-125, -44), (-L, -44), (-L, 44), (-125, 44), (-125, 100)]
    uc = (bas_x + L * cos_, bas_y + L * sin_)
    noktalar = [(uc[0] + x * cos_ - y * sin_, uc[1] + x * sin_ + y * cos_) for x, y in yerel]
    min_x = min(x for x, _ in noktalar)
    min_y = min(y for _, y in noktalar)
    goreli = [(round(x - min_x), round(y - min_y)) for x, y in noktalar]
    cizim = f"m {goreli[0][0]} {goreli[0][1]} l " + " ".join(f"{x} {y}" for x, y in goreli[1:])
    # Ok kendi yönünde 45 px geriden gelip yerine oturur (hafif "vuruş")
    gx, gy = round(min_x - 45 * cos_), round(min_y - 45 * sin_)
    efekt = rf"{{\an7\move({gx},{gy},{round(min_x)},{round(min_y)},0,180)\fad(80,220)\p1}}"
    return f"Dialogue: 1,{_ass_zaman(0.0)},{_ass_zaman(bit)},Ok,,0,0,0,,{efekt}{cizim}{{\\p0}}"


_FONT = None


def yazi_genisligi(yazi):
    """Altyazı satırının videodaki yaklaşık genişliği (piksel, kenarlık dahil)."""
    global _FONT
    if _FONT is None:
        try:
            from PIL import ImageFont
            _FONT = ImageFont.truetype(FONT_DOSYASI, max(1, round(FONT_BOYUTU * ASS_OLCEK)))
        except Exception:  # Pillow ya da yazı tipi yoksa kaba tahmin
            _FONT = False
    if _FONT:
        return _FONT.getlength(yazi) + 2 * KENARLIK
    return len(yazi) * FONT_BOYUTU * 0.53 + 2 * KENARLIK


def _sigar(kelimeler):
    return yazi_genisligi(" ".join(kelimeler)) <= ALTYAZI_GENISLIK


def _dengeli_bol(kelimeler):
    """Kelimeleri en fazla 2 satıra, satırlar olabildiğince eşit olacak şekilde böler.
    Sığmazsa None döndürür."""
    if _sigar(kelimeler):
        return [" ".join(kelimeler)]
    en_iyi = None
    for i in range(1, len(kelimeler)):
        ust, alt = kelimeler[:i], kelimeler[i:]
        if _sigar(ust) and _sigar(alt):
            fark = max(yazi_genisligi(" ".join(ust)), yazi_genisligi(" ".join(alt)))
            if en_iyi is None or fark < en_iyi[0]:
                en_iyi = (fark, [" ".join(ust), " ".join(alt)])
    return en_iyi[1] if en_iyi else None


def _acgozlu_parcala(kelimeler):
    parcalar = []
    while kelimeler:
        n = 1
        while n < len(kelimeler) and _dengeli_bol(kelimeler[:n + 1]):
            n += 1
        parcalar.append(kelimeler[:n])
        kelimeler = kelimeler[n:]
    return parcalar


def _dengeli_parcala(kelimeler, k):
    """Kelimeleri k parçaya, parça uzunlukları birbirine yakın olacak şekilde böler.
    Noktalamadan (virgül vb.) sonra kesmeyi tercih eder."""
    toplam = len(" ".join(kelimeler))
    hedef = toplam / k
    parcalar, mevcut = [], []
    for i, kel in enumerate(kelimeler):
        mevcut.append(kel)
        kalan_parca = k - len(parcalar) - 1
        uzunluk = len(" ".join(mevcut))
        kalan_kelime = len(kelimeler) - i - 1
        if kalan_parca <= 0 or kalan_kelime < kalan_parca:
            continue
        noktalama = kel[-1:] in ",;:" and uzunluk >= hedef * 0.6
        sonraki = len(" ".join(mevcut + [kelimeler[i + 1]]))
        if noktalama or (uzunluk >= hedef * 0.85 and sonraki > hedef * 1.1) or uzunluk >= hedef * 1.15:
            parcalar.append(mevcut)
            mevcut = []
    if mevcut:
        parcalar.append(mevcut)
    if len(parcalar) == k and all(_dengeli_bol(p) for p in parcalar):
        return parcalar
    return None


def ceviri_parcala(yazi):
    """Altyazı cümlesini ekrana sığan parçalara böler. Her parça en fazla 2 satırdır
    (satır listesi). Cümle tek ekrana sığıyorsa bölünmez; sığmıyorsa parçalar eşit
    uzunlukta tutulmaz; ekran olabildiğince dolu kullanılır, yalnızca tek kelimelik
    kuyruk önlenir."""
    kelimeler = yazi.split()
    if not kelimeler:
        return []
    parcalar = _acgozlu_parcala(kelimeler)
    # Ekranda tek başına bir kelime kalmasın: son iki parçayı dengele
    if len(parcalar) > 1 and len(parcalar[-1]) == 1:
        son_iki = _dengeli_parcala(parcalar[-2] + parcalar[-1], 2)
        if son_iki:
            parcalar[-2:] = son_iki
    return [_dengeli_bol(p) or [" ".join(p)] for p in parcalar]


def _zaman_bul(cumle_kelimeleri, oran):
    """Türkçe cümlenin harf oranına (0-1) denk gelen seslendirme zamanı.
    Kelime zamanları kullanıldığı için duraklamalar da hesaba katılır."""
    bas_konum = cumle_kelimeleri[0][2]
    son_konum = cumle_kelimeleri[-1][2] + 1
    hedef = bas_konum + oran * (son_konum - bas_konum)
    for k in cumle_kelimeleri:
        if k[2] >= hedef:
            return k[0]
    return cumle_kelimeleri[-1][0]


def ceviri_altyazi_yaz(kelimeler, cumleler, ses_suresi, ass_yolu, kanca="", vurgu="", ok=None):
    """Her Türkçe cümle seslendirilirken onun altyazısını (en ya da tr) gösterir.
    kanca verilirse ilk iki cümle boyunca ekranın üstünde durur; vurgu (tek kelime) ve
    ok verilirse ilk cümle boyunca ekranın ortasında görünür (ilk kare durdurucu).
    Altyazı satır sayısını döndürür."""
    # Her cümlenin kelimelerini bul
    for c in cumleler:
        c["kelimeler"] = [k for k in kelimeler if c["bas"] <= k[2] < c["son"]]
    # Kelimesi bulunamayan (çok nadir) cümleyi bir öncekiyle birleştir
    gecerli = []
    for c in cumleler:
        if c["kelimeler"]:
            gecerli.append(c)
        elif gecerli:
            gecerli[-1]["alt"] += " " + c["alt"]
    if not gecerli:
        hata("cümleler seslendirme zamanlarıyla eşleştirilemedi")

    satirlar = []
    for i, c in enumerate(gecerli):
        bas = c["kelimeler"][0][0]
        if i + 1 < len(gecerli):
            bit = gecerli[i + 1]["kelimeler"][0][0]
        else:
            bit = min(ses_suresi, c["kelimeler"][-1][1] + 0.6)
        bit = max(bit, bas + 0.3)
        parcalar = ceviri_parcala(c["alt"])
        toplam = sum(len(" ".join(p)) for p in parcalar) or 1
        birikmis = 0
        zamanlar = []
        for p in parcalar:
            zamanlar.append(max(bas, _zaman_bul(c["kelimeler"], birikmis / toplam)))
            birikmis += len(" ".join(p))
        zamanlar.append(bit)
        for j, p in enumerate(parcalar):
            pb, pson = zamanlar[j], zamanlar[j + 1]
            if pson - pb < 0.4:  # çok kısa kalan parçaya biraz süre ver
                pson = min(bit, pb + 0.4)
            satirlar.append(_dialog(pb, pson, p))
    altyazi_sayisi = len(satirlar)
    if kanca:
        # Kanca yazısı ilk iki cümle (kanca + cevap) boyunca ekranda kalır
        ilk_bit = gecerli[min(1, len(gecerli) - 1)]["kelimeler"][-1][1] + 0.3
        kanca_bit = min(KANCA_EN_COK, max(KANCA_EN_AZ, ilk_bit))
        satirlar.insert(0, kanca_satiri(kanca, kanca_bit))
        if KALICI_BASLIK and ses_suresi + 0.8 > kanca_bit + 0.5:
            satirlar.insert(1, baslik_satiri(kanca, kanca_bit - 0.05, ses_suresi + 0.8))
    if vurgu or ok:
        # Vurgu ve ok yalnızca ilk cümle boyunca: kanca anı. Altyazı o sırada da görünür;
        # vurgu altyazı alanının üstünde, ok ise yanlarda durur.
        vurgu_bit = min(VURGU_EN_COK, max(VURGU_EN_AZ, gecerli[0]["kelimeler"][-1][1] + 0.15))
        if vurgu:
            satirlar.insert(0, vurgu_satiri(vurgu, vurgu_bit))
        if ok in OK_YONLERI:
            satirlar.insert(0, ok_satiri(ok, vurgu_bit))
    Path(ass_yolu).write_text(_ass_basligi() + "\n".join(satirlar) + "\n", encoding="utf-8")
    return altyazi_sayisi


# ---------------------------------------------------------------- görüntü kaynakları

class KaynakKapali(Exception):
    """Anahtar geçersiz: bu kaynak bu çalıştırmada bir daha denenmez."""


def _gizle(yazi, anahtarlar):
    """Hata mesajlarındaki anahtarları siler (Pixabay anahtarı URL'de gider)."""
    yazi = str(yazi)
    for a in anahtarlar:
        if a:
            yazi = yazi.replace(a, "***")
    return re.sub(r"key=[^&\s]+", "key=***", yazi)


def _api_get(url, params, headers, anahtar):
    import requests

    for deneme in range(1, 4):
        try:
            r = requests.get(url, params=params, headers=headers, timeout=30)
            if r.status_code in (400, 401, 403) and deneme == 1:
                ilk = r.text[:200]
                if "key" in ilk.lower() or r.status_code in (401, 403):
                    raise KaynakKapali(_gizle(f"HTTP {r.status_code}: {ilk}", [anahtar]))
            if r.status_code == 429:
                time.sleep(10 * deneme)
                continue
            r.raise_for_status()
            return r.json()
        except KaynakKapali:
            raise
        except Exception as e:
            print(f"İstek başarısız (deneme {deneme}): {_gizle(e, [anahtar])}", file=sys.stderr)
            time.sleep(3 * deneme)
    return {}


def _indir(url, hedef):
    import requests

    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(hedef, "wb") as f:
            for blok in r.iter_content(1 << 20):
                f.write(blok)
    if Path(hedef).stat().st_size == 0:
        raise ValueError("boş dosya indi")


def _kok(kelime):
    """Basit tekil kök: sharks -> shark, jellyfishes -> jellyfish, lioness -> lioness."""
    k = kelime.lower().strip()
    if len(k) <= 4 or k.endswith(("ss", "us", "is")):
        return k
    if k.endswith("es") and k[:-2].endswith(("sh", "ch", "x", "us", "ss")):
        return k[:-2]
    if k.endswith("s"):
        return k[:-1]
    return k


def hayvan_adi(veri):
    """Senaryonun hayvanı (İngilizce). Önce 'hayvan' alanı; yoksa aramaların çoğunda
    geçen kelimeler (ör. 'greenland shark'); o da yoksa konunun ilk iki kelimesi."""
    if str(veri.get("hayvan", "")).strip():
        return " ".join(str(veri["hayvan"]).lower().split())
    aramalar = [str(b.get("arama", "")).lower().split() for b in veri.get("bolumler", [])]
    aramalar = [a for a in aramalar if a]
    if aramalar:
        sayac = {}
        for a in aramalar:
            for k in dict.fromkeys(_kok(x) for x in a):
                sayac[k] = sayac.get(k, 0) + 1
        esik = max(1, round(len(aramalar) * 0.6))
        ortak = [k for k in dict.fromkeys(_kok(x) for a in aramalar for x in a) if sayac[k] >= esik]
        if ortak:
            return " ".join(ortak)
    return " ".join(str(veri.get("konu", "")).lower().split()[:2])


def _sorgular(sorgu, hayvan=""):
    """Arama sırası: tam arama -> hayvan adı -> hayvanın tür adı (son kelime).
    Hayvan adı hiçbir zaman düşürülmez (eskiden 'greenland shark arctic' için
    'greenland' aranıp kurt/at görüntüleri geliyordu)."""
    sorgu = " ".join(sorgu.split())[:100]  # Pixabay en fazla 100 karakter kabul ediyor
    liste = [sorgu]
    if hayvan:
        liste.append(hayvan)
        bas = hayvan.split()[-1]
        if bas not in liste:
            liste.append(bas)
    return list(dict.fromkeys(x for x in liste if x))


# Etiketinde bunlardan biri de geçen görsel büyük olasılıkla başka bir hayvanı gösterir
# (ör. "shark" etiketli yunus gösterisi). Videonun kendi hayvanının adındakiler hariç.
BASKA_HAYVANLAR = ("dolphin", "whale", "orca", "seal", "turtle", "octopus", "squid", "jellyfish",
                   "crab", "shrimp", "lobster", "stingray", "manta", "eel", "penguin", "otter",
                   "horse", "wolf", "dog", "cat", "bird", "eagle", "lion", "tiger", "leopard",
                   "cheetah", "elephant", "bear", "deer", "cow", "sheep", "goat", "monkey",
                   "gorilla", "giraffe", "zebra", "hippo", "crocodile", "snake", "frog",
                   "spider", "insect", "butterfly", "human", "people", "man", "woman", "diver",
                   "fish", "snail", "gourami", "guppy", "betta", "goldfish", "koi",
                   "beaver", "muskrat", "ostracod", "sea lion", "rat", "mouse",
                   "toy", "show", "performance", "circus", "statue", "sculpture", "plush")


def ilgili_mi(metin, hayvan):
    """Görselin etiket/açıklama metninde hayvanın tür adı (son kelime) geçiyor mu?
    Dönüş: 2 = tam ad geçiyor, 1 = yalnızca tür adı geçiyor, 0 = ilgisiz."""
    if not hayvan:
        return 1
    kelimeler = [_kok(k) for k in re.findall(r"[a-z]+", str(metin).lower())]
    metin_kok = " ".join(kelimeler)
    hayvan_kok = " ".join(_kok(k) for k in hayvan.split())
    bas = hayvan_kok.split()[-1]
    # 'sea lion' bir aslan değildir
    if f" sea {bas} " in f" {metin_kok} " and not hayvan_kok.startswith("sea "):
        return 0
    if f" {hayvan_kok} " in f" {metin_kok} ":
        # Tam ad geçse de etiket listesi başka hayvanlarla doluysa ve hayvanımız ilk
        # etiketlerde değilse görüntü başka bir şeyi gösteriyor (ör. "milk fish, ...,
        # shark, ..., octopus" etiketli balık sürüsü). Pixabay etiketleri önemine göre sıralı.
        if "," in str(metin):
            etiketler = [" ".join(_kok(k) for k in re.findall(r"[a-z]+", e))
                         for e in str(metin).lower().split(",")]
            etiketler = [e for e in etiketler if e]
            kendi = set(hayvan_kok.split())
            baska = any(_kok(b) in kelimeler and _kok(b) not in kendi for b in BASKA_HAYVANLAR)
            ilk = " ".join(etiketler[:ILK_ETIKET_SAYISI])
            if baska and f" {bas} " not in f" {ilk} ":
                return 0
        return 2
    if "," in str(metin):
        # Pixabay etiketleri virgülle ayrılır: tür adı bir etiketin SON kelimesi olmalı
        # ("lake otter", "sea otters" geçer; "otter class" gibi yer/okul adları geçmez)
        sonlar = set()
        for etiket in str(metin).lower().split(","):
            ek = [_kok(k) for k in re.findall(r"[a-z]+", etiket)]
            if ek:
                sonlar.add(ek[-1])
        if bas not in sonlar and f"{bas}ess" not in sonlar:
            return 0
    if bas in kelimeler or f"{bas}ess" in kelimeler:   # lioness, tigress
        kendi = set(hayvan_kok.split())
        if any(_kok(b) in kelimeler and _kok(b) not in kendi for b in BASKA_HAYVANLAR):
            return 0
        return 1
    return 0


ILK_ETIKET_SAYISI = 3   # hayvanın adı başka hayvanlar da etiketliyse ilk bu kadar etikette olmalı

# Gerçek hayvan görüntüsü yerine yapay zekâ/fantastik içerik gelmesin
YASAK_ETIKETLER = ("ai generated", "ai-generated", "generated", "fantasy", "monster", "creature",
                   "alien", "dragon", "demon", "cartoon", "illustration", "3d", "render",
                   "digital art", "animation", "cgi", "sci-fi", "horror", "kraken",
                   "x-ray", "xray", "skeleton", "drawing", "sketch",
                   # Lunapark / süs / sanat: "octopus" adlı lunapark aleti, duvar resmi, kostüm
                   "fairground", "funfair", "folk festival", "carousel", "amusement", "carnival",
                   "theme park", "mural", "graffiti", "painting", "costume", "mascot",
                   "balloon", "inflatable", "parade", "souvenir", "figurine")
# Yemek / mutfak / süs görüntüleri: "shrimp" etiketli suşi, tavada kızaran karides,
# tabakta ahtapot ya da çiçek süslemeli yemek gelmesin
YEMEK_ETIKETLERI = ("food", "dish", "meal", "cooking", "cooked", "fried", "grill", "roast", "boil",
                    "restaurant", "sushi", "sashimi", "plate", "cuisine", "delicious", "dinner",
                    "lunch", "breakfast", "kitchen", "recipe", "menu", "snack", "sauce", "spicy",
                    "garlic", "pan ", "frying", "chef", "market", "tasty", "gourmet", "appetizer",
                    "edible", "salad", "noodle", "rice", "soup", "barbecue", "bbq",
                    "catch of the day", "fishmonger", "flower", "blossom", "bouquet",
                    "azalea", "cherry", "sakura", "landscape", "scenery", "garden")
SECILENLER = []     # meta.json'a yazılır: hangi bölümde hangi görüntü (görsel kontrol için)
ETIKET_KAYDI = {}   # kimlik -> etiketler (loglarda hangi görüntünün neden seçildiği görünsün)


def _yasak_mi(metin):
    metin = f" {str(metin).lower()} "
    return any(y in metin for y in YASAK_ETIKETLER + YEMEK_ETIKETLERI)


# Gerçek görüntü hiç yoksa kabul edilen gerçekçi 3D / yapay zekâ görüntüsünde de bunlar olmasın
YAPAY_YASAK = ("cartoon", "fantasy", "monster", "creature", "alien", "dragon", "demon", "kraken",
               "sci-fi", "horror", "drawing", "sketch", "anime", "comic", "toy", "plush", "logo",
               "icon", "clipart", "vector", "emoji", "cute cartoon", "kawaii")


def _uygun_mu(hit, yapay=False):
    if yapay:
        metin = f" {str(hit.get('tags', '')).lower()} "
        if any(y in metin for y in YAPAY_YASAK + YEMEK_ETIKETLERI):
            return False
        return True
    if str(hit.get("type", "")).lower() == "animation":
        return False
    if hit.get("isAiGenerated") or hit.get("is_ai_generated"):
        return False
    return not _yasak_mi(hit.get("tags", ""))


def _sirala(adaylar):
    """(puan, dikey_mi, aday) listesini önce tam ad, sonra dikey olacak şekilde sıralar."""
    return [x[2] for x in sorted(adaylar, key=lambda x: (-x[0], not x[1]))]


def pixabay_adaylar(anahtar, sorgu, hayvan="", yapay=False):
    """Sırayla denenecek (tür, url, kimlik) adayları üretir: önce video, sonra foto.
    Etiketlerinde hayvanın adı geçmeyen görseller kullanılmaz."""
    for s in _sorgular(sorgu, hayvan):
        veri = _api_get(PIXABAY_VIDEO, {"key": anahtar, "q": s, "per_page": 30,
                                        "safesearch": "true"}, None, anahtar)
        adaylar = []
        for v in veri.get("hits", []):
            puan = ilgili_mi(v.get("tags", ""), hayvan)
            if not puan or not _uygun_mu(v, yapay):
                continue
            boyutlar = [b for b in (v.get("videos") or {}).values()
                        if b.get("url") and b.get("width") and b.get("height")
                        and (b.get("size") or 0) <= EN_BUYUK_VIDEO]
            if not boyutlar:
                continue
            # Kısa kenarı 1080'e en yakın boyut: ne bulanık ne gereksiz büyük
            boyutlar.sort(key=lambda b: abs(min(b["width"], b["height"]) - GENISLIK))
            b = boyutlar[0]
            ETIKET_KAYDI[("pixabay-v", v.get("id"))] = v.get("tags", "")
            adaylar.append((puan, b["height"] > b["width"],
                            ("video", b["url"], ("pixabay-v", v.get("id")))))
        yield from _sirala(adaylar)   # yatay videolar ortadan 9:16 kırpılır

    for s in _sorgular(sorgu, hayvan):
        veri = _api_get(PIXABAY_FOTO, {"key": anahtar, "q": s,
                                       "image_type": "all" if yapay else "photo",
                                       "orientation": "vertical", "per_page": 30,
                                       "safesearch": "true"}, None, anahtar)
        adaylar = []
        for p in veri.get("hits", []):
            puan = ilgili_mi(p.get("tags", ""), hayvan)
            if not puan or not _uygun_mu(p, yapay):
                continue
            url = p.get("largeImageURL") or p.get("webformatURL")
            if url:
                ETIKET_KAYDI[("pixabay-f", p.get("id"))] = p.get("tags", "")
                adaylar.append((puan, True, ("foto", url, ("pixabay-f", p.get("id")))))
        yield from _sirala(adaylar)


def pexels_adaylar(anahtar, sorgu, hayvan=""):
    basliklar = {"Authorization": anahtar}
    for s in _sorgular(sorgu, hayvan):
        veri = _api_get(PEXELS_VIDEO, {"query": s, "orientation": "portrait", "per_page": 15},
                        basliklar, anahtar)
        adaylar = []
        for v in veri.get("videos", []):
            # Pexels'te etiket yok; sayfa adresindeki açıklama kullanılır
            aciklama = str(v.get("url", "")).replace("-", " ")
            puan = 0 if _yasak_mi(aciklama) else ilgili_mi(aciklama, hayvan)
            dosyalar = [f for f in v.get("video_files", [])
                        if f.get("file_type") == "video/mp4" and f.get("width") and f.get("height")
                        and f["height"] > f["width"] and f["width"] >= 540]
            if puan and dosyalar:
                dosyalar.sort(key=lambda f: abs(f["width"] - GENISLIK))
                adaylar.append((puan, True, ("video", dosyalar[0]["link"], ("pexels-v", v.get("id")))))
        yield from _sirala(adaylar)
    for s in _sorgular(sorgu, hayvan):
        veri = _api_get(PEXELS_FOTO, {"query": s, "orientation": "portrait", "per_page": 15},
                        basliklar, anahtar)
        adaylar = []
        for p in veri.get("photos", []):
            aciklama = f"{p.get('alt', '')} {str(p.get('url', '')).replace('-', ' ')}"
            puan = 0 if _yasak_mi(aciklama) else ilgili_mi(aciklama, hayvan)
            url = (p.get("src") or {}).get("large2x") or (p.get("src") or {}).get("portrait")
            if puan and url:
                adaylar.append((puan, True, ("foto", url, ("pexels-f", p.get("id")))))
        yield from _sirala(adaylar)


def kaynaklari_hazirla():
    """Anahtarı olan kaynakları öncelik sırasıyla döndürür: [(ad, anahtar, aday_fonk)]."""
    kaynaklar = []
    pixabay = os.environ.get("PIXABAY_API_KEY", "").strip()
    pexels = os.environ.get("PEXELS_API_KEY", "").strip()
    if pixabay:
        kaynaklar.append(["Pixabay", pixabay, pixabay_adaylar])
    if pexels:
        kaynaklar.append(["Pexels", pexels, pexels_adaylar])
    if not kaynaklar:
        uyari("PIXABAY_API_KEY yok; tüm bölümlerde renkli hareketli arka plan kullanılacak")
    return kaynaklar


def medya_bul_indir(kaynaklar, sorgu, klasor, sira, kullanilan, hayvan="", yapay=False):
    """(tür, yol, kaynak_adı) döndürür. Hiçbir şey bulunamazsa ("arka_plan", None, None)."""
    for kaynak in list(kaynaklar):
        ad, anahtar, adaylar = kaynak
        if yapay and adaylar is not pixabay_adaylar:
            continue   # yapay yedek yalnızca Pixabay'den (etiket ve AI bilgisi var)
        try:
            ilerle = adaylar(anahtar, sorgu, hayvan, yapay=True) if yapay else adaylar(anahtar, sorgu, hayvan)
            for tur, url, kimlik in ilerle:
                if kimlik in kullanilan:
                    continue
                uzanti = "mp4" if tur == "video" else "jpg"
                yol = Path(klasor) / f"medya_{sira:02d}.{uzanti}"
                try:
                    _indir(url, yol)
                except Exception as e:
                    print(f"{ad} indirmesi başarısız: {_gizle(e, [anahtar])}", file=sys.stderr)
                    continue
                kullanilan.add(kimlik)
                SECILENLER.append({"bolum": sira + 1, "kimlik": f"{kimlik[0]}-{kimlik[1]}",
                                   "etiketler": ETIKET_KAYDI.get(kimlik, "")})
                print(f"  seçilen {kimlik}: {ETIKET_KAYDI.get(kimlik, '-')}")
                return tur, yol, ad
        except KaynakKapali as e:
            uyari(f"{ad} anahtarı reddedildi ({e}); bu kaynak atlanıyor")
            kaynaklar.remove(kaynak)
        except Exception as e:
            uyari(f"{ad} araması başarısız: {_gizle(e, [anahtar])}")
    return "arka_plan", None, None


# ---------------------------------------------------------------- video

def sure_olc(yol):
    return float(calistir(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                           "-of", "default=nw=1:nk=1", str(yol)]).strip())


def _kodla(giris, filtre, sure, hedef):
    calistir(["ffmpeg", "-y", "-loglevel", "error", *giris, "-t", f"{sure:.3f}",
              "-vf", filtre, "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
              "-pix_fmt", "yuv420p", str(hedef)])


def arka_plan_olustur(sira, sure, hedef):
    """Renkli, yavaşça dönen gradyan arka plan üretir."""
    r1, r2, r3 = RENK_PALETLERI[sira % len(RENK_PALETLERI)]
    boyut = f"{GENISLIK}x{YUKSEKLIK}"
    try:
        _kodla(["-f", "lavfi", "-i",
                f"gradients=s={boyut}:r={FPS}:c0={r1}:c1={r2}:c2={r3}:n=3:speed=0.015:type=radial"],
               "format=yuv420p,setsar=1", sure, hedef)
    except KomutHatasi:
        # Eski ffmpeg'de gradients yoksa: rengi zamanla dönen düz arka plan
        _kodla(["-f", "lavfi", "-i", f"color=c={r1}:s={boyut}:r={FPS}"],
               "format=yuv420p,hue=h=t*25:s=1.4,setsar=1", sure, hedef)


def parca_olustur(tur, kaynak, sure, hedef, sira, giris_zoom=False, baslangic=0.0, kesme=None):
    if tur == "arka_plan":
        arka_plan_olustur(sira, sure, hedef)
    else:
        olcek = (f"scale={GENISLIK}:{YUKSEKLIK}:force_original_aspect_ratio=increase,"
                 f"crop={GENISLIK}:{YUKSEKLIK},setsar=1,fps={FPS}")
        if tur == "video":
            ofset = []
            if baslangic > 0:
                try:
                    uzunluk = sure_olc(kaynak)
                    ofset = ["-ss", f"{baslangic % max(uzunluk - 0.5, 0.5):.2f}"]
                except (KomutHatasi, ValueError):
                    ofset = []
            _kodla([*ofset, "-stream_loop", "-1", "-i", str(kaynak)], olcek, sure, hedef)
        else:
            # Fotoğrafta hafif yakınlaşma efekti (ilk sahnede zaten zoom var)
            kare = max(1, round(sure * FPS))
            z = f"1+0.10*on/{kare}"
            if kesme and 0.5 < kesme < sure - 0.5:   # ilk sahnede jump cut (bkz. zoom_uygula)
                z = f"if(lt(on,{round(kesme * FPS)}),{z},{z}+{GIRIS_KESME_ZOOM})"
            filtre = (f"scale={GENISLIK * 2}:{YUKSEKLIK * 2}:force_original_aspect_ratio=increase,"
                      f"crop={GENISLIK * 2}:{YUKSEKLIK * 2},"
                      f"zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                      f":d=1:s={GENISLIK}x{YUKSEKLIK}:fps={FPS},setsar=1")
            _kodla(["-loop", "1", "-i", str(kaynak)], filtre, sure, hedef)
            return
    if giris_zoom:
        zoom_uygula(hedef, sure, kesme)


def zoom_uygula(yol, sure, kesme=None):
    """Sahneye yavaşlayarak biten hafif bir yakınlaşma ekler (girişte). kesme (sn)
    verilirse o anda ani bir yakınlaştırma (jump cut) yapar; ilk saniyelerde görüntü
    durağan kalmaz."""
    kare = max(1, round(sure * FPS))
    gecici = Path(yol).with_name(Path(yol).stem + "_zoom.mp4")
    z = f"1+{GIRIS_ZOOM}*(1-pow(1-min(on/{kare},1),2))"
    if kesme and 0.5 < kesme < sure - 0.5:
        k = round(kesme * FPS)
        z = f"if(lt(on,{k}),{z},{z}+{GIRIS_KESME_ZOOM})"
    filtre = (f"zoompan=z='{z}'"
              f":x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1"
              f":s={GENISLIK}x{YUKSEKLIK}:fps={FPS},setsar=1")
    _kodla(["-i", str(yol)], filtre, sure, gecici)
    Path(gecici).replace(yol)


def _hashtag_satiri(hashtagler):
    return " ".join(hashtagler)


# Hashtag düzeni (araştırma, 28 Kasım 2026):
# - YouTube açıklamadaki İLK 3 hashtag'i başlığın üstünde tıklanabilir gösterir; o 3 yer
#   en değerli alan. Eskiden ilki hep #shorts'tu (bilgi taşımayan bir yer). Artık önce
#   hayvan + konu + geniş kategori, #shorts en sonda. 15'ten fazla hashtag'de YouTube hepsini
#   yok sayıyor; biz en fazla 5 kullanırız.
# - TikTok'ta 3-5 hashtag: bir geniş kategori + 2-3 niş/özel. #fyp, #viral gibi etiketler
#   dağıtım sağlamıyor. Marka etiketi (#merakkutusu) arama getirmediği için yerini geniş bir
#   Türkçe keşif etiketine bıraktı; kanal adı zaten açıklama satırında yazılı.
# - Seslendirme Türkçe olduğu için İngilizce hashtag yabancı izleyici getirir, o izleyici
#   anlamadan kaydırır ve videonun izlenme oranını düşürür. Türkçe yayında İngilizce etiket yok.
GENIS_ETIKET = {"tr": "#ilginçbilgiler", "en": "#animalfacts"}
YOUTUBE_EN_FAZLA_HASHTAG = 5


def hashtagleri_duzenle(hashtagler, dil, ingilizceler=()):
    """Senaryonun hashtag'lerini temizler: yasak/genel etiketleri, tekrarları ve (Türkçe
    yayında) İngilizce sürümde de geçen etiketleri çıkarır. #shorts'u ayırır.
    (konu_etiketleri, shorts_var) döndürür."""
    ing = {h.lower() for h in ingilizceler} if dil == "tr" else set()
    temiz, gorulen = [], set()
    for h in hashtagler:
        h = "#" + str(h).strip().lstrip("#").replace(" ", "")
        k = h.lower()
        if len(h) < 3 or k in gorulen or k in YASAK_HASHTAGLER or k == "#shorts":
            gorulen.add(k)
            continue
        if k in ing and not re.search(r"[çğıöşüÇĞİÖŞÜ]", h):
            continue   # İngilizce etiket (ör. #woodfrog) Türkçe yayına girmez
        gorulen.add(k)
        temiz.append(h)
    return temiz


def youtube_hashtagleri(konu_etiketleri):
    """İlk 3 = başlığın üstünde görünenler: hayvan, konu, kategori. #shorts en sonda."""
    return konu_etiketleri[:YOUTUBE_EN_FAZLA_HASHTAG - 1] + ["#shorts"]


def tiktok_hashtagleri(konu_etiketleri, dil):
    """3-5 etiket: senaryonun konu etiketleri + (yoksa) geniş keşif etiketi."""
    liste = list(konu_etiketleri)
    genis = GENIS_ETIKET.get(dil)
    if genis and genis.lower() not in {h.lower() for h in liste}:
        liste = liste[:TIKTOK_EN_FAZLA_HASHTAG - 1] + [genis]
    return liste[:TIKTOK_EN_FAZLA_HASHTAG]


def yayin_dosyalari_yaz(veri, dil, kaynak_adlari, cikti):
    """youtube.txt, tiktok.txt yazar; meta için yayın bilgilerini döndürür."""
    y = yayin_bilgisi(veri, dil)
    no = veri.get("seri_no")
    seri = f"{SERI_ADI} #{no}" if isinstance(no, int) and no > 0 else SERI_ADI

    baslik = y["baslik"]
    if isinstance(no, int) and no > 0:
        ekli = f"{baslik} | {SERI_KISA} #{no}"
        if len(ekli) <= 100:
            baslik = ekli
    baslik = baslik[:100]

    diger = "en" if dil == "tr" else "tr"
    konu_etiketleri = hashtagleri_duzenle(y["hashtagler"], dil,
                                          yayin_bilgisi(veri, diger)["hashtagler"])
    yt_hashtag = youtube_hashtagleri(konu_etiketleri)
    # İlk satır arama sonuçlarında ve "daha fazla" kısmından önce görünür: aranan ifadeli
    # açıklama önce, seri adı sonra.
    aciklama = f"{y['aciklama']}\n\n{seri}\n\n{_hashtag_satiri(yt_hashtag)}"
    if veri.get("_yapay"):
        aciklama += "\n\n" + {"tr": "Bu hayvanın gerçek görüntüsü bulunmadığından görüntüler temsilîdir (3D / yapay zekâ).",
                               "en": "No real footage of this animal was available; visuals are illustrative (3D / AI)."}[dil]
    if kaynak_adlari:
        aciklama += f"\n\n{GORUNTU_SATIRI[dil]}: {', '.join(kaynak_adlari)}"
    # CC BY müzik: atıf zorunlu (YouTube açıklaması tam, TikTok metni kısa)
    muzik_atif = veri.get("_muzik_atif")
    if muzik_atif:
        aciklama += f"\n{MUZIK_SATIRI[dil]}: {muzik_atif}"

    tt_hashtag = tiktok_hashtagleri(konu_etiketleri, dil)
    # TikTok'ta "#16" gibi sayı da hashtag sayılır ve videoyu anlamsız bir etikete bağlar;
    # seri numarası hashtag'siz yazılır.
    tt_seri = (f"{SERI_ADI} · {'Bölüm' if dil == 'tr' else 'Part'} {no}"
               if isinstance(no, int) and no > 0 else SERI_ADI)
    # TikTok arama altyazıyı da okur: başlık + aranan ifadeli kısa açıklama
    tiktok = f"{y['baslik']}\n{y['aciklama']}\n\n{tt_seri}\n\n{_hashtag_satiri(tt_hashtag)}"
    if muzik_atif:
        # TikTok'ta link tıklanmaz; başlık, sanatçı, kaynak ve lisans adı yeterli atıf
        kisa = re.sub(r"\s+https?://\S+$", "", muzik_atif)
        tiktok += f"\n\n{MUZIK_SATIRI[dil]}: {kisa}"

    etiket_basligi = {"en": ("TITLE", "DESCRIPTION", "TAGS", "PINNED COMMENT"),
                      "tr": ("BAŞLIK", "AÇIKLAMA", "ETİKETLER", "SABİT YORUM")}[dil]
    Path(cikti, "youtube.txt").write_text(
        f"{etiket_basligi[0]}\n{baslik}\n\n"
        f"{etiket_basligi[1]}\n{aciklama}\n\n"
        f"{etiket_basligi[2]}\n{', '.join(y['etiketler'])}\n\n"
        f"{etiket_basligi[3]}\n{y['sabit_yorum']}\n",
        encoding="utf-8")
    Path(cikti, "tiktok.txt").write_text(
        f"{tiktok}\n\n{etiket_basligi[3]}\n{y['sabit_yorum']}\n", encoding="utf-8")
    return {"youtube_baslik": baslik, "youtube_aciklama": aciklama, "tiktok_metin": tiktok,
            "sabit_yorum": y["sabit_yorum"], "hashtagler": y["hashtagler"],
            "youtube_hashtagler": yt_hashtag, "tiktok_hashtagler": tt_hashtag,
            "etiketler": y["etiketler"]}


def sahne_sinirlari(bolum_sayisi, cumleler, toplam_sure):
    """Her bölümün [başlangıç, bitiş) zamanları. Geçişler cümle sonlarında olur:
    önceki bölümün son kelimesi biter bitmez (sessizliğin ortasında) sahne değişir."""
    sinirlar = [0.0]
    for bi in range(1, bolum_sayisi):
        onceki = [k for c in cumleler if c["bolum"] == bi - 1 for k in c.get("kelimeler", [])]
        bu = [k for c in cumleler if c["bolum"] == bi for k in c.get("kelimeler", [])]
        if onceki and bu:
            an = (onceki[-1][1] + bu[0][0]) / 2
        elif bu:
            an = bu[0][0]
        else:
            an = sinirlar[-1] + 0.5
        sinirlar.append(min(max(an, sinirlar[-1] + 0.5), toplam_sure - 0.3))
    sinirlar.append(toplam_sure)
    return sinirlar


def uret(args):
    dil = args.altyazi_dili
    veri = senaryo_oku(args.senaryo)
    cikti, calisma = Path(args.cikti), Path(args.calisma)
    cikti.mkdir(parents=True, exist_ok=True)
    calisma.mkdir(parents=True, exist_ok=True)
    kaynaklar = kaynaklari_hazirla()
    mood = veri.get("mood") or "mysterious"

    metin, bolum_konumlari, cumleler = tam_metin_ve_konumlar(veri["bolumler"], dil)
    print(f"Senaryo: {veri['_dosya']} — {len(veri['bolumler'])} bölüm, "
          f"{len(metin.split())} kelime, mood={mood}, altyazı={dil}")
    if not all(c["ceviri_var"] for c in cumleler):
        uyari(f"Bazı cümlelerde '{dil}' altyazısı yok; o cümlelerde Türkçe metin gösteriliyor")

    # 1. Seslendirme
    mp3 = calisma / "ses.wav"
    print(f"Seslendiriliyor ({args.ses}, hız {args.hiz}, ton {args.ton})...")
    sinirlar = seslendir(veri["bolumler"], SESLER[args.ses], mp3, calisma, args.hiz, args.ton)
    ses_suresi = sure_olc(mp3)
    print(f"Ses süresi: {ses_suresi:.1f} sn")
    if not SURE_HEDEF[0] <= ses_suresi <= SURE_HEDEF[1]:
        uyari(f"Ses süresi {ses_suresi:.1f} sn; hedef {SURE_HEDEF[0]:.0f}-{SURE_HEDEF[1]:.0f} sn")
    toplam_sure = ses_suresi + 0.8   # kapanış efekti ve son kare için kısa kuyruk

    # 2. Altyazı + kanca yazısı
    kelimeler = kelimeleri_cikar(metin, sinirlar)
    ass = calisma / "altyazi.ass"
    bilgi = yayin_bilgisi(veri, dil)
    kanca = buyuk_harf(bilgi["kanca_yazisi"], dil)
    vurgu = buyuk_harf(bilgi["vurgu"], dil)
    ok = str(veri.get("ok") or "").strip().lower() or None
    if ok and ok not in OK_YONLERI:
        uyari(f"'ok' geçersiz ({ok}); ok çizilmiyor. Geçerli: {', '.join(OK_YONLERI)}")
        ok = None
    altyazi_sayisi = ceviri_altyazi_yaz(kelimeler, cumleler, ses_suresi, ass, kanca, vurgu, ok)
    print(f"Altyazı: {altyazi_sayisi} satır ({dil}), kanca yazısı: {kanca or '-'}, "
          f"vurgu: {vurgu or '-'}, ok: {ok or '-'}")

    # 3. Sahne sınırları (cümle sonlarında)
    sinir = sahne_sinirlari(len(veri["bolumler"]), cumleler, toplam_sure)
    ilk_kelimeler = next((c["kelimeler"] for c in cumleler if c.get("kelimeler")), None)
    ilk_cumle_sonu = ilk_kelimeler[-1][1] + 0.05 if ilk_kelimeler else None

    # 4. Görseller ve parçalar
    kullanilan = set()
    # Görsel kontrolde reddedilen görüntüler: senaryoda "haric": ["pixabay-f-744520", ...]
    for h in veri.get("haric") or []:
        tur_, _, no_ = str(h).rpartition("-")
        if tur_ and no_:
            kullanilan.add((tur_, int(no_) if no_.isdigit() else no_))
    hayvan = hayvan_adi(veri)
    print(f"Görseller: yalnızca etiketinde '{hayvan.split()[-1] if hayvan else '-'}' geçenler "
          f"(hayvan: {hayvan or '-'})")
    # Geri sayım / karşılaştırma videolarında bölümün kendi hayvanı olabilir ("hayvan" alanı)
    bolum_hayvani = [" ".join(str(b.get("hayvan") or "").lower().split()) or hayvan
                     for b in veri["bolumler"]]
    bulunanlar = []
    for i, b in enumerate(veri["bolumler"]):
        tur, kaynak, kaynak_adi = medya_bul_indir(kaynaklar, b["arama"], calisma, i, kullanilan,
                                                  bolum_hayvani[i])
        bulunanlar.append((tur, kaynak, kaynak_adi))
    # Görsel bulunamayan bölüm, bu videonun başka bir bölümünde bulunan görüntünün
    # farklı bir anını kullanır (ilgisiz görüntü ya da düz arka plan yerine).
    iyi = [x for x in bulunanlar if x[0] != "arka_plan"]
    yapay_kullanildi = False
    if kaynaklar and not iyi:
        # Hayvanın gerçek görüntüsü KESİNLİKLE yoksa: gerçekçi 3D / yapay zekâ görüntüsü
        uyari(f"'{hayvan}' için gerçek görüntü bulunamadı; gerçekçi 3D/AI görüntü aranıyor")
        bulunanlar = [medya_bul_indir(kaynaklar, b["arama"], calisma, i, kullanilan, bolum_hayvani[i],
                                      yapay=True)
                      for i, b in enumerate(veri["bolumler"])]
        iyi = [x for x in bulunanlar if x[0] != "arka_plan"]
        yapay_kullanildi = bool(iyi)
        veri["_yapay"] = yapay_kullanildi
        if not iyi:
            uyari(f"'{hayvan}' için hiç uygun görüntü bulunamadı; hareketli arka plan kullanılıyor")

    liste, kullanilan_kaynaklar = [], []
    for i, b in enumerate(veri["bolumler"]):
        sure = max(0.5, sinir[i + 1] - sinir[i])
        tur, kaynak, kaynak_adi = bulunanlar[i]
        baslangic = 0.0
        # Yedek görüntü yalnızca aynı hayvanı gösteren bölümlerden alınır (geri sayımda
        # başka hayvanın görüntüsü yanlış bilgi olur)
        ayni = [x for j, x in enumerate(bulunanlar)
                if x[0] != "arka_plan" and bolum_hayvani[j] == bolum_hayvani[i]]
        if tur == "arka_plan" and ayni:
            tur, kaynak, kaynak_adi = ayni[i % len(ayni)]
            baslangic = 2.5 + 3.1 * i
            uyari(f"{i + 1}. bölüm ('{b['arama']}') için ayrı görüntü bulunamadı; "
                  f"aynı hayvanın başka bir görüntüsü kullanılıyor")
        parca = calisma / f"parca_{i:02d}.mp4"
        try:
            parca_olustur(tur, kaynak, sure, parca, i, giris_zoom=(i == 0), baslangic=baslangic,
                          kesme=ilk_cumle_sonu if i == 0 else None)
        except KomutHatasi:
            uyari(f"{i + 1}. bölümün görüntüsü işlenemedi; hareketli arka plan kullanılıyor")
            tur, kaynak_adi = "arka_plan", None
            arka_plan_olustur(i, sure, parca)
        if kaynak_adi and kaynak_adi not in kullanilan_kaynaklar:
            kullanilan_kaynaklar.append(kaynak_adi)
        print(f"Bölüm {i + 1}: '{b['arama']}' -> {kaynak_adi or 'arka plan'} {tur} "
              f"({sinir[i]:.1f}-{sinir[i + 1]:.1f} sn)")
        liste.append(f"file '{parca.resolve()}'")
    (calisma / "liste.txt").write_text("\n".join(liste) + "\n", encoding="utf-8")

    # 5. Ses tasarımı: müzik, efektler, ducking, -14 LUFS
    gerilimler = [(sinir[i], sinir[i + 1]) for i, b in enumerate(veri["bolumler"]) if b.get("gerilim")]
    kapanis = sinir[-2] if len(veri["bolumler"]) > 1 else max(0.0, toplam_sure - 3.5)
    karisim = calisma / "karisim.wav"
    print(f"Ses tasarımı ({mood})...")
    no_tohum = veri.get("seri_no") if isinstance(veri.get("seri_no"), int) else 0
    muzik_secimi = muzik_sec(mood, args.muzik_klasoru, no_tohum)
    veri["_muzik_atif"] = muzik_secimi[1]
    try:
        ses_tasarimi(mp3, toplam_sure, mood, sinir[1:-1], kapanis, gerilimler,
                     karisim, calisma / "ses", args.muzik_klasoru, muzik_secimi)
    except SesHatasi as e:
        raise KomutHatasi(str(e))

    # 6. Birleştir, sesi ekle, altyazıyı yak
    video = cikti / "video.mp4"
    print("Video birleştiriliyor...")
    if LOGO_DOSYASI.exists():
        # Logo altyazıdan önce yerleşir; yazılar her zaman üstte kalır
        girdiler = ["-i", str(LOGO_DOSYASI)]
        filtre = ["-filter_complex",
                  f"[2:v]scale={LOGO_BOYUT}:-1,format=rgba,colorchannelmixer=aa={LOGO_SAYDAMLIK}[l];"
                  f"[0:v][l]overlay={LOGO_X}:{LOGO_Y}[lv];"
                  f"[lv]ass={ass}:fontsdir={FONT_DIZINI}[v]",
                  "-map", "[v]", "-map", "1:a"]
    else:
        girdiler, filtre = [], ["-vf", f"ass={ass}:fontsdir={FONT_DIZINI}", "-map", "0:v", "-map", "1:a"]
    calistir(["ffmpeg", "-y", "-loglevel", "error",
              "-f", "concat", "-safe", "0", "-i", str(calisma / "liste.txt"),
              "-i", str(karisim), *girdiler, *filtre,
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
              "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
              "-t", f"{toplam_sure:.3f}", "-movflags", "+faststart", str(video)])

    # 6b. TikTok sürümü: aynı video, daha hızlı tempo
    video_tt = cikti / "video_tiktok.mp4"
    print(f"TikTok sürümü ({TIKTOK_HIZ}x)...")
    calistir(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video),
              "-filter_complex", f"[0:v]setpts=PTS/{TIKTOK_HIZ}[v];[0:a]atempo={TIKTOK_HIZ}[a]",
              "-map", "[v]", "-map", "[a]",
              "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
              "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
              "-movflags", "+faststart", str(video_tt)])

    # 7. Yayın dosyaları ve meta
    yayin = yayin_dosyalari_yaz(veri, dil, kullanilan_kaynaklar, cikti)
    Path(ass).replace(cikti / "altyazi.ass")
    no = veri.get("seri_no")
    konu = str(veri.get("konu") or veri["_ad"]).strip()
    release_adi = f"{SERI_KISA} #{no} - {konu}" if isinstance(no, int) and no > 0 else f"{konu} (test)"
    meta = {
        "senaryo": veri["_dosya"], "ad": veri["_ad"], "seri_no": no, "konu": konu,
        "test": bool(veri.get("test")), "mood": mood, "altyazi_dili": dil, "ses": args.ses,
        "ses_suresi": round(ses_suresi, 2), "video_suresi": round(sure_olc(video), 2),
        "cumle_sayisi": len(cumleler), "altyazi_sayisi": altyazi_sayisi,
        "kanca_yazisi": kanca, "vurgu": vurgu, "ok": ok, "format": veri.get("format"),
        "goruntu_kaynaklari": kullanilan_kaynaklar,
        "muzik": (muzik_secimi[0].as_posix() if muzik_secimi[0] else "sentez"),
        "muzik_atif": muzik_secimi[1],
        "gercek_goruntu": len(iyi), "bolum_sayisi": len(veri["bolumler"]),
        "yapay_goruntu": yapay_kullanildi, "secilen_gorseller": SECILENLER,
        "goruntu_kaynagi_var": bool(kaynaklar),
        "tiktok_video": video_tt.name, "tiktok_video_suresi": round(sure_olc(video_tt), 2),
        "release_adi": release_adi, **yayin,
    }
    Path(cikti, "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Hazır: {video} ({meta['video_suresi']:.1f} sn) — {release_adi}")


def ses_adi(deger):
    """Ses adını büyük/küçük harf duyarsız kabul eder (ahmet, AHMET, Ahmet)."""
    for ad in SESLER:
        if ad.lower() == str(deger).strip().lower():
            return ad
    raise argparse.ArgumentTypeError(f"geçersiz ses: {deger} (seçenekler: {', '.join(SESLER)})")


def dil_adi(deger):
    d = str(deger).strip().lower()
    if d not in ALTYAZI_DILLERI:
        raise argparse.ArgumentTypeError(f"geçersiz altyazı dili: {deger} (en ya da tr)")
    return d


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--senaryo", required=True)
    ap.add_argument("--ses", type=ses_adi, default=VARSAYILAN_SES,
                    help="Ahmet (erkek, varsayılan) ya da Emel (kadın)")
    ap.add_argument("--hiz", default=ANLATICI_HIZ, help="edge-tts hızı (varsayılan -3%%)")
    ap.add_argument("--ton", default=ANLATICI_TON, help="edge-tts tonu (varsayılan -6Hz)")
    ap.add_argument("--altyazi-dili", type=dil_adi, default="tr", help="tr (varsayılan) ya da en")
    ap.add_argument("--muzik-klasoru", default="assets/muzik")
    ap.add_argument("--cikti", default="cikti")
    ap.add_argument("--calisma", default="calisma")
    args = ap.parse_args()
    try:
        uret(args)
    except KomutHatasi as e:
        hata(str(e))


if __name__ == "__main__":
    main()
