"""Sellciler Tarayici (web) - Sellciler Pro v4.4 giris/cikis kurallarinin Python surumu.

Her calismada her coinin son ~1000 adet 4 saatlik mumunu Binance'ten ceker, stratejiyi
bastan oynatir ve su an ACIK olan islemleri + son sinyalleri docs/index.html sayfasina yazar.
Durum dosyasi tutmaz: her calisma ayni veriden ayni sonucu uretir.
Yatirim tavsiyesi degildir.
"""
import json, os, sys, time, math, datetime as dt
import urllib.request

# ---------------------------------------------------------------- AYARLAR (v4.4 varsayilanlari)
KASA        = float(os.environ.get("KASA", "250"))   # USDT
TEMINAT_PCT = 25.0      # kasanin %'si
KALDIRAC    = 3.0
MAKS_KAYIP  = 5.0       # tek islemde kasanin %'si (0.94 kayma payi ile)
MALIYET     = 0.08      # % tek yon
TP_R        = 1.10
MIN_HACIM_M = float(os.environ.get("MIN_HACIM_M", "0.3"))  # 4H ort. SPOT hacim x fiyat (milyon USDT); vadeli hacim spotun birkac kati -> TradingView .P grafigindeki 2M filtresine yaklasik denk
BUYUK_HARIC = True
BUYUK = set("BTC ETH BNB SOL XRP DOGE ADA TRX AVAX LINK DOT LTC BCH TON SUI SHIB XLM HBAR NEAR UNI APT ICP ETC POL ATOM FIL ARB OP AAVE PEPE".split())
BTC_ACIL    = 5.0       # BTC 4H mumu % hareket -> acil kapat
SOK_KAT     = 3.0       # mum boyu 20 mum ortalamasinin kac kati -> acil kapat
SON_SINYAL_GUN = 7
LIMIT       = 1000
API = ["https://data-api.binance.vision/api/v3/klines", "https://api.binance.com/api/v3/klines"]
TR = dt.timezone(dt.timedelta(hours=3))
H4 = 4 * 3600 * 1000

def klines(sym):
    last = None
    for base in API:
        url = f"{base}?symbol={sym}&interval=4h&limit={LIMIT}"
        for _ in range(3):
            try:
                with urllib.request.urlopen(url, timeout=20) as r:
                    rows = json.loads(r.read())
                now = time.time() * 1000
                rows = [x for x in rows if x[6] < now]          # sadece kapanmis mumlar
                return [dict(t=int(x[0]), o=float(x[1]), h=float(x[2]), l=float(x[3]), c=float(x[4]), v=float(x[5])) for x in rows]
            except urllib.error.HTTPError as e:
                last = e
                if e.code in (400, 404):
                    return None                                   # sembol yok
                time.sleep(1)
            except Exception as e:
                last = e; time.sleep(1)
    print("veri alinamadi", sym, last, file=sys.stderr)
    return None

# ---------------------------------------------------------------- gostergeler (TradingView ile ayni tanimlar)
def ema(x, n):
    a = 2 / (n + 1); out = []; p = None
    for v in x:
        p = v if p is None else a * v + (1 - a) * p
        out.append(p)
    return out

def rma(x, n):
    out = []; p = None; s = 0.0
    for i, v in enumerate(x):
        if i < n:
            s += v; p = s / (i + 1) if i < n - 1 else s / n
            out.append(None if i < n - 1 else p)
        else:
            p = (p * (n - 1) + v) / n; out.append(p)
    return out

def rsi(c, n=14):
    up = [0.0] + [max(c[i] - c[i-1], 0) for i in range(1, len(c))]
    dn = [0.0] + [max(c[i-1] - c[i], 0) for i in range(1, len(c))]
    ru, rd = rma(up, n), rma(dn, n)
    return [None if u is None else (100.0 if d == 0 else 100 - 100 / (1 + u / d)) for u, d in zip(ru, rd)]

