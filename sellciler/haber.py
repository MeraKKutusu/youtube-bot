"""Sellciler Haber Uyarisi - kriptoyu sert oynatabilecek haberler ve ABD veri takvimi icin Telegram uyarisi.

Her 15 dakikada bir calisir:
  1) Kripto haber RSS akislarini okur; baslikta yuksek etkili anahtar kelime varsa uyarir.
  2) Haftalik ekonomik takvimden (ABD, yuksek etki) verileri ~1 saat once hatirlatir.
Daha once gonderilenler `gorulen.json` dosyasinda tutulur (is akisi bunu ayri bir dalda saklar).
Haberin YONU (dusus mu yukselis mi) tahmin edilmez; bu bir risk uyarisidir. Yatirim tavsiyesi degildir.
"""
import json, os, re, sys, time, datetime as dt, urllib.request, html
import xml.etree.ElementTree as ET
from zoneinfo import ZoneInfo

TR = dt.timezone(dt.timedelta(hours=3))
GORULEN = os.environ.get("GORULEN", "gorulen.json")
FEEDS = [
    ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"),
    ("Cointelegraph", "https://cointelegraph.com/rss"),
    ("Decrypt", "https://decrypt.co/feed"),
    ("The Block", "https://www.theblock.co/rss.xml"),
]
TAKVIM = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
UA = {"User-Agent": "Mozilla/5.0 (sellciler-haber)"}

# (desen, puan, Turkce etiket) - basliklar Ingilizce
KELIMELER = [
    (r"\b(hack|hacked|exploit|exploited|drained|stolen|breach)\b", 3, "hack / güvenlik açığı"),
    (r"\b(insolven\w*|bankrupt\w*|collapse[sd]?|halts? withdrawals|suspend\w* withdrawals|freez\w* withdrawals)\b", 3, "borsa / şirket krizi"),
    (r"\b(depeg\w*|de-peg\w*|loses? (its )?peg)\b", 3, "stablecoin sabit kuru"),
    (r"\b(quantum|cryptograph\w* (break|flaw|attack))\b", 3, "kriptografi riski"),
    (r"\bsec\b.*\b(sue[sd]?|charges?|lawsuit|approv\w*|reject\w*|den(y|ies|ied))\b|\b(sue[sd]?|charges?|lawsuit)\b.*\bsec\b", 3, "SEC kararı / dava"),
    (r"\b(etf)\b.*\b(approv\w*|reject\w*|record (in|out)flows?)\b", 2, "ETF"),
    (r"\b(ban|bans|banned|outlaw\w*|crackdown)\b", 2, "yasak / baskı"),
    (r"\b(fed|fomc|powell|rate (cut|hike)|interest rates?)\b", 2, "Fed / faiz"),
    (r"\b(cpi|inflation|jobs report|nonfarm|payrolls)\b", 1, "ABD verisi"),
    (r"\b(liquidat\w*)\b", 1, "likidasyon"),
    (r"\b(crash\w*|plung\w*|plummet\w*|tumbl\w*|nosedive\w*|soar\w*|surg\w*|skyrocket\w*|rall(y|ies) to record)\b", 1, "sert fiyat hareketi"),
    (r"\b(strategy|microstrategy|saylor|blackrock|tether|binance|coinbase|trump|white house|treasury)\b", 1, "büyük aktör"),
    (r"\b(tariff\w*|war|sanction\w*|default)\b", 1, "makro / jeopolitik"),
]
KRIPTO = re.compile(r"\b(bitcoin|btc|crypto\w*|ether\w*|eth|stablecoin\w*|binance|coinbase|tether|usdt|usdc|etf|blockchain|defi|altcoin\w*|solana|xrp)\b", re.I)
ESIK = int(os.environ.get("HABER_ESIK", "3"))
EN_FAZLA = 5   # bir calismada en fazla bu kadar haber mesaji

def getir(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read()

def telegram(text):
    tok, chat = os.environ.get("TG_TOKEN", "").strip(), os.environ.get("TG_CHAT", "").strip()
    if not tok or not chat:
        print("telegram: eksik secret"); return False
    data = json.dumps(dict(chat_id=chat, text=text[:4000], disable_web_page_preview=True)).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=data, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=20).read(); return True
    except Exception as e:
        print("telegram hata:", e, file=sys.stderr); return False

