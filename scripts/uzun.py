#!/usr/bin/env python3
"""Uzun (yatay, 1920x1080) YouTube videosu üretir: Shorts konularından 8-10 dk derleme belgesel.

Senaryo: uzun/<no 3 hane>-<ad>.json (bkz. CLAUDE.md → "Uzun video"). Her bölüm bir hayvan /
bir taktik; bölümler genelde yayınlanmış Shorts konularının genişletilmiş hâlidir.

Shorts üreticisinin (uret.py) seslendirme, görüntü arama ve ses tasarımı parçalarını kullanır;
farkı: yatay görüntü, bölüm başına çok sahne (~6 sn'de bir değişir), bölüm başlık kartları,
Türkçe altyazı, YouTube bölüm zaman damgaları ve kapak görseli (kapak.jpg).

Çıktılar (cikti/): video.mp4, kapak.jpg, kareler.jpg (her sahneden bir kare, numaralı),
youtube.txt, meta.json, kalite.md

Kullanım:
  python scripts/uzun.py --senaryo uzun/001-avcilarin-taktikleri.json --cikti cikti --calisma calisma
"""
import argparse
import json
import math
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import uret as U  # noqa: E402
from ses import ses_tasarimi, muzik_sec, SesHatasi  # noqa: E402

GENISLIK, YUKSEKLIK, FPS = 1920, 1080, 30
U.GENISLIK, U.YUKSEKLIK = GENISLIK, YUKSEKLIK      # parca_olustur / arka plan yatay üretsin
# Uzun anlatımda bölüm aralarında daha uzun nefes
U.DURAKLAMA = {"kanca": 0.5, "soru": 0.7, "sahne": 1.1, "cumle": 0.35}

SAHNE_EN_AZ = 5.0       # sahne en az bu kadar sürer (sonra ilk cümle sonunda değişir)
SAHNE_EN_FAZLA = 9.0    # daha uzun sahne ikiye bölünür
EN_AZ_SURE = 490.0      # kalite: en az 8:10 (8 dk üstü = video ortası reklam; pay bırak)
ARKA_PLAN_SINIRI = 0.15 # kalite: sahnelerin en fazla %15'i görüntüsüz olabilir
BASLIK_SURE = 3.5       # bölüm başlık kartı süresi
MIN_VIDEO_GENISLIK = 1280
SERI_ADI = "Merak Kutusu"

ALTYAZI_BOYUT, BASLIK_BOYUT = 58, 104
ALTYAZI_SATIR = 64      # bir altyazı satırında en fazla karakter (2 satır = 128)


def hata(m):
    print(f"::error::{m}", file=sys.stderr)
    sys.exit(1)


# ---------------------------------------------------------------- senaryo

def senaryo_oku(yol):
    yol = Path(yol)
    if not yol.is_file():
        aday = Path("uzun") / (re.sub(r"\.json$", "", yol.name, flags=re.I) + ".json")
        if not aday.is_file():
            hata(f"uzun senaryo bulunamadı: {yol}")
        yol = aday
    veri = json.loads(yol.read_text(encoding="utf-8"))
    veri["_dosya"], veri["_ad"] = str(yol), yol.stem
    for alan in ("konu", "baslik", "aciklama", "bolumler", "hashtagler"):
        if not veri.get(alan):
            hata(f"uzun senaryoda '{alan}' eksik")
    if len(veri["bolumler"]) < 3:
        hata("en az 3 bölüm gerekli (YouTube bölüm işaretleri için)")
    for i, b in enumerate(veri["bolumler"], 1):
        if not b.get("cumleler"):
            hata(f"{i}. bölümde cümle yok")
        if isinstance(b.get("arama"), str):
            b["arama"] = [b["arama"]]
        if not b.get("arama") or not b.get("hayvan"):
            hata(f"{i}. bölümde 'hayvan' ve 'arama' (liste) gerekli")
        for c in b["cumleler"]:
            if isinstance(c, str):
                continue
            if not str(c.get("tr", "")).strip():
                hata(f"{i}. bölümde boş cümle")
        b["cumleler"] = [{"tr": c} if isinstance(c, str) else c for c in b["cumleler"]]
    return veri