def atr(b, n=14):
    tr = [b[0]["h"] - b[0]["l"]] + [max(b[i]["h"] - b[i]["l"], abs(b[i]["h"] - b[i-1]["c"]), abs(b[i]["l"] - b[i-1]["c"])) for i in range(1, len(b))]
    return rma(tr, n)

def sma(x, n):
    out = []; s = 0.0
    for i, v in enumerate(x):
        s += v
        if i >= n: s -= x[i-n]
        out.append(s / n if i >= n - 1 else None)
    return out

def btc_map(b):
    c = [x["c"] for x in b]; e50, e200, r = ema(c, 50), ema(c, 200), rsi(c)
    m = {}
    for i, x in enumerate(b):
        chg = (c[i] / c[i-1] - 1) * 100 if i else 0.0
        m[x["t"]] = dict(c=c[i], e50=e50[i], e200=e200[i], r=r[i], chg=chg, ok=i >= 200)
    return m

# ---------------------------------------------------------------- strateji (v4.4, "TP1'de tamamini kapat")
TANI = {}
HACIM = []
def tani(k):
    TANI[k] = TANI.get(k, 0) + 1

def run(coin, b, btc, L=12, R=4):
    n = len(b)
    if n < 260: return None, []
    o = [x["o"] for x in b]; h = [x["h"] for x in b]; l = [x["l"] for x in b]; c = [x["c"] for x in b]
    e50, e200, rs, at = ema(c, 50), ema(c, 200), rsi(c), atr(b)
    rng = [max(h[i] - l[i], 1e-12) for i in range(n)]
    body50 = sma([abs(c[i] - o[i]) / rng[i] for i in range(n)], 50)
    qv = sma([b[i]["v"] * c[i] / 1e6 for i in range(n)], 30)
    avg20 = sma([h[i] - l[i] for i in range(n)], 20)
    costRt = 2 * MALIYET / 100
    res, resR, sup, supR = [], [], [], []
    pos = None; pend = None; last_exit = -10; trades = []; signals = []
    big = BUYUK_HARIC and coin in BUYUK
    for i in range(n):
        # pivotlar (i-R mumunda, sol L sag R)
        if i >= L + R:
            j = i - R
            if h[j] == max(h[j-L:i+1]) and h[j] > max(h[j-L:j] or [-1e18]):
                res.append(h[j]); resR.append(rs[j])
                if len(res) > 22: res.pop(0); resR.pop(0)
            if l[j] == min(l[j-L:i+1]) and l[j] < min(l[j-L:j] or [1e18]):
                sup.append(l[j]); supR.append(rs[j])
                if len(sup) > 22: sup.pop(0); supR.pop(0)
        bt = btc.get(b[i]["t"])
        # bekleyen giris emri bu mumun acilisinda dolar
        if pend is not None:
            pos = dict(pend, E=o[i], bar=i); pend = None
        # acik pozisyon: stop / TP (dolum mumu dahil), sonra acil kontrol (mum kapanisinda -> sonraki acilis)
        if pos is not None:
            d = pos["d"]; why = None; px = None
            if pos.get("acil"):
                why, px = "İŞLEM KAPAT (acil)", o[i]
            else:
                hitS = l[i] <= pos["sl"] if d == 1 else h[i] >= pos["sl"]
                hitT = h[i] >= pos["tp"] if d == 1 else l[i] <= pos["tp"]
                if hitS:
                    why, px = "STOP", (min(o[i], pos["sl"]) if d == 1 else max(o[i], pos["sl"]))
                elif hitT:
                    why, px = "TP", (max(o[i], pos["tp"]) if d == 1 else min(o[i], pos["tp"]))
            if why:
                r = d * (px - pos["E"]) / pos["rd"] - costRt * pos["E"] / pos["rd"]
                trades.append(dict(pos, cikis=px, why=why, R=r, cikis_t=b[i]["t"])); pos = None; last_exit = i
            else:
                fresh = bt is not None
                btc_ag = fresh and ((d == 1 and bt["chg"] <= -BTC_ACIL) or (d == -1 and bt["chg"] >= BTC_ACIL))
                shock = avg20[i] and (h[i] - l[i]) >= SOK_KAT * avg20[i] and ((d == 1 and c[i] < o[i]) or (d == -1 and c[i] > o[i]))
                if btc_ag or shock:
                    pos["acil"] = ("BTC %" + format(bt["chg"], ".1f")) if btc_ag else "aşırı mum"
                    pos["acil_t"] = b[i]["t"]
        if i < 205 or at[i] is None or rs[i] is None or body50[i] is None or qv[i] is None: continue
        zw = at[i] * 0.55
        lo2, hi2 = min(l[i], l[i-1]), max(h[i], h[i-1])
        aS = aSR = aR = aRR = None
        for lv, rv in zip(sup, supR):
            if abs(lo2 - lv) <= zw * 1.6: aS, aSR = lv, rv
        for lv, rv in zip(res, resR):
            if abs(hi2 - lv) <= zw * 1.6: aR, aRR = lv, rv
        btcOk = bt is not None and bt["ok"] and bt["r"] is not None
        bL = btcOk and bt["c"] > bt["e200"] and not (bt["c"] < bt["e50"] and bt["r"] < 38)
        bS = btcOk and bt["c"] < bt["e200"] and not (bt["c"] > bt["e50"] and bt["r"] > 62)
        cr = rng[i]
        bullRev = c[i] > o[i] and c[i] > c[i-1] and (c[i] - l[i]) / cr >= 0.5
        bearRev = c[i] < o[i] and c[i] < c[i-1] and (h[i] - c[i]) / cr >= 0.5
        mn3 = min(rs[i], rs[i-1], rs[i-2]); mx3 = max(rs[i], rs[i-1], rs[i-2])
        son30 = b[i]["t"] >= (time.time() - 30 * 86400) * 1000
        if son30:
            yapiL = c[i] > e200[i] and e50[i] >= e200[i] * 0.99 and aS is not None and bullRev and rs[i] > rs[i-1] and (mn3 < 44 or mn3 > aSR + 2) and c[i] >= aS - 0.25 * at[i]
            yapiS = c[i] < e200[i] and e50[i] <= e200[i] * 1.01 and aR is not None and bearRev and rs[i] < rs[i-1] and (mx3 > 56 or mx3 < aRR - 2) and c[i] <= aR + 0.25 * at[i]
            if yapiL or yapiS:
                tani("1_ham_sinyal")
                if (yapiL and not bL) or (yapiS and not bS): tani("2_btc_yonu_eledi")
                else:
                    ap_ = at[i] / c[i] * 100
                    if not big and body50[i] >= 0.42 and 0.8 <= ap_ <= 5.5:
                        for esik in (0.1, 0.2, 0.3, 0.5, 1.0, 2.0):
                            if qv[i] >= esik: TANI.setdefault("esik_" + str(esik), set()).add((coin, b[i]["t"] // (6 * H4)))
                    if not (body50[i] >= 0.42 and 0.8 <= ap_ <= 5.5): tani("3_mum_volatilite_eledi")
                    elif big: tani("4_buyuk_coin_eledi")
                    elif not (MIN_HACIM_M <= 0 or qv[i] >= MIN_HACIM_M): tani("5_hacim_eledi")
                    else: tani("6_gecti")
        rawL = c[i] > e200[i] and e50[i] >= e200[i] * 0.99 and aS is not None and bullRev and bL and rs[i] > rs[i-1] and (mn3 < 44 or (aSR is not None and mn3 > aSR + 2)) and c[i] >= aS - 0.25 * at[i]
        rawS = c[i] < e200[i] and e50[i] <= e200[i] * 1.01 and aR is not None and bearRev and bS and rs[i] < rs[i-1] and (mx3 > 56 or (aRR is not None and mx3 < aRR - 2)) and c[i] <= aR + 0.25 * at[i]
        ap = at[i] / c[i] * 100
        safe = body50[i] >= 0.42 and 0.8 <= ap <= 5.5
        volOk = MIN_HACIM_M <= 0 or qv[i] >= MIN_HACIM_M
        if not (rawL or rawS) or not safe: continue
        d = 1 if rawL else -1
        slraw = (min(l[i], l[i-1], aS - zw) - 0.55 * at[i]) if d == 1 else (max(h[i], h[i-1], aR + zw) + 0.55 * at[i])
        rd = min(max(abs(c[i] - slraw), 1.2 * at[i]), 2.8 * at[i])
        uR = rd + c[i] * costRt
        qF = KASA * TEMINAT_PCT / 100 * KALDIRAC / c[i]
        qC = KASA * KALDIRAC * 0.95 / c[i]
        qL = KASA * MAKS_KAYIP * 0.94 / 100 / uR if MAKS_KAYIP > 0 else qF
        q = min(qF, qC, qL)
        sig = dict(coin=coin, d=d, t=b[i]["t"], sig=c[i], sl=c[i] - d * rd, tp=c[i] + d * TP_R * rd, rd=rd,
                   q=q, teminat=q * c[i] / KALDIRAC, kayip=q * uR / KASA * 100, kasa5=qL < min(qF, qC),
                   uygun=(not big) and volOk, neden=("büyük coin" if big else "hacim düşük" if not volOk else ""))
        canOpen = pos is None and pend is None and (i - last_exit >= 2) and sig["uygun"]
        sig["acildi"] = canOpen
        signals.append(sig)
        if canOpen:
            pend = sig
    if pend is not None:        # son mumda sinyal: emir bir sonraki acilista dolacak
        pos = dict(pend, E=None, bar=n)
    return pos, signals, trades, dict(qv=qv[-1], son=b[-1]["c"], big=big)

def fmt(x):
    if x is None: return "-"
    if x >= 100: return f"{x:,.2f}"
    if x >= 1: return f"{x:.4f}"
    return f"{x:.6g}"

def page(acik, son, btc_line, durum, now):
    css = """body{background:#0b1120;color:#e2e8f0;font:15px -apple-system,system-ui,sans-serif;margin:0;padding:12px}
h1{font-size:18px;margin:4px 0 2px;color:#facc15}.k{color:#94a3b8;font-size:13px}h2{font-size:16px;margin:18px 0 8px}
.c{background:#111827;border:1px solid #1f2937;border-radius:10px;padding:10px 12px;margin:8px 0}
.L{border-left:5px solid #22c55e}.S{border-left:5px solid #ef4444}.A{border-left:5px solid #f97316}
.t{font-weight:700;font-size:16px}.g{color:#4ade80}.r{color:#f87171}.o{color:#fb923c;font-weight:700}
.row{display:flex;justify-content:space-between;gap:8px;margin-top:4px}.x{color:#64748b;font-size:12px;margin-top:20px}"""
    def card(s, open_=True):
        yon = "LONG" if s["d"] == 1 else "SHORT"
        cls = "A" if s.get("acil") else ("L" if s["d"] == 1 else "S")
        t = dt.datetime.fromtimestamp(s["t"] / 1000 + 4 * 3600, TR).strftime("%d.%m %H:%M")
        head = f'<div class="t {"g" if s["d"]==1 else "r"}">{yon} GİRİŞ {s["coin"]}USDT.P</div>'
        acil = f'<div class="o">⚠ İŞLEM KAPAT — acil: {s["acil"]}</div>' if s.get("acil") else ""
        if open_:
            giris = f'giriş ~{fmt(s["E"])}' if s.get("E") else f'sinyal {fmt(s["sig"])} → <b>bir sonraki mum açılışında gir</b>'
            extra = ""
        else:
            giris = f'sinyal {fmt(s["sig"])}'
            sn = s.get("sonuc")
            extra = (" | <b>sonuç: " + ('<span class=g>TP ✓' if sn[0] == "TP" else '<span class=r>' + sn[0]) + f' {sn[1]:+.2f}R</span></b>') if sn else " | <b>sonuç: hâlâ açık</b>"
        return (f'<div class="c {cls}">{head}{acil}<div class="row"><span>{giris}</span><span class="k">{t}</span></div>'
                f'<div class="row"><span class="r">SL {fmt(s["sl"])}</span><span class="g">TP {fmt(s["tp"])}</span></div>'
                f'<div class="row"><span>miktar {fmt(s["q"])} | teminat {s["teminat"]:.2f} | {KALDIRAC:g}x</span>'
                f'<span>{"<span class=o>%5 KASA</span>" if s["kasa5"] else ""}</span></div><div class="k">stop olursa kayıp ≈ kasanın %{s["kayip"]:.1f}{extra}</div></div>')
    acik_html = "".join(card(s) for s in acik) or '<div class="c k">Şu an açık işlem yok.</div>'
    son_html = "".join(card(s, False) for s in son) or f'<div class="c k">Son {SON_SINYAL_GUN} günde sinyal yok.</div>'
    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="900"><title>Sellciler Tarayıcı</title><style>{css}</style></head><body>
<h1>SELLCİLER TARAYICI</h1><div class="k">Güncelleme: {now} (TR) · kasa {KASA:g} USDT · %{TEMINAT_PCT:g} teminat × {KALDIRAC:g}x · maks. kayıp %{MAKS_KAYIP:g}</div>
<div class="k">{btc_line}</div><div class="k">{durum}</div>
<h2>AÇIK İŞLEMLER ({len(acik)})</h2>{acik_html}
<div class="k">Aynı anda en fazla 2 işlem. Girdiğin işlemde SL ve TP emirlerini Binance'e hemen koy.</div>
<h2>SON SİNYALLER ({SON_SINYAL_GUN} gün)</h2>{son_html}
<div class="x">Fiyatlar Binance spot 4H verisinden; vadeli (.P) fiyat çok yakındır, işleme girmeden TradingView'da kontrol et. Yatırım tavsiyesi değildir.</div>
</body></html>"""

TG_DURUM = []

def telegram(text):
    tok, chat = os.environ.get("TG_TOKEN", "").strip(), os.environ.get("TG_CHAT", "").strip()
    if not tok or not chat:
        TG_DURUM.append("eksik: " + ("TG_TOKEN " if not tok else "") + ("TG_CHAT" if not chat else ""))
        return
    if not text: return
    data = json.dumps(dict(chat_id=chat, text=text[:4000], disable_web_page_preview=True)).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=data, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=20).read()
        TG_DURUM.append("gonderildi")
    except urllib.error.HTTPError as e:
        TG_DURUM.append(f"hata {e.code}: " + e.read().decode(errors="ignore")[:200])
    except Exception as e:
        TG_DURUM.append("hata: " + type(e).__name__)
    print("telegram:", TG_DURUM[-1], file=sys.stderr)

def main():
    coins = open(os.path.join(os.path.dirname(__file__), "coins.txt")).read().split()
    btcb = klines("BTCUSDT")
    if not btcb:
        sys.exit("BTC verisi alinamadi")
    btc = btc_map(btcb)
    acik, son, kapanan = [], [], []; ok = 0; yok = []
    cut = (time.time() - SON_SINYAL_GUN * 86400) * 1000
    for coin in coins:
        b = klines(coin + "USDT")
        if not b: yok.append(coin); continue
        ok += 1
        r = run(coin, b, btc)
        if r[0] is None and len(r) == 2: continue
        pos, sigs, trades, info = r
        HACIM.append(info['qv'])
        if pos is not None: acik.append(pos)
        sonuc = {x["t"]: (x["why"], x["R"]) for x in trades}
        kapanan += [x for x in trades if x["cikis_t"] == btcb[-1]["t"]]
        for s in sigs:
            if s["t"] >= cut and s["acildi"]:
                s["sonuc"] = sonuc.get(s["t"]); son.append(s)   # sadece stratejinin gercekten acacagi sinyaller
        time.sleep(0.05)
    hv = sorted(x for x in HACIM if x is not None); HACIM[:] = [round(hv[len(hv)//4],2), round(hv[len(hv)//2],2), round(hv[3*len(hv)//4],2)] if hv else []
    acik.sort(key=lambda s: -s["t"]); son.sort(key=lambda s: -s["t"])
    # ---- Telegram: sadece SON KAPANAN mumda olusan yeni giris ve acil kapat
    son_mum = btcb[-1]["t"]
    msgs = []
    for p in acik:
        if p.get("E") is None and p["t"] == son_mum:
            msgs.append(("🟢 LONG GİRİŞ " if p["d"] == 1 else "🔴 SHORT GİRİŞ ") + p["coin"] + "USDT.P"
                        + f"\nsinyal {fmt(p['sig'])} (şimdi / mum açılışında gir)\nSL {fmt(p['sl'])} | TP {fmt(p['tp'])}"
                        + f"\nmiktar {fmt(p['q'])} | teminat {p['teminat']:.2f} USDT | {KALDIRAC:g}x" + (" | %5 KASA" if p["kasa5"] else "")
                        + f"\nstop olursa kayıp ≈ kasanın %{p['kayip']:.1f}")
        if p.get("acil") and p.get("acil_t") == son_mum:
            msgs.append("⚠️ İŞLEM KAPAT " + p["coin"] + "USDT.P (" + ("LONG" if p["d"] == 1 else "SHORT") + ")\nacil: " + p["acil"] + "\nHEMEN KAPAT")
    for x in kapanan:
        ik = "✅" if x["R"] > 0 else "❌"
        msgs.append(f"{ik} İŞLEM KAPANDI {x['coin']}USDT.P ({'LONG' if x['d'] == 1 else 'SHORT'})\n{x['why']} | çıkış ~{fmt(x['cikis'])} | {x['R']:+.2f}R\n(SL/TP emrin Binance'te çalıştıysa yapacak bir şey yok; çalışmadıysa pozisyonu kapat)")
    lb = btcb[-1]; bm = btc[lb["t"]]
    btc_line = f'BTC {fmt(bm["c"])} · EMA200 {"üstü → long açılabilir" if bm["c"] > bm["e200"] else "altı → short açılabilir"} · son mum %{bm["chg"]:+.1f}'
    durum = f"{ok}/{len(coins)} coin tarandı" + (f" · veri yok: {', '.join(yok)}" if yok else "")
    now = dt.datetime.now(TR).strftime("%d.%m.%Y %H:%M")
    if os.environ.get("TG_TEST") == "true":
        ozet = "\n".join(("LONG " if p["d"] == 1 else "SHORT ") + p["coin"] + f" | SL {fmt(p['sl'])} | TP {fmt(p['tp'])}" for p in acik) or "açık işlem yok"
        telegram(f"✅ Sellciler Tarayıcı bağlandı ({now})\n{durum}\n{btc_line}\n\nAÇIK İŞLEMLER:\n{ozet}")
    if msgs:
        telegram("\n\n".join(msgs) + "\n\n(aynı anda en fazla 2 işlem | SL ve TP emirlerini hemen koy)")
    os.makedirs("docs", exist_ok=True)
    open("docs/index.html", "w", encoding="utf-8").write(page(acik, son, btc_line, durum, now))
    json.dump(dict(guncelleme=now, tani={k: (len(v) if isinstance(v, set) else v) for k, v in TANI.items()}, hacim_medyan=HACIM, telegram=TG_DURUM, tg_test=os.environ.get("TG_TEST", ""), acik=acik, son=son), open("docs/data.json", "w"), default=str, ensure_ascii=False)
    print(durum, "| acik", len(acik), "| son sinyal", len(son))

if __name__ == "__main__":
    main()
