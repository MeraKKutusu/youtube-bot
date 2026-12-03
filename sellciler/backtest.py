"""Sellciler backtest - tarayici.py ile AYNI kurallar (run + portfoy fonksiyonlari ortak).

Her coin icin ~UZUNLUK adet 4H spot mumu ceker, stratejiyi oynatir ve farkli risk ayarlarini
"ayni anda en fazla 2 islem" portfoyunde karsilastirir. Sonuc backtest/ klasorune yazilir.
Funding, gercek kayma ve listeden dusen coinler modellenmez: gercek sonuc daha kotu olur.
Yatirim tavsiyesi degildir.
"""
import json, os, sys, time, csv, datetime as dt, urllib.request
import tarayici as T

UZUNLUK = int(os.environ.get("UZUNLUK", "3000"))      # 4H mum (~16 ay)
HACIM_ESIGI = float(os.environ.get("ESIK", "0.3"))

AYARLAR = [  # (ad, short maks kayip %, long maks kayip %, maks acik islem, teminat %, dususte risk azalt)
    ("eski: 2 islem x %5/%5", 5.0, 5.0, 2, 25.0, False),
    ("2 islem x %5/%2", 5.0, 2.0, 2, 25.0, False),
    ("4 islem x %2.5/%1", 2.5, 1.0, 4, 20.0, False),
    ("YENI: 6 islem x %1.8/%0.75", 1.8, 0.75, 6, 12.0, False),
    ("6 islem + dususte azalt", 1.8, 0.75, 6, 12.0, True),
    ("8 islem x %1.3/%0.55", 1.3, 0.55, 8, 10.0, False),
]

def klines_long(sym, total=UZUNLUK):
    out = []; end = None
    while len(out) < total:
        rows = None
        for base in T.API:
            url = f"{base}?symbol={sym}&interval=4h&limit=1000" + (f"&endTime={end}" if end else "")
            try:
                with urllib.request.urlopen(url, timeout=25) as r:
                    rows = json.loads(r.read()); break
            except urllib.error.HTTPError as e:
                if e.code in (400, 404): return out or None
                time.sleep(1)
            except Exception:
                time.sleep(1)
        if rows is None: return out or None
        if not rows: break
        now = time.time() * 1000
        part = [dict(t=int(x[0]), o=float(x[1]), h=float(x[2]), l=float(x[3]), c=float(x[4]), v=float(x[5])) for x in rows if x[6] < now]
        out = part + [x for x in out if x["t"] > (part[-1]["t"] if part else 0)]
        if len(rows) < 1000: break
        end = int(rows[0][0]) - 1
        time.sleep(0.05)
    return out[-total:]

def stats(trs):
    n = len(trs)
    if not n: return dict(islem=0)
    rs = [x["R"] for x in trs]; w = [r for r in rs if r > 0]; l = [r for r in rs if r <= 0]
    return dict(islem=n, kazanma=round(100 * len(w) / n, 1), ort_R=round(sum(rs) / n, 3), toplam_R=round(sum(rs), 1),
                PF=round(sum(w) / -sum(l), 2) if l and sum(l) < 0 else None,
                tp=sum(1 for x in trs if x["why"] == "TP"), stop=sum(1 for x in trs if x["why"] == "STOP"),
                acil=sum(1 for x in trs if x["why"].startswith("İŞLEM")))

def ozet(al):
    kap = sorted((x for x in al if "pnl" in x), key=lambda x: x["cikis_t"])
    eq = pk = 100.0; dd = 0.0; seri = mseri = 0
    for x in kap:
        eq *= 1 + x["pnl"] / 100; pk = max(pk, eq); dd = max(dd, (pk - eq) / pk * 100)
        seri = seri + 1 if x["R"] <= 0 else 0; mseri = max(mseri, seri)
    s = stats(kap)
    s.update(kasa_son_pct=round(eq - 100, 1), maks_dusus_pct=round(dd, 1), en_uzun_kayip_serisi=mseri,
             yarim_risk=sum(1 for x in kap if x.get("carpan") == 0.5), ceyrek_risk=sum(1 for x in kap if x.get("carpan") == 0.25))
    return s

def tarih(ms): return dt.datetime.fromtimestamp(ms / 1000, T.TR).strftime("%Y-%m-%d")

def main():
    coins = open(os.path.join(os.path.dirname(__file__), "coins.txt")).read().split()
    btcb = klines_long("BTCUSDT", UZUNLUK + 300)
    btc = T.btc_map(btcb)
    data = {}; yok = []
    for c in coins:
        b = klines_long(c + "USDT")
        if b and len(b) >= 260: data[c] = b
        else: yok.append(c)
    print("veri:", len(data), "coin | yok:", yok, file=sys.stderr)
    os.makedirs("backtest", exist_ok=True)
    T.MIN_HACIM_M = HACIM_ESIGI
    tum = []
    for c, b in data.items():
        r = T.run(c, b, btc)
        if len(r) == 2: continue
        for x in r[2]:
            if x.get("E") is None: continue
            tum.append(dict(coin=c, d=x["d"], t=x["t"], cikis_t=x["cikis_t"], E=x["E"], sl=x["sl"], cikis=x["cikis"],
                            why=x["why"], R=round(x["R"], 4), qv=x.get("qv")))
    mid = sorted(x["t"] for x in tum)[len(tum) // 2]
    rapor = dict(olusturma=dt.datetime.now(T.TR).strftime("%d.%m.%Y %H:%M"), mum=UZUNLUK, coin=len(data), veri_yok=yok,
                 hacim_esigi=HACIM_ESIGI, baslangic=tarih(min(b[0]["t"] for b in data.values())),
                 bitis=tarih(max(b[-1]["t"] for b in data.values())),
                 sinyal=dict(tum=stats(tum), long=stats([x for x in tum if x["d"] == 1]), short=stats([x for x in tum if x["d"] == -1])),
                 ayarlar={})
    for ad, ms, ml, slot, tem, dyn in AYARLAR:
        T.MAKS_KAYIP, T.MAKS_KAYIP_LONG, T.MAKS_ACIK, T.TEMINAT_PCT, T.DINAMIK = ms, ml, slot, tem, dyn
        sonuc = {}
        for parca, f in (("tum", lambda x: True), ("ilk_yari", lambda x: x["t"] < mid), ("ikinci_yari", lambda x: x["t"] >= mid)):
            al, atla, pf = T.portfoy([dict(x) for x in tum if f(x)])
            sonuc[parca] = ozet(al)
        rapor["ayarlar"][ad] = sonuc
        print(ad, json.dumps(sonuc["tum"]), file=sys.stderr)
    with open("backtest/islemler.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["coin", "yon", "sinyal_ms", "cikis_ms", "giris", "sl", "cikis_fiyat", "neden", "R", "qv", "sinyal", "cikis"])
        for x in sorted(tum, key=lambda x: x["t"]):
            w.writerow([x["coin"], "L" if x["d"] == 1 else "S", x["t"], x["cikis_t"], x["E"], x["sl"], x["cikis"], x["why"], x["R"],
                        x["qv"], tarih(x["t"]), tarih(x["cikis_t"])])
    json.dump(rapor, open("backtest/rapor.json", "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