# ---------------------------------------------------------------- görüntü (yatay)

_ONBELLEK = {}
# Uzun video "vahşi doğa belgeseli": esaret/gösteri/insan görüntüsü kullanılmaz
ESARET = ("zoo", "aquarium", "pool", "visitor", "show", "captiv", "seaworld", "hand", "tourist",
          "people", "person", "child", "cage", "enclosure", "loro park", "marineland", "whale watching", "boat", "fungus", "fungi", "mushroom", "stinkhorn", "kite", "balloon", "toy", "festival", "cartoon", "drawing", "illustration", "statue", "sculpture", "plush", "costume", "food", "dried", "drying", "seafood", "dish", "market", "cooking", "restaurant", "grill", "cougar", "puma", "mountain lion")


# Reklam dostu (YouTube reklamveren kuralları): kan, yara, leş, ceset görüntüsü kullanılmaz
REKLAM_DISI = ("blood", "bloody", "carcass", "corpse", "dead", "gore", "wound", "injur", "meat",
               "slaughter", "butcher")


def _esaret_mi(etiketler, hayvan):
    t = str(etiketler).lower()
    return any(k in t and k not in hayvan for k in ESARET + REKLAM_DISI)


def _api(url, params, anahtar):
    k = (url, json.dumps(params, sort_keys=True))
    if k not in _ONBELLEK:
        _ONBELLEK[k] = U._api_get(url, params, None, anahtar)
    return _ONBELLEK[k]


def pixabay_yatay(anahtar, sorgu, hayvan=""):
    """Yatay video adayları (en az 1280 genişlik), sonra yatay fotoğraflar."""
    for s in U._sorgular(sorgu, hayvan):
        veri = _api(U.PIXABAY_VIDEO, {"key": anahtar, "q": s, "per_page": 50,
                                      "safesearch": "true"}, anahtar)
        adaylar = []
        for v in veri.get("hits", []):
            puan = U.ilgili_mi(v.get("tags", ""), hayvan)
            if not puan or not U._uygun_mu(v) or _esaret_mi(v.get("tags", ""), hayvan):
                continue
            boyutlar = [b for b in (v.get("videos") or {}).values()
                        if b.get("url") and (b.get("width") or 0) >= MIN_VIDEO_GENISLIK
                        and b["width"] > (b.get("height") or 0)
                        and (b.get("size") or 0) <= U.EN_BUYUK_VIDEO]
            if not boyutlar:
                continue
            boyutlar.sort(key=lambda b: abs(b["width"] - GENISLIK))
            U.ETIKET_KAYDI[("pixabay-v", v.get("id"))] = v.get("tags", "")
            adaylar.append((puan, v.get("duration") or 0, ("video", boyutlar[0]["url"], ("pixabay-v", v.get("id")))))
        # tam ad önce, sonra uzun klipler (döngü ve tekrar daha az görünür)
        yield from (x[2] for x in sorted(adaylar, key=lambda x: (-x[0], -x[1])))
    for s in U._sorgular(sorgu, hayvan):
        veri = _api(U.PIXABAY_FOTO, {"key": anahtar, "q": s, "image_type": "photo",
                                     "orientation": "horizontal", "min_width": 1600,
                                     "per_page": 50, "safesearch": "true"}, anahtar)
        adaylar = []
        for p in veri.get("hits", []):
            puan = U.ilgili_mi(p.get("tags", ""), hayvan)
            url = p.get("largeImageURL")
            ilk = str(p.get("tags", "")).split(",")[0].strip().lower()
            # fotoğrafta ilk etiket hayvanın kendisi olmalı (uçurtma, kurutulmuş ahtapot vb. elenir)
            if hayvan.split()[-1] not in ilk:
                continue
            if puan and url and U._uygun_mu(p) and not _esaret_mi(p.get("tags", ""), hayvan):
                U.ETIKET_KAYDI[("pixabay-f", p.get("id"))] = p.get("tags", "")
                adaylar.append((puan, ("foto", url, ("pixabay-f", p.get("id")))))
        yield from (x[1] for x in sorted(adaylar, key=lambda x: -x[0]))


