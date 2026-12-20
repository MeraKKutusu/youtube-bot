#!/usr/bin/env python3
"""Uzun video için telefondan tek dokunuşla kopyalanan paylaşım notu (Markdown) üretir.

Her alan ayrı kod bloğunda: GitHub (uygulama ve web) her bloğa "kopyala" düğmesi koyar.
Release notu ve "🎬 Uzun video hazır" issue'su bu metni kullanır.

Kullanım: python scripts/paylasim_notu.py cikti/meta.json <release-etiketi> [--depo SAHIP/DEPO]
"""
import argparse
import json


def _sure(sn):
    sn = int(sn)
    return f"{sn // 60}:{sn % 60:02d}"


def _blok(metin):
    metin = str(metin).strip()
    cit = "````" if "```" in metin else "```"
    return f"{cit}\n{metin}\n{cit}"


def not_uret(meta, etiket, depo):
    temel = f"https://github.com/{depo}/releases/download/{etiket}"
    return "\n".join([
        f"## 🎬 {meta['youtube_baslik']} ({_sure(meta['video_suresi'])})",
        "",
        "### 1. İndir",
        f"- 🎥 **Video:** {temel}/video.mp4",
        f"- 🖼️ **Kapak:** {temel}/kapak.jpg",
        "",
        "### 2. YouTube → **+** → **Video yükle** → videoyu seç, sonra kopyala-yapıştır",
        "",
        "**Başlık**",
        _blok(meta["youtube_baslik"]),
        "",
        "**Açıklama**",
        _blok(meta["youtube_aciklama"]),
        "",
        "**Etiketler** (Diğer ayrıntılar → Etiketler)",
        _blok(", ".join(meta.get("etiketler") or [])),
        "",
        "### 3. Ayarlar",
        "- **Küçük resim:** kapak.jpg",
        "- **Kitle:** Hayır, çocuklara özel değil",
        "- *(Para kazanma açıksa)* **Video ortası reklamlar:** açık, yerleşim **Otomatik**",
        "- **Görünürlük:** Herkese açık → **Yükle**",
        "",
        "### 4. Yayından sonra bu yorumu yaz ve **sabitle**",
        _blok(meta.get("sabit_yorum") or ""),
        "",
        "_Paylaştıktan sonra bu issue'yu kapatabilirsin._",
    ])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("meta")
    ap.add_argument("etiket")
    ap.add_argument("--depo", default="MeraKKutusu/youtube-bot")
    a = ap.parse_args()
    meta = json.load(open(a.meta, encoding="utf-8"))
    print(not_uret(meta, a.etiket, a.depo))


if __name__ == "__main__":
    main()
