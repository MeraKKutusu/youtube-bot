#!/usr/bin/env python3
"""Senaryo JSON dosyalarını kanal kurallarına göre denetler.

Kullanım:
  python3 scripts/senaryo_kontrol.py senaryolar/001-octopus.json [...]
Hata varsa 1 koduyla çıkar. Uyarılar videoyu durdurmaz.
"""
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path

MOODLAR = ("tense", "mysterious", "fun", "epic")
# Video formatları (CLAUDE.md → "Formatlar"). Art arda aynı format kullanılmaz.
FORMATLAR = ("karsilasma", "olcek", "geri_sayim", "tuhaf_yasam", "tek_bilgi")
OK_YONLERI = ("sol-ust", "sag-ust", "sol-alt", "sag-alt")
VURGU_EN_FAZLA = 12
# Dağıtım sağlamayan genel etiketler (uret.py ile aynı liste)
YASAK_HASHTAGLER = {"#fyp", "#foryou", "#foryoupage", "#viral", "#keşfet", "#kesfet",
                    "#keşfetteyiz", "#kesfetteyiz", "#keşfetbeniöneçıkar", "#tiktok",
                    "#trend", "#trending", "#keşfetedüş", "#youtube", "#shortsvideo",
                    "#shortsfeed", "#ytshorts", "#subscribe", "#abone", "#aboneol"}            # vurgu kelimesi en fazla bu kadar harf
DILLER = ("en", "tr")
KAPANISLAR_TR = (
    "Takip et, yarın daha şaşırtıcısı var.",
    "Takip et, sıradaki daha da şaşırtıcı.",
    "Takip et, vahşi gerçekler bitmiyor.",
    "Takip et, yarın yeni bir sır var.",
)
KAPANIS_TR = KAPANISLAR_TR[0]
EN_FAZLA_BASLIK = 70
KELIME_ARALIGI = (38, 62)      # dışı hata
HEDEF_KELIME = (44, 52)        # dışı uyarı (hız -3%: ~44 kelime ≈ 25 sn, ~52 kelime ≈ 30 sn)


def _sade(yazi):
    yazi = unicodedata.normalize("NFC", str(yazi)).strip().lower()
    return re.sub(r"[^\w]+", " ", yazi).strip()


TREND_KLASORU = Path(__file__).resolve().parent.parent / "yayinlar" / "trendler"
BENZERLIK_SINIRI = 0.72       # başlık/cümle bir trend başlığına bu orandan fazla benzemesin
ORTAK_KELIME_SINIRI = 5       # art arda bu kadar ortak kelime = kopya sayılır


RAKIP_KLASORU = TREND_KLASORU.parent / "rakipler"


