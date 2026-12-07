# Sellciler Tarayıcı (YouTube botundan bağımsız)

Sellciler Pro v4.4 kurallarıyla 161 coini **Binance spot** 4 saatlik verisiyle tarar (15 dakikada bir denenir).

- **TradingView ile karşılaştırma:** spot grafiği aç (`CAKEUSDT`, `.P` değil) ve v4.4 ayarlarında
  "Min. 4H ort. yaklasik hacim" = **0,3** olsun (tarayıcının `MIN_HACIM_M` değeri). Ayar 2 kalırsa ya da `.P`
  grafiğine bakılırsa gösterge "hacim dusuk / pozisyon yok" der, tarayıcı sinyal verir.
- Gönderilen mesajlar `data.json` → `gonderilen` listesinde tutulur: GitHub çalıştırmayı geciktirse ya da
  atlasa da sinyal kaybolmaz (son 2 mum içindekiler gecikmeli bildirilir), aynı mesaj iki kez gelmez.

- Sayfa: https://raw.githack.com/MeraKKutusu/youtube-bot/sellciler-sayfa/index.html
- Telegram: `TG_TOKEN` ve `TG_CHAT` secret'ları girilirse yeni giriş ve İŞLEM KAPAT mesajı gelir.
- İş akışı: `.github/workflows/sellciler-tara.yml` (Actions → Sellciler Tarayici → Run workflow).
- Kasa: iş akışındaki `KASA` (varsayılan 250 USDT). Coin listesi: `coins.txt`.

YouTube botunun dosyalarına dokunmaz. Yatırım tavsiyesi değildir.
