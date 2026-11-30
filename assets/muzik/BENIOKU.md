# Arka plan müziği

Sıra: `assets/muzik/<mood>.mp3` (elle konan tek dosya) → `assets/muzik/<mood>/` altındaki
lisanslı parçalar → ffmpeg sentezi.

## Lisanslı kütüphane (varsayılan)

- Parçalar `katalog.json`'da: Kevin MacLeod (incompetech.com), **CC BY 4.0**. YouTube'da en çok
  kullanılan açık lisanslı müzik; Content ID'ye kayıtlı değil.
- **Müzik İndir** workflow'u (`muzik-indir.yml`) katalogdaki parçaları indirir, ffprobe ile
  doğrular, `<mood>/` klasörlerine ve atıfları `lisans.json`'a yazar. Katalog değişince
  kendiliğinden çalışır; elle de başlatılabilir.
- Her mood'da birden çok parça varsa seri numarasına göre sırayla döner, başlangıç noktası da
  değişir (şablon görüntüsü olmasın).
- **Atıf zorunlu:** sistem kullanılan parçanın atfını YouTube açıklamasına ve TikTok metnine
  otomatik ekler (`Müzik: "Ad" Kevin MacLeod (incompetech.com), CC BY 4.0 ...`). Atıf satırını silme.
- Yeni parça eklerken yalnızca açık lisanslı (CC BY / CC0) ve Content ID'ye kayıtlı olmayan
  müzik koy. TikTok/YouTube'daki trend sesler telifli; otomatik eklenmez (TikTok'ta elle eklenir).

## Kendi müziğin

`tense.mp3`, `mysterious.mp3`, `fun.mp3`, `epic.mp3` (ya da .wav/.m4a/.ogg) koyarsan
kütüphane yerine o çalınır (atıf eklenmez; yalnızca atıf gerektirmeyen müzik koy).
