"""Sellciler v4.4 backtest - tarayici.py ile AYNI kod (run + portfoy + cikis_bul).

Her coin icin ~UZUNLUK adet 4H spot mumu ceker; her ayar icin tum sinyalleri uretir, sonra canli sistemle ayni
portfoy kuraliyla (en fazla 2 islem, yone gore risk, dususte risk azaltma) oynatir.
Esit zamanli sinyallerin sirasi sansa bagli oldugu icin ayrica MC_TEKRAR kez rastgele coin sirasi dener.
Sonuc: backtest/rapor.json + backtest/islemler_<ayar>.csv. Yatirim tavsiyesi degildir.
"""
import json, os, sys, time, csv, random, datetime as dt, urllib.request
import tarayici as T

UZUNLUK = int(os.environ.get("UZUNLUK", "3000"))      # 4H mum (~16 ay)
MC_TEKRAR = int(os.environ.get("MC_TEKRAR", "200"))
T.MIN_HACIM_M = float(os.environ.get("MIN_HACIM_M", "0.3"))
DD = [(20.0, 0.25), (10.0, 0.5)]
# ad: (RISK_SHORT, RISK_LONG, DD_KADEME)
AYARLAR = {
    "eski_5_5": (5.0, 5.0, []),
    "harman_5_2": (5.0, 2.0, []),
    "harman_5_2_dd": (5.0, 2.0, DD),
    "dusuk_2.5_1_dd": (2.5, 1.0, DD),
}

def klines_long(sym, total=UZUNLUK):
    out = []; end = None
    while len(out) < total:
        rows = None
        for base in T.API:
            url = f"{base}?symbol={sym}&interval=4h&limit=1000" + (f"&endTime={end}" if end else "")
            for _ in range(3):
                try:
                    with urllib.request.urlopen(url, timeout=25) as r:
                        rows = json.loads(r.read()); break
                except urllib.error.HTTPError as e:
                    if e.code in (400, 404): return out or None
                    time.sleep(1)
                except Exception:
                    time.sleep(1)
            if rows is not None: break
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
    seri = mseri = 0
    for r in rs:
        seri = seri + 1 if r <= 0 else 0; mseri = max(mseri, seri)
    return dict(islem=n, kazanma=round(100 * len(w) / n, 1), ort_R=round(sum(rs) / n, 3), toplam_R=round(sum(rs), 1),
                PF=round(sum(w) / -sum(l), 2) if l and sum(l) < 0 else None, en_uzun_kayip_serisi=mseri,
                tp=sum(1 for x in trs if x["why"] == "TP"), stop=sum(1 for x in trs if x["why"] == "STOP"),
                acil=sum(1 for x in trs if x["why"].startswith("İŞLEM")))

def egri(kapanan):
    """Portfoyun gercek kasa egrisi (eq_sonra) -> (son kasa %, maks dusus %)."""
    pk = 100.0; dd = 0.0; eq = 100.0
    for x in sorted(kapanan, key=lambda x: x["cikis_t"]):
        eq = x["eq_sonra"]; pk = max(pk, eq); dd = max(dd, (pk - eq) / pk * 100)
    return round(eq - 100, 1), round(dd, 1)

def portfoy_tam(adaylar, cvs, btc, sira=None):
    durum = dict(eq=100.0, pk=100.0, son_g=0, acik=[], gecmis=[], atlanan=[])
    yeni, kabul, kapanan = T.portfoy(adaylar, durum, cvs, btc, sira=sira)
    return kapanan, yeni

def tarih(ms): return dt.datetime.fromtimestamp(ms / 1000, T.TR).strftime("%Y-%m-%d")