# ---------------------------------------------------------------- zamanlama

def cumle_zamanlari(veri, kelimeler, cumleler):
    for c in cumleler:
        c["kelimeler"] = [k for k in kelimeler if c["bas"] <= k[2] < c["son"]]
    onceki = 0.0
    for c in cumleler:
        if c["kelimeler"]:
            c["t0"], c["t1"] = c["kelimeler"][0][0], c["kelimeler"][-1][1]
        else:  # çok nadir: kelime zamanı yoksa öncekinin hemen arkası
            c["t0"], c["t1"] = onceki, onceki + 1.0
        onceki = c["t1"]


def sahneleri_planla(veri, cumleler, toplam):
    """[(bas, bit, bolum_no)] — sahneler cümle aralarında değişir, bölüm başında her zaman."""
    bolum_sayisi = len(veri["bolumler"])
    # cümleler arası kesme noktaları (iki cümlenin arasındaki sessizliğin ortası)
    kesmeler = []
    for a, b in zip(cumleler, cumleler[1:]):
        kesmeler.append(((a["t1"] + b["t0"]) / 2, b["bolum"] != a["bolum"], b["bolum"]))
    sahneler, bas, bolum = [], 0.0, 0
    for an, yeni_bolum, b_no in kesmeler:
        if yeni_bolum or an - bas >= SAHNE_EN_AZ:
            sahneler.append([bas, an, bolum])
            bas, bolum = an, b_no
    sahneler.append([bas, toplam, bolum])
    # çok uzun sahneleri böl
    sonuc = []
    for b0, b1, no in sahneler:
        parca = max(1, math.ceil((b1 - b0) / SAHNE_EN_FAZLA))
        adim = (b1 - b0) / parca
        for k in range(parca):
            sonuc.append((b0 + k * adim, b0 + (k + 1) * adim, no))
    assert {s[2] for s in sonuc} == set(range(bolum_sayisi)), "her bölümün en az bir sahnesi olmalı"
    return sonuc


def bolum_baslangiclari(sahneler):
    bas = {}
    for b0, _, no in sahneler:
        bas.setdefault(no, b0)
    return [bas[i] for i in sorted(bas)]


# ---------------------------------------------------------------- altyazı

