"""Sellciler v4.4 backtest - tarayici.py ile AYNI kurallar (run fonksiyonu ortak).

Her coin icin ~UZUNLUK adet 4H spot mumu ceker, stratejiyi oynatir, farkli hacim esiklerinde
sonuclari ve "ayni anda en fazla 2 islem" kuralli portfoy simulasyonunu backtest/ klasorune yazar.
Yatirim tavsiyesi degildir.
"""
import json, os, sys, time, csv, datetime as dt, urllib.request
import tarayici as T

UZUNLUK = int(os.environ.get("UZUNLUK", "3000"))      # 4H mum (~16 ay)
ESIKLER = [float(x) for x in os.environ.get("ESIKLER", "0.3,2.0,0").split(",")]
MAKS_ACIK = 2
RISKLER = [float(x) for x in os.environ.get("RISKLER", "5").split(",")]   # MAKS_KAYIP (kasanin %'si)

def baglam(b, btc, t):
    """Sinyal mumundaki piyasa durumu (filtre denemeleri icin; strateji kararini degistirmez)."""
    c = [x["c"] for x in b]; idx = {x["t"]: i for i, x in enumerate(b)}; i = idx.get(t)
    e50, e200, r = T.ema(c, 50), T.ema(c, 200), T.rsi(c)
    bt = btc.get(t, {}); bts = sorted(btc); bi = bts.index(t) if t in btc else None
    def bret(n):
        if bi is None or bi < n: return None
        return round((btc[bts[bi]]["c"] / btc[bts[bi - n]]["c"] - 1) * 100, 2)
    return dict(btc_e50_ust=int(bt.get("c", 0) > (bt.get("e50") or 1e18)), btc_e50_e200=int((bt.get("e50") or 0) > (bt.get("e200") or 1e18)),
                btc_rsi=round(bt.get("r") or 0, 1), btc_5g=bret(30), btc_30g=bret(180),
                coin_rsi=round(r[i], 1), coin_e50_egim=round((e50[i] / e50[i - 10] - 1) * 100, 2), coin_e200_uzak=round((c[i] / e200[i] - 1) * 100, 2),
                coin_30g=round((c[i] / c[i - 180] - 1) * 100, 2) if i >= 180 else None)

def klines_long(sym, total=UZUNLUK):
    out = []; end = None
    while len(out) < total:
        for base in T.API:
            url = f"{base}?symbol={sym}&interval=4h&limit=1000" + (f"&endTime={end}" if end else "")
            try:
                with urllib.request.urlopen(url, timeout=25) as r:
                    rows = json.loads(r.read()); break
            except urllib.error.HTTPError as e:
                if e.code in (400, 404): return None
                rows = None; time.sleep(1)
            except Exception:
                rows = None; time.sleep(1)
        if rows is None: return None if not out else out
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
    eq = pk = dd = 0.0; seri = mseri = 0
    for r in rs:
        eq += r; pk = max(pk, eq); dd = max(dd, pk - eq)
        seri = seri + 1 if r <= 0 else 0; mseri = max(mseri, seri)
    return dict(islem=n, kazanma=round(100 * len(w) / n, 1), ort_R=round(sum(rs) / n, 3), toplam_R=round(sum(rs), 1),
                PF=round(sum(w) / -sum(l), 2) if l and sum(l) < 0 else None, maks_dd_R=round(dd, 1), en_uzun_kayip_serisi=mseri,
                tp=sum(1 for x in trs if x["why"] == "TP"), stop=sum(1 for x in trs if x["why"] == "STOP"),
                acil=sum(1 for x in trs if x["why"].startswith("İŞLEM")))

