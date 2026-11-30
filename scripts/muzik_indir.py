#!/usr/bin/env python3
"""assets/muzik/katalog.json'daki lisanslı parçaları indirir ve doğrular.

Her mood için katalogdaki adayları sırayla dener; indirilen dosya ffprobe ile en az
MIN_SURE saniyelik ses olarak doğrulanırsa assets/muzik/<mood>/<kisa-ad>.mp3 olarak
kaydedilir. Sonuç (dosya -> atıf) assets/muzik/lisans.json'a yazılır; uret.py atfı
YouTube açıklamasına ve TikTok metnine ekler.

Ağ erişimi gerektirir (GitHub Actions'ta "Müzik İndir" workflow'u çalıştırır).
"""
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent
KLASOR = KOK / "assets" / "muzik"
MIN_SURE = 45.0
EN_FAZLA_BOYUT = 25 * 1024 * 1024


def kisa_ad(ad):
    tablo = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    return re.sub(r"[^a-z0-9]+", "-", ad.translate(tablo).lower()).strip("-")


def sure_olc(yol):
    s = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                        "format=duration", "-of", "csv=p=0", str(yol)],
                       capture_output=True, text=True)
    try:
        return float(s.stdout.strip())
    except ValueError:
        return 0.0


def indir(url, hedef):
    istek = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (merak-kutusu-bot)"})
    with urllib.request.urlopen(istek, timeout=60) as yanit:
        if yanit.status != 200:
            raise OSError(f"HTTP {yanit.status}")
        veri = yanit.read(EN_FAZLA_BOYUT + 1)
    if len(veri) > EN_FAZLA_BOYUT:
        raise OSError("dosya çok büyük")
    hedef.write_bytes(veri)


def main():
    katalog = json.loads((KLASOR / "katalog.json").read_text(encoding="utf-8"))
    adet = int(katalog.get("mood_basina", 2))
    lisans = {}
    eksik = []
    for mood, adaylar in katalog["parcalar"].items():
        klasor = KLASOR / mood
        klasor.mkdir(parents=True, exist_ok=True)
        alinan = 0
        for aday in adaylar:
            if alinan >= adet:
                break
            hedef = klasor / f"{kisa_ad(aday['ad'])}.mp3"
            if not hedef.is_file():
                try:
                    indir(aday["url"], hedef)
                except Exception as e:  # noqa: BLE001
                    print(f"✗ {mood}: {aday['ad']} indirilemedi ({e})")
                    hedef.unlink(missing_ok=True)
                    continue
            sure = sure_olc(hedef)
            if sure < MIN_SURE:
                print(f"✗ {mood}: {aday['ad']} geçersiz ({sure:.0f} sn)")
                hedef.unlink(missing_ok=True)
                continue
            alinan += 1
            yol = hedef.relative_to(KOK).as_posix()
            lisans[yol] = {
                "mood": mood, "ad": aday["ad"], "sanatci": katalog["sanatci"],
                "kaynak": aday["url"], "lisans": katalog["lisans"],
                "lisans_url": katalog["lisans_url"], "sure": round(sure, 1),
                "atif": (f"\"{aday['ad']}\" Kevin MacLeod ({katalog['site']}), "
                         f"{katalog['lisans']} {katalog['lisans_url']}"),
            }
            print(f"✓ {mood}: {aday['ad']} ({sure:.0f} sn)")
        if alinan == 0:
            eksik.append(mood)
    # Katalogda artık olmayan eski dosyaları temizle
    for dosya in KLASOR.glob("*/*.mp3"):
        if dosya.relative_to(KOK).as_posix() not in lisans:
            dosya.unlink()
    (KLASOR / "lisans.json").write_text(json.dumps(lisans, ensure_ascii=False, indent=2) + "\n",
                                        encoding="utf-8")
    if eksik:
        print(f"Uyarı: şu mood'lar için parça yok, sentez kullanılacak: {', '.join(eksik)}")
    if not lisans:
        sys.exit("Hiç parça indirilemedi")


if __name__ == "__main__":
    main()
