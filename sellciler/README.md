# Sellciler Tarayıcı (YouTube botundan bağımsız)

Sellciler Pro v4.4 kurallarıyla 161 coini her 4 saatlik mum kapanışında tarar.

- Sayfa: https://raw.githack.com/MeraKKutusu/youtube-bot/sellciler-sayfa/index.html
- Telegram: `TG_TOKEN` ve `TG_CHAT` secret'ları girilirse yeni giriş ve İŞLEM KAPAT mesajı gelir.
- İş akışı: `.github/workflows/sellciler-tara.yml` (Actions → Sellciler Tarayici → Run workflow).
- Kasa: iş akışındaki `KASA` (varsayılan 250 USDT). Coin listesi: `coins.txt`.

## Risk ve portföy kuralları (Aralık 2026)

- Aynı anda en fazla **2 işlem**; eşit zamanlı sinyalde önce SHORT.
- Tek işlemde en fazla kayıp: **SHORT %5, LONG %2** (×0,94 kayma payı). Long backtest'te zayıf olduğu için düşük riskli.
- Sistem kasası zirveden **%10** düşünce risk ×0,5, **%20** düşünce ×0,25 (yeni zirvede normale döner).
- Mesaj anında fiyat kontrolü: SL ya da TP o mumda zaten görüldüyse veya kalan kazanç/risk 0,8'in altındaysa **GİRME** yazar; miktar anlık fiyata göre hesaplanır.
- Durum (`portfoy`, gönderilen mesajlar) `sellciler-sayfa` dalındaki `data.json`'da tutulur; aynı mesaj iki kez gitmez.
- Ayarlar iş akışında: `KASA`, `RISK_SHORT`, `RISK_LONG`, `DD_KADEME`.
- Backtest: `sellciler-backtest` iş akışı (aynı kod), sonuç `sellciler-backtest-sonuc` dalında.

YouTube botunun dosyalarına dokunmaz. Yatırım tavsiyesi değildir.