def portfoy(trs):
    """Kronolojik; ayni anda en fazla 2 acik. Kasa bilesik: her islem kasaya oranla ayni buyuklukte."""
    trs = sorted(trs, key=lambda x: (x["t"], x["sira"]))
    acik = []; alinan = []; eq = 100.0; pk = 100.0; dd = 0.0; atlanan = 0
    olay = []
    for x in trs:
        giris = x["t"] + T.H4
        acik = [a for a in acik if a["cikis_t"] > giris]
        if len(acik) >= MAKS_ACIK: atlanan += 1; continue
        acik.append(x); alinan.append(x)
    # kasa: kapanis sirasina gore uygula
    for x in sorted(alinan, key=lambda x: x["cikis_t"]):
        eq *= 1 + x["pct"] / 100; pk = max(pk, eq); dd = max(dd, (pk - eq) / pk * 100)
        olay.append((x["cikis_t"], eq))
    s = stats(sorted(alinan, key=lambda x: x["cikis_t"]))
    s.update(atlanan=atlanan, kasa_son_pct=round(eq - 100, 1), maks_dusus_pct=round(dd, 1))
    return s, olay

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
    rapor = dict(olusturma=dt.datetime.now(T.TR).strftime("%d.%m.%Y %H:%M"), mum=UZUNLUK, coin=len(data), veri_yok=yok,
                 baslangic=tarih(min(b[0]["t"] for b in data.values())), bitis=tarih(max(b[-1]["t"] for b in data.values())), esikler={})
    for risk in RISKLER:
     T.MAKS_KAYIP = risk
     for esik in ESIKLER:
        T.MIN_HACIM_M = esik
        ek = "" if risk == 5 else f"_risk{risk}"
        tum = []
        for sira, (c, b) in enumerate(data.items()):
            r = T.run(c, b, btc)
            if len(r) == 2: continue
            for x in r[2]:
                if x.get("E") is None: continue
                cost = 2 * T.MALIYET / 100
                pct = (x["d"] * (x["cikis"] - x["E"]) - cost * x["E"]) * x["q"] / T.KASA * 100
                tum.append(dict(coin=c, d=x["d"], t=x["t"], cikis_t=x["cikis_t"], E=x["E"], cikis=x["cikis"], why=x["why"],
                                R=round(x["R"], 3), pct=round(pct, 2), kasa5=x["kasa5"], sira=sira, **baglam(b, btc, x["t"])))
        tum.sort(key=lambda x: x["cikis_t"])
        p, olay = portfoy(tum)
        yari = sorted(tum, key=lambda x: x["t"]); m = len(yari) // 2
        aylik = {}
        for x in tum: aylik.setdefault(tarih(x["cikis_t"])[:7], []).append(x["R"])
        coinR = {}
        for x in tum: coinR.setdefault(x["coin"], []).append(x["R"])
        top = sorted(((c, round(sum(v), 1), len(v)) for c, v in coinR.items()), key=lambda z: -z[1])
        rapor["esikler"][str(esik) + ek] = dict(
            tum_sinyaller=stats(tum), long=stats([x for x in tum if x["d"] == 1]), short=stats([x for x in tum if x["d"] == -1]),
            ilk_yari=stats(yari[:m]), ikinci_yari=stats(yari[m:]), portfoy_maks2=p,
            aylik={k: dict(islem=len(v), toplam_R=round(sum(v), 1)) for k, v in sorted(aylik.items())},
            en_iyi_coin=top[:8], en_kotu_coin=top[-8:], coin_sayisi=len(coinR))
        bk = [k for k in tum[0] if k.startswith(("btc_", "coin_"))] if tum else []
        with open(f"backtest/islemler_{esik}{ek}.csv", "w", newline="") as f:
            w = csv.writer(f); w.writerow(["coin", "yon", "sinyal", "cikis", "sinyal_ms", "cikis_ms", "giris", "cikis_fiyat", "neden", "R", "kasa_pct"] + bk)
            for x in tum: w.writerow([x["coin"], "L" if x["d"] == 1 else "S", tarih(x["t"]), tarih(x["cikis_t"]), x["t"], x["cikis_t"], x["E"], x["cikis"], x["why"], x["R"], x["pct"]] + [x[k] for k in bk])
        print(esik, ek, json.dumps(rapor["esikler"][str(esik) + ek]["tum_sinyaller"]), json.dumps(p), file=sys.stderr)
    json.dump(rapor, open("backtest/rapor.json", "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