def puanla(baslik):
    p, etiket = 0, []
    for desen, puan, ad in KELIMELER:
        if re.search(desen, baslik, re.I):
            p += puan; etiket.append(ad)
    if not KRIPTO.search(baslik):
        p -= 2           # kriptoyla ilgisi gorunmuyorsa puani dusur
    return p, etiket

def haberler(gorulen, ilk):
    mesaj, durum = [], []
    for ad, url in FEEDS:
        try:
            kok = ET.fromstring(getir(url))
        except Exception as e:
            durum.append(f"{ad}: hata {type(e).__name__}"); continue
        n = 0
        for it in kok.iter("item"):
            baslik = html.unescape((it.findtext("title") or "").strip())
            link = (it.findtext("link") or "").strip()
            kimlik = link or baslik
            if not baslik or kimlik in gorulen: continue
            gorulen[kimlik] = int(time.time()); n += 1
            if ilk: continue          # ilk calismada eski haberleri gonderme
            p, etiket = puanla(baslik)
            if p >= ESIK:
                mesaj.append((p, f"📰 ÖNEMLİ HABER ({ad}) · etki puanı {p}\n{baslik}\nkonu: {', '.join(etiket)}\n{link}"))
        durum.append(f"{ad}: {n} yeni")
    mesaj.sort(key=lambda x: -x[0])
    return [m for _, m in mesaj[:EN_FAZLA]], durum

def takvim(gorulen):
    mesaj = []
    try:
        kok = ET.fromstring(getir(TAKVIM))
    except Exception as e:
        return mesaj, f"takvim: hata {type(e).__name__}"
    simdi = dt.datetime.now(dt.timezone.utc)
    for ev in kok.iter("event"):
        if (ev.findtext("country") or "") != "USD" or (ev.findtext("impact") or "") != "High": continue
        tarih, saat, ad = ev.findtext("date") or "", (ev.findtext("time") or "").strip(), ev.findtext("title") or ""
        try:   # ForexFactory: tarih AA-GG-YYYY, saat "8:30am" (ABD Dogu saati)
            yerel = dt.datetime.strptime(f"{tarih} {saat}", "%m-%d-%Y %I:%M%p")
        except ValueError:
            continue
        utc = yerel.replace(tzinfo=ZoneInfo("America/New_York")).astimezone(dt.timezone.utc)
        dk = (utc - simdi).total_seconds() / 60
        kimlik = f"takvim|{tarih}|{saat}|{ad}"
        if 0 < dk <= 75 and kimlik not in gorulen:
            gorulen[kimlik] = int(time.time())
            tr_saat = utc.astimezone(TR).strftime("%H:%M")
            tah, onc = ev.findtext("forecast") or "-", ev.findtext("previous") or "-"
            mesaj.append(f"🗓 ABD VERİSİ {tr_saat}'te (TR) · yüksek etki\n{ad}\nbeklenti {tah} | önceki {onc}\nVeri anında BTC sert oynayabilir; açık işlemin stopunu kontrol et, veriden hemen önce yeni işleme girme.")
    return mesaj, "takvim: tamam"

def main():
    try:
        gorulen = json.load(open(GORULEN))
    except Exception:
        gorulen = {}
    ilk = len(gorulen) == 0
    m1, d1 = haberler(gorulen, ilk)
    m2, d2 = takvim(gorulen)
    tum = m2 + m1
    if os.environ.get("TG_TEST") == "true":
        tum.insert(0, "✅ Sellciler Haber Uyarısı bağlandı\n" + " | ".join(d1 + [d2]) + f"\neşik puanı {ESIK} · ilk çalışma: {ilk}")
    for m in tum:
        telegram(m); time.sleep(1)
    # 10 gunden eski kayitlari temizle
    sinir = time.time() - 10 * 86400
    gorulen = {k: v for k, v in gorulen.items() if v >= sinir}
    json.dump(gorulen, open(GORULEN, "w"))
    durum = dict(zaman=dt.datetime.now(TR).strftime("%d.%m.%Y %H:%M"), akislar=d1, takvim=d2, gonderilen=len(tum), ilk=ilk)
    json.dump(durum, open("durum.json", "w"), ensure_ascii=False)
    print(durum)

if __name__ == "__main__":
    main()