def _ass_basligi():
    f = U.FONT_ADI
    return (
        "[Script Info]\nScriptType: v4.00+\n"
        f"PlayResX: {GENISLIK}\nPlayResY: {YUKSEKLIK}\nWrapStyle: 0\nScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, "
        "Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Alt,{f},{ALTYAZI_BOYUT},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,"
        "1,0,0,0,100,100,0,0,1,4,1,2,220,220,70,1\n"
        f"Style: Baslik,{f},{BASLIK_BOYUT},&H0000E1FF,&H00FFFFFF,&H00000000,&H80000000,"
        "1,0,0,0,100,100,1,0,1,7,2,8,120,120,110,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    )


def _parcala(metin):
    """Cümleyi en fazla 2 satırlık (≈128 karakter) parçalara böler."""
    kel = metin.split()
    parcalar, simdiki = [], []
    for k in kel:
        if simdiki and len(" ".join(simdiki + [k])) > ALTYAZI_SATIR * 2 - 8:
            parcalar.append(simdiki)
            simdiki = []
        simdiki.append(k)
    if simdiki:
        parcalar.append(simdiki)
    return [" ".join(p) for p in parcalar]


def altyazi_yaz(veri, metin, cumleler, bolum_bas, yol):
    satirlar = [_ass_basligi()]
    for c in cumleler:
        parcalar = _parcala(metin[c["bas"]:c["son"]])
        if len(parcalar) == 1:
            zamanlar = [(c["t0"], c["t1"])]
        else:
            # parçaların kelime sayısına göre zaman
            sayilar = [len(p.split()) for p in parcalar]
            toplam = sum(sayilar)
            t, zamanlar = c["t0"], []
            for s in sayilar:
                d = (c["t1"] - c["t0"]) * s / toplam
                zamanlar.append((t, t + d))
                t += d
        for p, (a, b) in zip(parcalar, zamanlar):
            satirlar.append(f"Dialogue: 0,{U._ass_zaman(a)},{U._ass_zaman(b + 0.15)},Alt,,0,0,0,,"
                            f"{U._ass_kacis(p)}\n")
    for i, b in enumerate(veri["bolumler"]):
        baslik = str(b.get("baslik") or "").strip()
        if not baslik:
            continue
        a = bolum_bas[i] + 0.2
        satirlar.append(f"Dialogue: 1,{U._ass_zaman(a)},{U._ass_zaman(a + BASLIK_SURE)},Baslik,,0,0,0,,"
                        f"{{\\fad(350,400)}}{U._ass_kacis(U.buyuk_harf(baslik, 'tr'))}\n")
    Path(yol).write_text("".join(satirlar), encoding="utf-8")


# ---------------------------------------------------------------- kapak ve kareler

def _font(boyut):
    from PIL import ImageFont
    return ImageFont.truetype(U.FONT_DOSYASI, boyut)


def kapak_yap(kare_yolu, yazi, hedef):
    """1280x720 YouTube kapağı: kare + alt kısım karartma + dev sarı yazı (siyah kenarlık)."""
    from PIL import Image, ImageDraw
    im = Image.open(kare_yolu).convert("RGB").resize((1280, 720))
    kat = Image.new("L", (1280, 720), 0)
    d = ImageDraw.Draw(kat)
    for y in range(300, 720):
        d.line([(0, y), (1280, y)], fill=int(200 * (y - 300) / 420))
    im = Image.composite(Image.new("RGB", im.size, (0, 0, 0)), im, kat)
    yazi = U.buyuk_harf(yazi, "tr")
    kel = yazi.split()
    # en fazla 2 satır, genişliğe sığana kadar küçült
    satirlar = [yazi] if len(kel) < 3 else [" ".join(kel[:len(kel) // 2 + len(kel) % 2]), " ".join(kel[len(kel) // 2 + len(kel) % 2:])]
    boyut = 150
    while boyut > 60:
        f = _font(boyut)
        if all(f.getlength(s) <= 1180 for s in satirlar):
            break
        boyut -= 6
    f = _font(boyut)
    d = ImageDraw.Draw(im)
    y = 700 - len(satirlar) * (boyut + 10)
    for s in satirlar:
        w = f.getlength(s)
        d.text(((1280 - w) / 2, y), s, font=f, fill=(255, 225, 0), stroke_width=max(6, boyut // 14),
               stroke_fill=(0, 0, 0))
        y += boyut + 10
    im.save(hedef, quality=90)


def kareler_yap(parcalar, sahneler, hedef, calisma):
    """Her sahneden bir kare (numaralı), 8 sütun — görsel kontrol için."""
    from PIL import Image, ImageDraw
    w, h, sutun = 320, 180, 8
    satir = (len(parcalar) + sutun - 1) // sutun
    tuval = Image.new("RGB", (w * sutun, h * satir), (20, 20, 20))
    f = _font(26)
    for i, (p, (b0, b1, no)) in enumerate(zip(parcalar, sahneler)):
        kare = Path(calisma) / f"kare_{i:03d}.jpg"
        try:
            U.calistir(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{(b1 - b0) / 2:.2f}", "-i", str(p),
                        "-frames:v", "1", "-vf", f"scale={w}:{h}", str(kare)])
            im = Image.open(kare).convert("RGB")
        except Exception:  # noqa: BLE001
            im = Image.new("RGB", (w, h), (80, 0, 0))
        d = ImageDraw.Draw(im)
        d.text((8, 4), f"{i + 1} · B{no + 1}", font=f, fill=(255, 255, 0), stroke_width=3, stroke_fill=(0, 0, 0))
        tuval.paste(im, ((i % sutun) * w, (i // sutun) * h))
    tuval.save(hedef, quality=85)


# ---------------------------------------------------------------- yayın metni

def _zd(sn):
    sn = int(sn)
    return f"{sn // 60}:{sn % 60:02d}" if sn < 3600 else f"{sn // 3600}:{sn % 3600 // 60:02d}:{sn % 60:02d}"


def youtube_metni(veri, bolum_bas, kaynak_adlari, muzik_atif):
    bolum_satirlari = []
    for i, b in enumerate(veri["bolumler"]):
        ad = str(b.get("bolum_adi") or b.get("baslik") or ("Giriş" if i == 0 else f"Bölüm {i}")).strip()
        bolum_satirlari.append(f"{_zd(0 if i == 0 else bolum_bas[i])} {ad}")
    hashtag = [h if h.startswith("#") else f"#{h}" for h in veri["hashtagler"]][:3]
    aciklama = (f"{veri['aciklama'].strip()}\n\n"
                f"{chr(10).join(bolum_satirlari)}\n\n"
                f"{SERI_ADI} · Vahşi Gerçekler belgesel serisi. Kısa videolar için kanalımızın Shorts sekmesine göz atın.\n\n"
                f"{' '.join(hashtag)}")
    if veri.get("kaynaklar"):
        aciklama += "\n\nKaynaklar:\n" + "\n".join(f"- {k}" for k in veri["kaynaklar"])
    if kaynak_adlari:
        aciklama += f"\n\nGörüntüler: {', '.join(kaynak_adlari)}"
    if muzik_atif:
        aciklama += f"\nMüzik: {muzik_atif}"
    etiketler = veri.get("etiketler") or [h.lstrip("#") for h in veri["hashtagler"]]
    return veri["baslik"][:100], aciklama[:4900], etiketler


# ---------------------------------------------------------------- ana akış

def uret(args):
    veri = senaryo_oku(args.senaryo)
    cikti, calisma = Path(args.cikti), Path(args.calisma)
    cikti.mkdir(parents=True, exist_ok=True)
    calisma.mkdir(parents=True, exist_ok=True)
    mood = veri.get("mood") or "epic"
    bolumler = veri["bolumler"]

    metin, _, cumleler = U.tam_metin_ve_konumlar(bolumler, "tr")
    print(f"Uzun senaryo: {veri['_dosya']} — {len(bolumler)} bölüm, {len(metin.split())} kelime")

    # 1. Seslendirme
    wav = calisma / "ses.wav"
    sinirlar = U.seslendir(bolumler, U.SESLER[args.ses], wav, calisma, args.hiz, args.ton)
    ses_suresi = U.sure_olc(wav)
    toplam = ses_suresi + 2.5
    print(f"Ses süresi: {ses_suresi / 60:.1f} dk")
    kelimeler = U.kelimeleri_cikar(metin, sinirlar)
    cumle_zamanlari(veri, kelimeler, cumleler)

    # 2. Sahneler
    sahneler = sahneleri_planla(veri, cumleler, toplam)
    bolum_bas = bolum_baslangiclari(sahneler)
    print(f"Sahne: {len(sahneler)}")

    # 3. Görüntüler
    anahtar = os.environ.get("PIXABAY_API_KEY", "").strip()
    kaynaklar = [["Pixabay", anahtar, pixabay_yatay]] if anahtar else []
    if not anahtar:
        U.uyari("PIXABAY_API_KEY yok; sahneler hareketli arka planla üretilecek")
    kullanilan = set()
    # Önceki uzun videolarda kullanılan görüntüler tekrar kullanılmaz ("tekrar kullanılan içerik")
    defter = Path(args.defter)
    if defter.is_file():
        for satir in defter.read_text(encoding="utf-8").splitlines():
            try:
                k = json.loads(satir)
            except ValueError:
                continue
            if k.get("ad") == veri["_ad"]:
                continue
            for h in k.get("kimlik") or []:
                tur_, _, no_ = str(h).rpartition("-")
                if tur_ and no_:
                    kullanilan.add((tur_, int(no_) if no_.isdigit() else no_))
        print(f"Önceki uzun videolardan hariç: {len(kullanilan)} görüntü")
    for h in veri.get("haric") or []:
        tur_, _, no_ = str(h).rpartition("-")
        if tur_ and no_:
            kullanilan.add((tur_, int(no_) if no_.isdigit() else no_))
    bulunan, bolum_sayaci = [], {}
    for i, (b0, b1, no) in enumerate(sahneler):
        b = bolumler[no]
        k = bolum_sayaci.get(no, 0)
        bolum_sayaci[no] = k + 1
        sorgu = b["arama"][k % len(b["arama"])]
        hayvan = " ".join(str(b["hayvan"]).lower().split())
        if kaynaklar:
            bulunan.append(U.medya_bul_indir(kaynaklar, sorgu, calisma, i, kullanilan, hayvan))
        else:
            bulunan.append(("arka_plan", None, None))
    # Görüntüsüz sahne: aynı bölümün başka bir görüntüsü, farklı bir anından
    arka_plan_sayisi = 0
    parcalar, kaynak_adlari = [], []
    for i, (b0, b1, no) in enumerate(sahneler):
        tur, kaynak, ad = bulunan[i]
        baslangic = 0.0
        if tur == "arka_plan":
            ayni = [x for j, x in enumerate(bulunan) if x[0] != "arka_plan" and sahneler[j][2] == no]
            if ayni:
                tur, kaynak, ad = ayni[i % len(ayni)]
                baslangic = 3.0 + 2.7 * i
            else:
                arka_plan_sayisi += 1
        parca = calisma / f"parca_{i:03d}.mp4"
        try:
            U.parca_olustur(tur, kaynak, max(0.5, b1 - b0), parca, i, baslangic=baslangic)
        except U.KomutHatasi:
            U.uyari(f"{i + 1}. sahne işlenemedi; arka plan")
            U.arka_plan_olustur(i, max(0.5, b1 - b0), parca)
            arka_plan_sayisi += 1
            ad = None
        if ad and ad not in kaynak_adlari:
            kaynak_adlari.append(ad)
        parcalar.append(parca)
        print(f"Sahne {i + 1} (B{no + 1}) {b0:6.1f}-{b1:6.1f} → {ad or 'arka plan'} {tur}")
    (calisma / "liste.txt").write_text("".join(f"file '{p.resolve()}'\n" for p in parcalar), encoding="utf-8")

    # 4. Altyazı + bölüm kartları
    ass = calisma / "altyazi.ass"
    altyazi_yaz(veri, metin, cumleler, bolum_bas, ass)

    # 5. Ses
    gerilimler = []
    for i, b in enumerate(bolumler):
        if b.get("gerilim"):
            son = bolum_bas[i + 1] if i + 1 < len(bolum_bas) else toplam
            gerilimler.append((bolum_bas[i], son))
    secim = muzik_sec(mood, args.muzik_klasoru, int(veri.get("uzun_no") or 0) + 7)
    karisim = calisma / "karisim.wav"
    try:
        ses_tasarimi(wav, toplam, mood, [], bolum_bas[-1], gerilimler, karisim,
                     calisma / "ses", args.muzik_klasoru, secim)
    except SesHatasi as e:
        hata(f"ses tasarımı: {e}")

    # 6. Birleştir
    video = cikti / "video.mp4"
    girdiler, filtre = [], ["-vf", f"ass={ass}:fontsdir={U.FONT_DIZINI}", "-map", "0:v", "-map", "1:a"]
    if U.LOGO_DOSYASI.exists():
        girdiler = ["-i", str(U.LOGO_DOSYASI)]
        filtre = ["-filter_complex",
                  f"[2:v]scale=120:-1,format=rgba,colorchannelmixer=aa=0.8[l];"
                  f"[0:v][l]overlay=W-w-40:36[lv];[lv]ass={ass}:fontsdir={U.FONT_DIZINI}[v]",
                  "-map", "[v]", "-map", "1:a"]
    U.calistir(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                "-i", str(calisma / "liste.txt"), "-i", str(karisim), *girdiler, *filtre,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p",
                "-r", str(FPS), "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                "-t", f"{toplam:.3f}", "-movflags", "+faststart", str(video)])

    # 7. Kapak, kareler, yayın metni, kalite
    kapak_bolum = int(veri.get("kapak", {}).get("bolum", len(bolumler) - 1))
    kapak_sahne = next(i for i, s in enumerate(sahneler) if s[2] == kapak_bolum)
    kare = calisma / "kapak_kare.jpg"
    U.calistir(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1.0", "-i", str(parcalar[kapak_sahne]),
                "-frames:v", "1", str(kare)])
    kapak_yap(kare, veri.get("kapak", {}).get("yazi") or veri["konu"], cikti / "kapak.jpg")
    kareler_yap(parcalar, sahneler, cikti / "kareler.jpg", calisma)

    baslik, aciklama, etiketler = youtube_metni(veri, bolum_bas, kaynak_adlari, secim[1])
    sabit = str(veri.get("sabit_yorum") or "").strip()
    Path(cikti, "youtube.txt").write_text(
        f"BAŞLIK\n{baslik}\n\nAÇIKLAMA\n{aciklama}\n\nETİKETLER\n{', '.join(etiketler)}\n\n"
        f"SABİT YORUM\n{sabit}\n", encoding="utf-8")

    video_suresi = U.sure_olc(video)
    oran = arka_plan_sayisi / max(1, len(sahneler))
    sorunlar = []
    if video_suresi < EN_AZ_SURE:
        sorunlar.append(f"video çok kısa ({video_suresi / 60:.1f} dk; en az {EN_AZ_SURE / 60:.0f} dk)")
    if oran > ARKA_PLAN_SINIRI:
        sorunlar.append(f"görüntüsüz sahne oranı yüksek (%{oran * 100:.0f})")
    gecti = not sorunlar
    Path(cikti, "kalite.md").write_text(
        f"### Kalite: {'✅ geçti' if gecti else '❌ geçmedi'}\n\n"
        f"- Süre: {_zd(video_suresi)} · Sahne: {len(sahneler)} · Görüntüsüz: {arka_plan_sayisi}\n"
        + "".join(f"- ❌ {s}\n" for s in sorunlar), encoding="utf-8")

    no = veri.get("uzun_no")
    meta = {
        "tur": "uzun", "senaryo": veri["_dosya"], "ad": veri["_ad"], "uzun_no": no,
        "konu": veri["konu"], "release_adi": f"Uzun #{no} - {veri['konu']}",
        "video_suresi": round(video_suresi, 1), "sahne_sayisi": len(sahneler),
        "arka_plan_sahne": arka_plan_sayisi, "kalite_gecti": gecti, "sorunlar": sorunlar,
        "bolumler": [{"no": i + 1, "baslik": b.get("baslik", ""), "hayvan": b["hayvan"],
                      "bas": round(bolum_bas[i], 1)} for i, b in enumerate(bolumler)],
        "sahneler": [{"no": i + 1, "bolum": s[2] + 1, "bas": round(s[0], 1), "bit": round(s[1], 1)}
                     for i, s in enumerate(sahneler)],
        "secilen_gorseller": [{**x, "sahne": x.pop("bolum")} for x in U.SECILENLER],
        "youtube_baslik": baslik, "youtube_aciklama": aciklama, "etiketler": etiketler,
        "sabit_yorum": sabit, "muzik_atif": secim[1],
    }
    Path(cikti, "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Hazır: {video} ({_zd(video_suresi)}) — kalite {'geçti' if gecti else 'GEÇMEDİ'}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--senaryo", required=True)
    ap.add_argument("--ses", default="Ahmet", choices=list(U.SESLER))
    ap.add_argument("--hiz", default=U.ANLATICI_HIZ)
    ap.add_argument("--ton", default=U.ANLATICI_TON)
    ap.add_argument("--cikti", default="cikti")
    ap.add_argument("--calisma", default="calisma")
    ap.add_argument("--muzik-klasoru", default="assets/muzik")
    ap.add_argument("--defter", default="yayinlar/uzun_gorseller.jsonl",
                    help="önceki uzun videoların kullandığı görüntüler (tekrar kullanılmaz)")
    sys.exit(uret(ap.parse_args()))


if __name__ == "__main__":
    main()