def main():
    coins = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "coins.txt")).read().split()
    btcb = klines_long("BTCUSDT", UZUNLUK + 300)
    btc = T.btc_map(btcb)
    data = {}; yok = []
    for c in coins:
        b = klines_long(c + "USDT")
        if b and len(b) >= 260: data[c] = b
        else: yok.append(c)
    print("veri:", len(data), "coin | yok:", yok, file=sys.stderr)
    cvs = {c: T.Coin(b) for c, b in data.items()}
    bas = min(b[0]["t"] for b in data.values()); son = max(b[-1]["t"] for b in data.values())
    orta = bas + (son - bas) // 2
    os.makedirs("backtest", exist_ok=True)
    rapor = dict(olusturma=dt.datetime.now(T.TR).strftime("%d.%m.%Y %H:%M"), mum=UZUNLUK, coin=len(data), veri_yok=yok,
                 baslangic=tarih(bas), bitis=tarih(son), hacim_esigi=T.MIN_HACIM_M, ayarlar={})
    for ad, (rs, rl, ddk) in AYARLAR.items():
        T.RISK_SHORT, T.RISK_LONG, T.DD_KADEME = rs, rl, ddk
        adaylar = []
        for c, b in data.items():
            r = T.run(c, b, btc)
            if len(r) == 2: continue
            adaylar += [s for s in r[1] if s["acildi"]]
        tam, son_durum = portfoy_tam(adaylar, cvs, btc)
        kasa, dd = egri(tam)
        mc = []
        for sd in range(MC_TEKRAR):
            karisik = list(data); random.Random(sd).shuffle(karisik)
            t2, _ = portfoy_tam(adaylar, cvs, btc, sira={c: i for i, c in enumerate(karisik)})
            mc.append(egri(t2))
        k_ = sorted(x[0] for x in mc); d_ = sorted(x[1] for x in mc)
        q = lambda a, p: a[min(len(a) - 1, int(p * len(a)))]
        # yarilar: ayni portfoy kuralini her yarida bastan calistir
        y1, _ = portfoy_tam([s for s in adaylar if s["t"] < orta], cvs, btc)
        y2, _ = portfoy_tam([s for s in adaylar if s["t"] >= orta], cvs, btc)
        rapor["ayarlar"][ad] = dict(
            risk_short=rs, risk_long=rl, dd_kademe=ddk, sinyal=len(adaylar),
            portfoy=dict(stats(tam), kasa_pct=kasa, maks_dusus_pct=dd, atlanan=len(son_durum["atlanan"]),
                         long=stats([x for x in tam if x["d"] == 1]), short=stats([x for x in tam if x["d"] == -1])),
            ilk_yari=dict(stats(y1), kasa_pct=egri(y1)[0], maks_dusus_pct=egri(y1)[1]),
            ikinci_yari=dict(stats(y2), kasa_pct=egri(y2)[0], maks_dusus_pct=egri(y2)[1]),
            mc=dict(tekrar=MC_TEKRAR, kasa_medyan=q(k_, 0.5), kasa_kotu5=q(k_, 0.05), kasa_iyi5=q(k_, 0.95),
                    dusus_medyan=q(d_, 0.5), dusus_kotu5=q(d_, 0.95), zarar_olasiligi=round(100 * sum(1 for x in k_ if x < 0) / len(k_), 1)))
        with open(f"backtest/islemler_{ad}.csv", "w", newline="") as f:
            w = csv.writer(f); w.writerow(["coin", "yon", "sinyal", "cikis", "giris", "cikis_fiyat", "neden", "R", "risk_carpani", "kasa_pct", "kasa_sonra"])
            for x in sorted(tam, key=lambda x: x["cikis_t"]):
                w.writerow([x["coin"], "L" if x["d"] == 1 else "S", tarih(x["t"]), tarih(x["cikis_t"]), x["E"], x["cikis"], x["why"], round(x["R"], 3), x["k"], round(x["pct"], 2), round(x["eq_sonra"], 2)])
        print(ad, json.dumps(rapor["ayarlar"][ad]["portfoy"], ensure_ascii=False)[:300], json.dumps(rapor["ayarlar"][ad]["mc"]), file=sys.stderr)
    json.dump(rapor, open("backtest/rapor.json", "w"), ensure_ascii=False, indent=1)

if __name__ == "__main__":
    main()