def trend_basliklari(klasor=TREND_KLASORU, son=6):
    """Son trend dosyalarındaki ve tüm rakip analizlerindeki viral başlıklar."""
    basliklar = []
    yollar = sorted(Path(klasor).glob("*.json"))[-son:]
    if klasor == TREND_KLASORU:
        yollar += sorted(RAKIP_KLASORU.glob("*.json"))
    for yol in yollar:
        try:
            veri = json.loads(yol.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        basliklar += [v.get("baslik", "") for v in veri.get("en_cok", []) if v.get("baslik")]
    return basliklar


def _ortak_dizi(a, b):
    x, y = _sade(a).split(), _sade(b).split()
    m = difflib.SequenceMatcher(None, x, y).find_longest_match(0, len(x), 0, len(y))
    return m.size


def kopya_kontrol(veri, basliklar):
    """Senaryo başlıklarının ve cümlelerinin viral başlıkları kopyalamadığını denetler."""
    hatalar = []
    metinler = [(f"yayin.{d}.baslik", ((veri.get("yayin") or {}).get(d) or {}).get("baslik", ""))
                for d in DILLER]
    metinler += [(f"cümle ({dil})", c.get(dil, "")) for b in veri.get("bolumler", [])
                 for c in b.get("cumleler", []) for dil in DILLER]
    for ad, metin in metinler:
        if not str(metin).strip():
            continue
        for t in basliklar:
            oran = difflib.SequenceMatcher(None, _sade(metin), _sade(t)).ratio()
            if oran >= BENZERLIK_SINIRI or _ortak_dizi(metin, t) >= ORTAK_KELIME_SINIRI:
                hatalar.append(f"{ad} viral bir başlığa çok benziyor ({oran:.0%}): {t!r}; özgün yaz")
                break
    return hatalar


MERAK_KELIMELERI = ("gizli", "sır", "neden", "nasıl", "kim", "ne ", "hangi", "asıl", "sürpriz",
                    "sonra", "gerçekten", "kimse", "bilmiyor", "bunu", "bu ", "ama")


def acik_dongu_mu(yazi):
    """Kanca yazısı merak bırakıyor mu? (29 Kasım 2026 kanal verisi: soru/yarım bilgi
    kancaları 350-2.717, cevabı veren düz cümleler 90-120 TikTok izlenmesi aldı.)"""
    y = yazi.strip().lower()
    if y.endswith(("?", "!", "…", "...", ":")):
        return True
    return any(k in y + " " for k in MERAK_KELIMELERI)


def kelime_sayisi(veri):
    return sum(len(str(c.get("tr", "")).split())
               for b in veri.get("bolumler", []) for c in b.get("cumleler", []))


def yeni_bicim_mi(veri):
    return "yayin" in veri or "mood" in veri


def kontrol(veri, dosya_adi=""):
    """(hatalar, uyarilar) döndürür. Eski biçimdeki senaryolar yalnızca
    temel yapı açısından denetlenir."""
    hatalar, uyarilar = [], []
    bolumler = veri.get("bolumler")
    if not isinstance(bolumler, list) or not bolumler:
        return ["'bolumler' boş ya da yok"], []
    for i, b in enumerate(bolumler, 1):
        if not str(b.get("arama", "")).strip():
            hatalar.append(f"{i}. bölümde 'arama' boş")
        cumleler = b.get("cumleler")
        if cumleler is None and str(b.get("metin", "")).strip():
            continue  # eski biçim
        if not isinstance(cumleler, list) or not cumleler:
            hatalar.append(f"{i}. bölümde 'cumleler' boş")
            continue
        for j, c in enumerate(cumleler, 1):
            for dil in DILLER:
                if not str((c or {}).get(dil, "")).strip():
                    hatalar.append(f"{i}. bölüm {j}. cümlede '{dil}' boş")

    if not yeni_bicim_mi(veri):
        uyarilar.append("eski senaryo biçimi (mood/yayin yok); efektler varsayılanla üretilir")
        return hatalar, uyarilar

    no = veri.get("seri_no")
    if not isinstance(no, int) or no < 0:
        hatalar.append("'seri_no' 0 ya da daha büyük bir tam sayı olmalı")
    if veri.get("mood") not in MOODLAR:
        hatalar.append(f"'mood' şunlardan biri olmalı: {', '.join(MOODLAR)}")
    if not str(veri.get("konu", "")).strip():
        hatalar.append("'konu' boş")

    for alan in ("kanca_yazisi", "sabit_yorum"):
        deger = veri.get(alan)
        if not isinstance(deger, dict):
            hatalar.append(f"'{alan}' en ve tr içeren bir nesne olmalı")
            continue
        for dil in DILLER:
            yazi = str(deger.get(dil, "")).strip()
            if not yazi:
                hatalar.append(f"'{alan}.{dil}' boş")
            elif alan == "kanca_yazisi" and not 3 <= len(yazi.split()) <= 5:
                hatalar.append(f"'kanca_yazisi.{dil}' 3-5 kelime olmalı: {yazi!r}")
            elif alan == "kanca_yazisi" and dil == "tr" and not acik_dongu_mu(yazi):
                uyarilar.append(f"'kanca_yazisi.tr' cevabı veren düz bir cümle gibi: {yazi!r}. "
                                "Soru, ünlem ya da yarım bilgi kullanın (\"Gerçekten var mı?\", "
                                "\"Ama asıl sürpriz: gözleri\"); düz cümleler TikTok'ta 90-120 izlenmede kaldı")
            elif alan == "sabit_yorum" and "?" not in yazi:
                hatalar.append(f"'sabit_yorum.{dil}' izleyiciye bir soru olmalı")

    yayin = veri.get("yayin")
    if not isinstance(yayin, dict):
        hatalar.append("'yayin' en ve tr içeren bir nesne olmalı")
    else:
        for dil in DILLER:
            y = yayin.get(dil) or {}
            baslik = str(y.get("baslik", "")).strip()
            if not baslik:
                hatalar.append(f"'yayin.{dil}.baslik' boş")
            elif len(baslik) > EN_FAZLA_BASLIK:
                hatalar.append(f"'yayin.{dil}.baslik' {len(baslik)} karakter; en fazla {EN_FAZLA_BASLIK}")
            if not str(y.get("aciklama", "")).strip():
                hatalar.append(f"'yayin.{dil}.aciklama' boş")
            etiketler = y.get("hashtagler")
            if not isinstance(etiketler, list) or not 3 <= len(etiketler) <= 5:
                hatalar.append(f"'yayin.{dil}.hashtagler' 3-5 hashtag olmalı")
            else:
                for h in etiketler:
                    if not re.fullmatch(r"#[^\s#]+", str(h)):
                        hatalar.append(f"geçersiz hashtag: {h!r}")
                    elif str(h).lower() in YASAK_HASHTAGLER:
                        hatalar.append(f"'{h}' dağıtım sağlamayan genel etiket; konuya özel etiket yaz")
                konu = [h for h in etiketler if str(h).lower() != "#shorts"]
                if len(konu) < 3:
                    hatalar.append(f"'yayin.{dil}.hashtagler' #shorts dışında en az 3 konu etiketi olmalı "
                                   "(hayvan, konu, kategori)")
    # Türkçe yayında İngilizce etiket: yabancı izleyici getirir, izlenme oranını düşürür
    if isinstance(yayin, dict):
        tr = [str(h) for h in (yayin.get("tr") or {}).get("hashtagler") or []]
        en = {str(h).lower() for h in (yayin.get("en") or {}).get("hashtagler") or []}
        for h in tr:
            if h.lower() in en and h.lower() != "#shorts" and not re.search(r"[çğıöşüÇĞİÖŞÜ]", h):
                hatalar.append(f"Türkçe hashtag listesinde İngilizce etiket var: {h} (Türkçe yaz ya da çıkar)")

    # İlk kare durdurucu: tek kelimelik vurgu + isteğe bağlı sarı ok
    vurgu = veri.get("vurgu")
    if vurgu is None:
        uyarilar.append("'vurgu' yok: ilk karede tek kelimelik dev yazı (ör. \"DEV!\") kaydırmayı azaltır")
    elif not isinstance(vurgu, dict):
        hatalar.append("'vurgu' en ve tr içeren bir nesne olmalı")
    else:
        for dil in DILLER:
            yazi = str(vurgu.get(dil, "")).strip()
            harf = re.sub(r"[^\w]", "", yazi)
            if not yazi:
                hatalar.append(f"'vurgu.{dil}' boş")
            elif len(yazi.split()) != 1 or not 2 <= len(harf) <= VURGU_EN_FAZLA:
                hatalar.append(f"'vurgu.{dil}' tek kelime ve en fazla {VURGU_EN_FAZLA} harf olmalı: {yazi!r}")
    ok = veri.get("ok")
    if ok is not None and str(ok).lower() not in OK_YONLERI:
        hatalar.append(f"'ok' şunlardan biri olmalı: {', '.join(OK_YONLERI)}")
    fmt = veri.get("format")
    if fmt is None:
        uyarilar.append(f"'format' yok ({', '.join(FORMATLAR)})")
    elif fmt not in FORMATLAR:
        hatalar.append(f"'format' şunlardan biri olmalı: {', '.join(FORMATLAR)}")
    elif fmt == "geri_sayim":
        kendi = [b for b in bolumler if str(b.get("hayvan", "")).strip()]
        if len(kendi) < 3:
            hatalar.append("geri_sayim formatında en az 3 bölümün kendi 'hayvan' alanı olmalı")

    hayvan = " ".join(str(veri.get("hayvan", "")).lower().split())
    if not hayvan:
        uyarilar.append("'hayvan' alanı yok (ör. \"greenland shark\"); görseller aramalardan tahmin edilir")
    else:
        for i, b in enumerate(bolumler, 1):
            # Bölümün kendi hayvanı varsa (geri sayım, karşılaştırma) arama onu içermeli
            bas = (" ".join(str(b.get("hayvan") or "").lower().split()) or hayvan).split()[-1]
            kok = bas[:-1] if bas.endswith("s") and not bas.endswith(("ss", "us")) else bas
            if kok not in str(b.get("arama", "")).lower():
                hatalar.append(f"{i}. bölümün 'arama'sında hayvanın adı ('{bas}') yok: {b.get('arama')!r}")

    if not veri.get("kaynaklar"):
        uyarilar.append("'kaynaklar' boş: bilgileri doğrulayan kaynak linkleri ekleyin")

    # Kapanış: döngü (loop). Video son bilgiyle biter; "Takip et" çağrısı ve kapanış sorusu
    # izleyiciyi kaydırtıyor (TikTok: çoğu 0:02'de gidiyor, ortalama %27 izlenme). Soru
    # sabit_yorum'a, takip çağrısı açıklamaya taşındı.
    tum = [c for b in bolumler for c in (b.get("cumleler") or [])]
    if tum:
        son = _sade(tum[-1].get("tr", ""))
        if son.startswith("takip et") or son in {_sade(k) for k in KAPANISLAR_TR}:
            uyarilar.append("son cümle takip çağrısı; video son bilgiyle (döngü cümlesiyle) bitmeli")
        if "?" in str(tum[-1].get("tr", "")):
            uyarilar.append("son cümle soru; soru sabit_yorum'a, video son bilgiyle bitmeli")

    sayi = kelime_sayisi(veri)
    if not KELIME_ARALIGI[0] <= sayi <= KELIME_ARALIGI[1]:
        hatalar.append(f"Türkçe metin {sayi} kelime; 25-30 sn için {HEDEF_KELIME[0]}-{HEDEF_KELIME[1]} kelime olmalı")
    elif not HEDEF_KELIME[0] <= sayi <= HEDEF_KELIME[1]:
        uyarilar.append(f"Türkçe metin {sayi} kelime; hedef {HEDEF_KELIME[0]}-{HEDEF_KELIME[1]}")

    if dosya_adi and Path(dosya_adi).name != "ornek.json":
        if not re.fullmatch(r"\d{3}-[a-z0-9-]+\.json", Path(dosya_adi).name):
            uyarilar.append("dosya adı 001-kucuk-harf-konu.json biçiminde olmalı")
    return hatalar, uyarilar


def main(yollar):
    if not yollar:
        print(__doc__)
        return 1
    kotu = False
    trendler = trend_basliklari()
    for yol in yollar:
        try:
            veri = json.loads(Path(yol).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            print(f"✗ {yol}: okunamadı: {e}")
            kotu = True
            continue
        hatalar, uyarilar = kontrol(veri, yol)
        hatalar += kopya_kontrol(veri, trendler)
        durum = "✗" if hatalar else "✓"
        print(f"{durum} {yol} ({kelime_sayisi(veri)} Türkçe kelime)")
        for h in hatalar:
            print(f"   HATA: {h}")
        for u in uyarilar:
            print(f"   uyarı: {u}")
        kotu = kotu or bool(hatalar)
    return 1 if kotu else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
