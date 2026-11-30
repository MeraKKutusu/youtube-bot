#!/usr/bin/env python3
"""Ses tasarımı: mood'a göre arka plan müziği, efektler, ducking ve -14 LUFS.

Efektler ffmpeg ile sentezlenir; telifli ses kullanılmaz. Müzik: `assets/muzik/<mood>.mp3`
varsa o, yoksa `assets/muzik/<mood>/` altındaki lisanslı parçalar (CC BY 4.0, atıf
`lisans.json`'dan açıklamaya eklenir), o da yoksa sentez.

  Müzik     : mood'a göre (tense / mysterious / fun / epic), konuşma sırasında
              sidechain kompresörle otomatik kısılır
  Vurgu     : videonun başında (kancada) derin bir "boom"
  Uğultu    : tense/mysterious mood'da tüm video boyunca, diğerlerinde
              "gerilim": true işaretli bölümlerde alçak uğultu
  Yükselen  : kapanış bölümünde yükselen ses (riser)
  Anlatıcı  : konuşmaya hafif bas, sıkıştırma ve kısa yankı (belgesel tonu)
  Seviye    : iki geçişli loudnorm ile yaklaşık -14 LUFS, en fazla -1.5 dBTP

Deneme:
  python scripts/ses.py --konusma ses.mp3 --mood tense --sure 35 \
      --gecis 5.2 --gecis 12.8 --kapanis 30 --cikti mix.wav
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

MOODLAR = ("tense", "mysterious", "fun", "epic")
ORNEKLEME = 44100
SENTEZ_ORNEKLEME = 22050   # müzik sentezi daha hızlı olsun diye
HEDEF_LUFS = -14.0
HEDEF_TP = -1.5
MUZIK_UZANTILARI = (".mp3", ".wav", ".m4a", ".ogg")

# Seviyeler (müzik önce -20 LUFS'a getirilir, sonra bu çarpanla karışır)
# Yatak içindeki göreli seviyeler; yatağın toplam seviyesi her videoda konuşmaya göre
# otomatik ayarlanır (YATAK_FARKI).
SEVIYE = {"muzik": 1.0, "vurgu": 1.6, "ugultu": 0.45, "yukselen": 0.8}
YATAK_FARKI = 12.0   # müzik+efekt yatağı, anlatıcının kaç LU altında dursun

# Belgesel anlatıcısı tonu: göğüs sesini öne çıkaran hafif bas, dengeli sıkıştırma,
# çok kısa oda yankısı. Konuşmanın anlaşılırlığını bozmayacak kadar hafif.
ANLATICI_FILTRESI = ("highpass=f=70,bass=g=2.5:f=130:w=0.8,equalizer=f=3200:t=q:w=1.2:g=1.5,"
                     "acompressor=threshold=0.08:ratio=3:attack=8:release=180:makeup=1.6,"
                     "aecho=0.9:0.5:35:0.12")


class SesHatasi(RuntimeError):
    pass


def _calistir(komut):
    s = subprocess.run(komut, capture_output=True, text=True)
    if s.returncode != 0:
        print(s.stderr[-3000:], file=sys.stderr)
        raise SesHatasi(f"ffmpeg başarısız oldu ({komut[-1]})")
    return s


def _aeval(ifade, sure, hedef, filtre="", orneklem=ORNEKLEME):
    """aevalsrc ifadesini sure saniyelik mono wav olarak üretir."""
    kaynak = f"aevalsrc=exprs='{ifade}':s={orneklem}:d={sure:.3f}"
    komut = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", kaynak]
    zincir = ",".join(x for x in (filtre, f"aresample={ORNEKLEME}") if x)
    komut += ["-af", zincir, "-ac", "1", str(hedef)]
    _calistir(komut)
    return hedef


# ---------------------------------------------------------------- müzik

def _sin(f, faz="t"):
    return f"sin(2*PI*{f}*{faz})"


def _zengin(f, faz="t"):
    """Biraz armonikli ton (düz sinüsten daha dolgun)."""
    return f"({_sin(f, faz)}+0.4*{_sin(2 * f, faz)}+0.15*{_sin(3 * f, faz)})"


def _akor_dizisi(akorlar, bar, zengin=True, ust=0.6):
    """Her akor bar saniye çalar; akor sınırlarında genlik sıfıra iner (tık olmaz)."""
    n = len(akorlar)
    terimler = []
    for i, akor in enumerate(akorlar):
        tonlar = "+".join((_zengin(f) if zengin else _sin(f)) for f in akor)
        terimler.append(f"eq(mod(floor(t/{bar}),{n}),{i})*({tonlar})/{len(akor)}")
    zarf = f"pow(sin(PI*mod(t,{bar})/{bar}),{ust})"
    return f"({'+'.join(terimler)})*{zarf}"


def _vurus(periyot, kayma=0.0, frek=45, egim=30, sonum=8, guc=1.0):
    """Davul benzeri alçak vuruş: her periyotta bir, frekansı hızla düşen sinüs."""
    u = f"mod(t-{kayma},{periyot})" if kayma else f"mod(t,{periyot})"
    kosul = f"gte(t,{kayma})*" if kayma else ""
    return (f"{kosul}{guc}*sin(2*PI*({frek}+{frek * 1.6}*exp(-{u}*{egim}))*{u})"
            f"*exp(-{u}*{sonum})")


def _secimli_frekans(adim, notalar_listesi, grup):
    """adim: o anki nota indeksi ifadesi; notalar_listesi: akor başına nota listesi."""
    terimler = []
    for ai, notalar in enumerate(notalar_listesi):
        for ni, f in enumerate(notalar):
            terimler.append(
                f"eq(mod(floor({adim}/{grup}),{len(notalar_listesi)}),{ai})"
                f"*eq(mod({adim},{len(notalar)}),{ni})*{f}")
    return "(" + "+".join(terimler) + ")"


def muzik_ifadesi(mood):
    """(aevalsrc ifadesi, ek filtre) döndürür."""
    if mood == "tense":
        drone = (f"({_zengin(55)}+0.8*{_sin(82.41)}+0.5*{_sin(110)}+0.35*{_sin(116.54)})"
                 f"*(0.75+0.25*sin(2*PI*0.4*t))*0.35")
        kalp = (_vurus(0.8, frek=40, egim=30, sonum=10, guc=0.9) + "+"
                + _vurus(0.8, kayma=0.22, frek=40, egim=30, sonum=10, guc=0.6))
        ince = f"0.04*{_sin(880)}*(0.5+0.5*sin(2*PI*5*t))"
        return f"{drone}+{kalp}+{ince}", "lowpass=f=1800,aecho=0.8:0.6:80|160:0.25|0.15"

    if mood == "mysterious":
        ped = _akor_dizisi([(110, 130.81, 164.81), (87.31, 130.81, 174.61),
                            (73.42, 110, 174.61), (82.41, 123.47, 164.81)], 4, ust=0.5)
        u = "mod(t,2)"
        can_f = "(eq(mod(floor(t/2),4),0)*1318.5+eq(mod(floor(t/2),4),1)*1046.5" \
                "+eq(mod(floor(t/2),4),2)*1174.7+eq(mod(floor(t/2),4),3)*987.77)"
        can = f"0.22*sin(2*PI*{can_f}*{u})*exp(-{u}*2.5)"
        return f"0.8*{ped}+{can}", "lowpass=f=2600,aecho=0.8:0.7:120|240:0.35|0.25"

    if mood == "fun":
        adim_s = 0.2
        akorlar = [(523.25, 659.25, 783.99, 1046.5), (523.25, 698.46, 880, 1046.5),
                   (493.88, 587.33, 783.99, 987.77), (523.25, 659.25, 783.99, 1046.5)]
        adim = f"floor(t/{adim_s})"
        frek = _secimli_frekans(adim, akorlar, 8)
        u = f"mod(t,{adim_s})"
        pluck = f"0.45*(sin(2*PI*{frek}*{u})+0.3*sin(4*PI*{frek}*{u}))*exp(-{u}*16)*(1-exp(-{u}*300))"
        kokler = "(eq(mod(floor(t/1.6),4),0)*130.81+eq(mod(floor(t/1.6),4),1)*174.61" \
                 "+eq(mod(floor(t/1.6),4),2)*196+eq(mod(floor(t/1.6),4),3)*130.81)"
        ub = "mod(t,0.4)"
        bas = f"0.5*sin(2*PI*{kokler}*{ub})*exp(-{ub}*5)*(1-exp(-{ub}*200))"
        zil = "0.12*(random(0)*2-1)*exp(-mod(t+0.2,0.4)*55)"
        return f"{pluck}+{bas}+{zil}", "highpass=f=60,lowpass=f=7000,aecho=0.8:0.5:60:0.15"

    if mood == "epic":
        ped = _akor_dizisi([(73.42, 110, 146.83), (58.27, 87.31, 116.54),
                            (87.31, 130.81, 174.61), (65.41, 98, 130.81)], 2.4, ust=0.35)
        davul = _vurus(0.6, frek=48, egim=28, sonum=7, guc=0.9)
        taiko = _vurus(2.4, frek=60, egim=18, sonum=4, guc=0.8)
        return f"0.75*{ped}+{davul}+{taiko}", "lowpass=f=3200,aecho=0.8:0.6:90|180:0.3|0.2"

    raise ValueError(f"bilinmeyen mood: {mood}")


def muzik_dosyasi_bul(mood, klasor="assets/muzik"):
    for uzanti in MUZIK_UZANTILARI:
        yol = Path(klasor) / f"{mood}{uzanti}"
        if yol.is_file():
            return yol
    return None


def muzik_sec(mood, klasor="assets/muzik", tohum=0):
    """Mood'a uygun müziği seçer: (yol, atıf, başlangıç sn) ya da (None, None, 0).

    Öncelik: assets/muzik/<mood>.mp3 (elle konan tek dosya) > assets/muzik/<mood>/ altındaki
    lisanslı parçalar (scripts/muzik_indir.py). Birden çok parça varsa tohum (seri no) ile
    sırayla döner; başlangıç noktası da her videoda değişir (şablon görüntüsü olmasın).
    """
    if mood not in MOODLAR:
        mood = "mysterious"
    tek = muzik_dosyasi_bul(mood, klasor)
    if tek:
        return tek, None, 0.0
    lisans_yolu = Path(klasor) / "lisans.json"
    try:
        lisans = json.loads(lisans_yolu.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        lisans = {}
    adaylar = sorted(p for p in (Path(klasor) / mood).glob("*")
                     if p.suffix.lower() in MUZIK_UZANTILARI and p.is_file())
    if not adaylar:
        return None, None, 0.0
    tohum = int(tohum or 0)
    yol = adaylar[tohum % len(adaylar)]
    bilgi = next((v for k, v in lisans.items() if Path(k).name == yol.name), {})
    atif = bilgi.get("atif")
    sure = float(bilgi.get("sure") or 0)
    # Girişteki sessiz/ince kısmı atla; her videoda farklı bir noktadan başla
    baslangic = 0.0
    if sure > 60:
        baslangic = min(sure * 0.12 + (tohum // max(1, len(adaylar))) % 4 * 10, sure - 45)
    return yol, atif, max(0.0, baslangic)


def muzik_uret(mood, sure, hedef, klasor="assets/muzik", secim=None):
    """sure saniyelik, -20 LUFS civarına getirilmiş arka plan müziği üretir.

    secim: muzik_sec() sonucu (yol, atıf, başlangıç); verilmezse klasörden ilk uygun dosya.
    """
    sure_ek = sure + 1.0
    hazir, _, baslangic = secim if secim else muzik_sec(mood, klasor)
    ara = Path(hedef).with_suffix(".ham.wav")
    if hazir:
        print(f"Müzik: {hazir} ({baslangic:.0f}. sn'den, döngü)")
        _calistir(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1",
                   "-ss", f"{baslangic:.2f}", "-i", str(hazir),
                   "-t", f"{sure_ek:.3f}", "-ac", "1", "-ar", str(ORNEKLEME), str(ara)])
    else:
        print(f"Müzik: '{mood}' mood'u için sentez")
        ifade, filtre = muzik_ifadesi(mood)
        _aeval(ifade, sure_ek, ara, filtre, orneklem=SENTEZ_ORNEKLEME)
    _calistir(["ffmpeg", "-y", "-loglevel", "error", "-i", str(ara), "-af",
               f"afade=t=in:d=0.6,afade=t=out:st={max(0.0, sure - 1.5):.3f}:d=1.5,"
               f"loudnorm=I=-20:TP=-3:LRA=11,aresample={ORNEKLEME}",
               "-ac", "1", str(hedef)])
    return hedef


# ---------------------------------------------------------------- efektler

def vurgu_uret(hedef):
    ifade = ("0.9*sin(2*PI*(38+140*exp(-t*16))*t)*exp(-t*3)"
             "+0.35*(random(0)*2-1)*exp(-t*25)")
    return _aeval(ifade, 1.6, hedef, "lowpass=f=4000")


def ugultu_uret(sure, hedef):
    ifade = (f"({_sin(41.2)}+0.6*{_sin(61.74)}+0.3*{_sin(82.41)})"
             f"*(0.7+0.3*sin(2*PI*0.3*t))*0.6")
    sonu = max(0.0, sure - 1.0)
    return _aeval(ifade, sure, hedef,
                  f"lowpass=f=260,afade=t=in:d={min(1.0, sure / 3):.2f},"
                  f"afade=t=out:st={sonu:.3f}:d={min(1.0, sure / 3):.2f}")


def yukselen_uret(sure, hedef):
    ifade = (f"0.6*sin(2*PI*(200*t+700*t*t/(2*{sure})))*pow(t/{sure},2)"
             f"+0.25*(random(0)*2-1)*pow(t/{sure},3)")
    return _aeval(ifade, sure, hedef,
                  f"highpass=f=150,afade=t=out:st={max(0.0, sure - 0.2):.3f}:d=0.2")


# ---------------------------------------------------------------- karışım

def _aralik_birlestir(araliklar):
    sonuc = []
    for a, b in sorted(araliklar):
        if b - a < 0.5:
            continue
        if sonuc and a <= sonuc[-1][1] + 0.3:
            sonuc[-1][1] = max(sonuc[-1][1], b)
        else:
            sonuc.append([a, b])
    return sonuc


def loudnorm_olc(yol, hedef_i=HEDEF_LUFS, hedef_tp=HEDEF_TP):
    s = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(yol), "-af",
                        f"loudnorm=I={hedef_i}:TP={hedef_tp}:LRA=11:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    eslesme = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", s.stderr, re.S)
    if not eslesme:
        print(s.stderr[-2000:], file=sys.stderr)
        raise SesHatasi("loudnorm ölçümü okunamadı")
    return json.loads(eslesme.group(0))


def normalize_et(giris, hedef):
    olcum = loudnorm_olc(giris)
    filtre = (f"loudnorm=I={HEDEF_LUFS}:TP={HEDEF_TP}:LRA=11"
              f":measured_I={olcum['input_i']}:measured_TP={olcum['input_tp']}"
              f":measured_LRA={olcum['input_lra']}:measured_thresh={olcum['input_thresh']}"
              f":offset={olcum['target_offset']}:linear=true,aresample=48000")
    _calistir(["ffmpeg", "-y", "-loglevel", "error", "-i", str(giris), "-af", filtre,
               "-ac", "2", "-c:a", "pcm_s16le", str(hedef)])
    return hedef


def ses_tasarimi(konusma, sure, mood, gecisler, kapanis, gerilimler, hedef, calisma,
                 muzik_klasoru="assets/muzik", muzik_secimi=None):
    """Konuşmayı müzik ve efektlerle karıştırıp -14 LUFS'a getirilmiş wav yazar.

    gecisler  : sahne geçiş zamanları (sn); şimdilik efekt çalmaz (whoosh kaldırıldı)
    kapanis   : kapanış bölümünün başladığı an (sn) -> yükselen ses
    gerilimler: [(başlangıç, bitiş)] alçak uğultu aralıkları
    """
    if mood not in MOODLAR:
        mood = "mysterious"
    calisma = Path(calisma)
    calisma.mkdir(parents=True, exist_ok=True)

    def _stem(girdiler, zincirler, cikis, yol):
        komut = ["ffmpeg", "-y", "-loglevel", "error"]
        for g in girdiler:
            komut += ["-i", str(g)]
        komut += ["-filter_complex", ";".join(zincirler), "-map", f"[{cikis}]",
                  "-t", f"{sure:.3f}", "-c:a", "pcm_s16le", str(yol)]
        _calistir(komut)
        return yol

    # 1) Anlatıcı sesi (tek başına)
    ses = _stem([konusma], [f"[0:a]aresample={ORNEKLEME},{ANLATICI_FILTRESI},"
                            f"aformat=sample_fmts=fltp:channel_layouts=stereo,"
                            f"apad=whole_dur={sure:.3f}[s]"], "s", calisma / "stem_ses.wav")

    # 2) Yatak: müzik + uğultu (konuşmada kısılır) + vurgu + yükselen ses
    girdiler = [ses]
    zincirler = [f"[0:a]aformat=sample_fmts=fltp:channel_layouts=stereo[yan]"]
    alt_yatak, efektler = [], []

    def ekle(yol, seviye, gecikme=0.0):
        i = len(girdiler)
        girdiler.append(yol)
        ms = max(0, int(round(gecikme * 1000)))
        zincirler.append(f"[{i}:a]aresample={ORNEKLEME},aformat=sample_fmts=fltp:"
                         f"channel_layouts=stereo,adelay=delays={ms}:all=1,"
                         f"apad=whole_dur={sure:.3f},volume={seviye}[e{i}]")
        return f"[e{i}]"

    muzik = muzik_uret(mood, sure, calisma / "muzik.wav", muzik_klasoru, muzik_secimi)
    alt_yatak.append(ekle(muzik, SEVIYE["muzik"]))
    if mood in ("tense", "mysterious"):
        gerilimler = list(gerilimler) + [(0.0, sure)]
    for j, (a, b) in enumerate(_aralik_birlestir([(max(0, a), min(sure, b)) for a, b in gerilimler])):
        alt_yatak.append(ekle(ugultu_uret(b - a, calisma / f"ugultu_{j}.wav"), SEVIYE["ugultu"], a))
    efektler.append(ekle(vurgu_uret(calisma / "vurgu.wav"), SEVIYE["vurgu"]))
    if kapanis is not None and kapanis < sure - 1.0:
        uzunluk = min(3.5, sure - kapanis - 0.2)
        efektler.append(ekle(yukselen_uret(uzunluk, calisma / "yukselen.wav"),
                             SEVIYE["yukselen"], sure - 0.2 - uzunluk))
    # Müzik ve uğultu: konuşmaya yer açmak için alçak frekanslar hafifçe kısılır,
    # konuşma sırasında sidechain ile bastırılır.
    zincirler.append(f"{''.join(alt_yatak)}amix=inputs={len(alt_yatak)}:normalize=0:duration=first,"
                     f"highpass=f=45,bass=g=-5:f=160:w=0.9[bus]")
    zincirler.append("[bus][yan]sidechaincompress=threshold=0.015:ratio=8:attack=20:"
                     "release=500:makeup=1[bastir]")
    zincirler.append(f"[bastir]{''.join(efektler)}amix=inputs={1 + len(efektler)}:"
                     f"normalize=0:duration=first[yatak]")
    yatak = _stem(girdiler, zincirler, "yatak", calisma / "stem_yatak.wav")

    # 3) Denge: yatağın genel seviyesi konuşmanın YATAK_FARKI LU altında olsun
    ses_i = float(loudnorm_olc(ses)["input_i"])
    yatak_i = float(loudnorm_olc(yatak)["input_i"])
    if ses_i > -60 and yatak_i > -60:
        kazanc_db = (ses_i - YATAK_FARKI) - yatak_i
    else:
        kazanc_db = 0.0
    print(f"Denge: anlatıcı {ses_i:.1f} LUFS, yatak {yatak_i:.1f} LUFS "
          f"-> yatak {kazanc_db:+.1f} dB (hedef fark {YATAK_FARKI} LU)")

    ham = _stem([ses, yatak], [f"[1:a]volume={kazanc_db:.2f}dB[y]",
                               "[0:a][y]amix=inputs=2:normalize=0:duration=first,"
                               "alimiter=limit=0.9:level=disabled[cikis]"],
                "cikis", calisma / "karisim_ham.wav")
    return normalize_et(ham, hedef)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--konusma", required=True)
    ap.add_argument("--mood", choices=MOODLAR, default="mysterious")
    ap.add_argument("--sure", type=float, required=True)
    ap.add_argument("--gecis", type=float, action="append", default=[])
    ap.add_argument("--kapanis", type=float)
    ap.add_argument("--cikti", default="mix.wav")
    ap.add_argument("--calisma", default="calisma/ses")
    a = ap.parse_args()
    ses_tasarimi(a.konusma, a.sure, a.mood, a.gecis, a.kapanis, [], a.cikti, a.calisma)
    print(json.dumps(loudnorm_olc(a.cikti), indent=1))


if __name__ == "__main__":
    main()
