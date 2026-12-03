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
RISK_SHORT  = float(os.environ.get("RISK_SHORT", "5.0"))  # SHORT: tek islemde en fazla kayip, kasanin %'si (0.94 kayma payi ile -> ~%4.7)
RISK_LONG   = float(os.environ.get("RISK_LONG", "2.0"))   # LONG: backtest'te zayif -> dusuk risk (~%1.9). 0 = long kapali
MAKS_ACIK   = 2         # ayni anda en fazla acik islem
DD_KADEME   = [(float(a), float(b)) for a, b in (x.split(":") for x in os.environ.get("DD_KADEME", "20:0.25,10:0.5").split(",") if x)]
                        # sistem kasasi zirveden >= %20 dususte risk x0.25, >= %10 dususte x0.5 (buyukten kucuge)
MIN_RR_CANLI = 0.8      # mesaj aninda kalan kazanc/risk bunun altindaysa "GIRME"
ILK_GUN     = 120       # durum dosyasi yoksa portfoy bu kadar gun geriden baslatilir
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

CANLI = {}                 # sembol -> su an acik (kapanmamis) 4H mum

def klines(sym):
    last = None
    for base in API:
        url = f"{base}?symbol={sym}&interval=4h&limit={LIMIT}"
        for _ in range(3):
            try:
                with urllib.request.urlopen(url, timeout=20) as r:
                    rows = json.loads(r.read())
                now = time.time() * 1000
                canli = [x for x in rows if x[6] >= now]
                if canli: CANLI[sym] = dict(t=int(canli[-1][0]), o=float(canli[-1][1]), h=float(canli[-1][2]), l=float(canli[-1][3]), c=float(canli[-1][4]))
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
                pct = (d * (px - pos["E"]) - costRt * pos["E"]) * pos["q"] / KASA * 100
                trades.append(dict(pos, cikis=px, why=why, R=r, pct=pct, cikis_t=b[i]["t"])); pos = None; last_exit = i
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
        mk = RISK_LONG if d == 1 else RISK_SHORT
        if mk <= 0: continue
        slraw = (min(l[i], l[i-1], aS - zw) - 0.55 * at[i]) if d == 1 else (max(h[i], h[i-1], aR + zw) + 0.55 * at[i])
        rd = min(max(abs(c[i] - slraw), 1.2 * at[i]), 2.8 * at[i])
        uR = rd + c[i] * costRt
        qF = KASA * TEMINAT_PCT / 100 * KALDIRAC / c[i]
        qC = KASA * KALDIRAC * 0.95 / c[i]
        qL = KASA * mk * 0.94 / 100 / uR
        q = min(qF, qC, qL)
        sig = dict(coin=coin, d=d, t=b[i]["t"], sig=c[i], sl=c[i] - d * rd, tp=c[i] + d * TP_R * rd, rd=rd,
                   q=q, teminat=q * c[i] / KALDIRAC, kayip=q * uR / KASA * 100, kasa5=qL < min(qF, qC), tavan=mk,
                   uygun=(not big) and volOk, neden=("büyük coin" if big else "hacim düşük" if not volOk else ""))
        canOpen = pos is None and pend is None and (i - last_exit >= 2) and sig["uygun"]
        sig["acildi"] = canOpen
        signals.append(sig)
        if canOpen:
            pend = sig
    if pend is not None:        # son mumda sinyal: emir bir sonraki acilista dolacak
        pos = dict(pend, E=None, bar=n)
    return pos, signals, trades, dict(qv=qv[-1], son=b[-1]["c"], big=big)


# ---------------------------------------------------------------- portfoy (en fazla 2 islem + dususte risk azaltma)
def dd_yuzde(eq, pk):
    return (pk - eq) / pk * 100 if pk > 0 else 0.0

def dd_carpan(eq, pk):
    dd = dd_yuzde(eq, pk)
    for esik, k in sorted(DD_KADEME, reverse=True):
        if dd >= esik: return k
    return 1.0

class Coin:
    """Bir coinin mumlari + cikis kontrolu icin hazir hesaplar (run ile AYNI kurallar)."""
    def __init__(self, b):
        self.b = b; self.idx = {x["t"]: i for i, x in enumerate(b)}
        self.avg20 = sma([x["h"] - x["l"] for x in b], 20)

def cikis_bul(p, cv, btc):
    """Kabul edilen islemin sonucu. run() icindeki cikis kurallarinin birebir aynisi.
    Doner: None (giris mumu henuz kapanmadi / veri yok) | dict(acik=True, E, acil, acil_t) | dict(acik=False, why, px, cikis_t, E, R, pct)."""
    b = cv.b; e = cv.idx.get(p["t"] + H4)
    if e is None: return None
    E = b[e]["o"]; d = p["d"]; acil = None; acil_t = None; costRt = 2 * MALIYET / 100
    for i in range(e, len(b)):
        x = b[i]; why = px = None
        if acil:
            why, px = "İŞLEM KAPAT (acil)", x["o"]
        else:
            hitS = x["l"] <= p["sl"] if d == 1 else x["h"] >= p["sl"]
            hitT = x["h"] >= p["tp"] if d == 1 else x["l"] <= p["tp"]
            if hitS: why, px = "STOP", (min(x["o"], p["sl"]) if d == 1 else max(x["o"], p["sl"]))
            elif hitT: why, px = "TP", (max(x["o"], p["tp"]) if d == 1 else min(x["o"], p["tp"]))
        if why:
            R = d * (px - E) / p["rd"] - costRt * E / p["rd"]
            pct = (d * (px - E) - costRt * E) * p["q"] / KASA * 100
            return dict(acik=False, why=why, px=px, cikis_t=x["t"], E=E, R=R, pct=pct, acil=acil)
        bt = btc.get(x["t"])
        btc_ag = bt is not None and ((d == 1 and bt["chg"] <= -BTC_ACIL) or (d == -1 and bt["chg"] >= BTC_ACIL))
        shock = cv.avg20[i] and (x["h"] - x["l"]) >= SOK_KAT * cv.avg20[i] and ((d == 1 and x["c"] < x["o"]) or (d == -1 and x["c"] > x["o"]))
        if btc_ag or shock:
            acil = ("BTC %" + format(bt["chg"], ".1f")) if btc_ag else "aşırı mum"; acil_t = x["t"]
    return dict(acik=True, E=E, acil=acil, acil_t=acil_t)

ANAHTAR = ("coin", "d", "t", "sig", "sl", "tp", "rd", "q", "teminat", "kayip", "kasa5", "tavan")

def portfoy(adaylar, durum, coins, btc, son_mum=None, canli_kontrol=None, sira=None):
    """Sinyalleri zaman sirasiyla isler: ayni anda en fazla MAKS_ACIK islem, risk = taban x dusus carpani.
    Karar bir kez verilir ve durum'da saklanir (sonraki calismalar degistirmez).
    adaylar : run() sinyalleri (sadece acildi=True olanlar), coins: coin -> Coin
    durum   : {eq, pk, son_g, acik[], gecmis[], atlanan[]} (bos ise sifirdan)
    son_mum : son KAPANMIS mumun zamani; canli: bu calismada bu mumda olusan sinyale anlik fiyat kontrolu yapar
    sira    : esit zamanli sinyallerde coin onceligi (yoksa SHORT once, sonra coins.txt sirasi)"""
    eq, pk, son_g = durum["eq"], durum["pk"], durum["son_g"]
    acik = [dict(a) for a in durum["acik"]]; gecmis = list(durum["gecmis"]); atlanan = list(durum.get("atlanan", []))
    yeni_kapanan, yeni_kabul = [], []
    cache = {}
    def sonuc(a):
        k = (a["coin"], a["t"])
        if k not in cache:
            cv = coins.get(a["coin"]); cache[k] = cikis_bul(a, cv, btc) if cv else None
        return cache[k]
    def kapat_kadar(g):
        nonlocal eq, pk
        hazir = []
        for a in acik:
            r = sonuc(a)
            if r and not r["acik"] and (r["cikis_t"] < g or (r["cikis_t"] == g and r["why"].startswith("İŞLEM"))):
                hazir.append((r["cikis_t"], a, r))
        for _, a, r in sorted(hazir, key=lambda z: z[0]):
            acik.remove(a)
            eq += a["eq_giris"] * r["pct"] * a["k"] / 100; pk = max(pk, eq)
            kayit = dict(a, E=r["E"], cikis=r["px"], why=r["why"], R=r["R"], pct=r["pct"] * a["k"], cikis_t=r["cikis_t"], eq_sonra=eq)
            gecmis.append(kayit); yeni_kapanan.append(kayit)
    def kapaniyor(a, g):
        """Acil kapanisi g aninda (mum acilisinda) yapilacak islem: yer kaplamaz, sonucu veri gelince islenir."""
        r = sonuc(a)
        return bool(r and r["acik"] and r["acil_t"] is not None and r["acil_t"] + H4 <= g)
    sira = sira or {c: i for i, c in enumerate(coins)}
    yeni = sorted((s for s in adaylar if s["t"] + H4 > son_g), key=lambda s: (s["t"], 0 if s["d"] == -1 else 1, sira.get(s["coin"], 9999)))
    for s in yeni:
        g = s["t"] + H4
        kapat_kadar(g)
        neden = None
        if son_mum is not None and s["t"] < son_mum: neden = "geç fark edildi (önceki çalışma kaçırdı)"
        elif sum(1 for a in acik if not kapaniyor(a, g)) >= MAKS_ACIK: neden = f"{MAKS_ACIK} işlem dolu"
        elif any(a["coin"] == s["coin"] for a in acik): neden = "bu coinde açık işlem var"
        elif canli_kontrol and s["t"] == son_mum: neden = canli_kontrol(s)
        if neden:
            atlanan.append(dict({k: s[k] for k in ANAHTAR}, neden=neden))
            continue
        k = dd_carpan(eq, pk)
        a = dict({k_: s[k_] for k_ in ANAHTAR}, k=k, eq_giris=eq, dd_giris=round(dd_yuzde(eq, pk), 1))
        acik.append(a); yeni_kabul.append(a)
    if yeni: son_g = max(son_g, max(s["t"] + H4 for s in yeni))
    kapat_kadar(float("inf"))
    for a in acik:                       # acik islemlerin anlik durumu (acil uyari, giris fiyati)
        r = sonuc(a)
        if r and r["acik"]: a.update(E=r["E"], acil=r["acil"], acil_t=r["acil_t"])
    yeni_durum = dict(eq=eq, pk=pk, son_g=son_g, acik=acik, gecmis=gecmis[-150:], atlanan=atlanan[-60:])
    return yeni_durum, yeni_kabul, yeni_kapanan

# ---------------------------------------------------------------- canli fiyat kontrolu (mesaj aninda)
def canli_plan(s, k=1.0):
    """Sinyal mumundan sonra acilan mumun su anki fiyatiyla: SL/TP goruldu mu, kalan kazanc/risk, guncel miktar."""
    cn = CANLI.get(s["coin"] + "USDT"); d = s["d"]; costRt = 2 * MALIYET / 100
    if not cn or cn["t"] != s["t"] + H4:
        cur, hi, lo = s["sig"], s["sig"], s["sig"]; kaynak = "sinyal"
    else:
        cur, hi, lo = cn["c"], cn["h"], cn["l"]; kaynak = "anlık"
    if (d == -1 and hi >= s["sl"]) or (d == 1 and lo <= s["sl"]): return dict(girme="SL seviyesi bu mumda zaten görüldü", cur=cur, kaynak=kaynak)
    if (d == -1 and lo <= s["tp"]) or (d == 1 and hi >= s["tp"]): return dict(girme="TP seviyesi bu mumda zaten görüldü", cur=cur, kaynak=kaynak)
    risk = abs(s["sl"] - cur); odul = abs(cur - s["tp"])
    rr = odul / risk if risk > 0 else 0
    if rr < MIN_RR_CANLI: return dict(girme=f"fiyat hedefe yaklaştı (kalan kazanç/risk {rr:.2f})", cur=cur, kaynak=kaynak)
    uR = risk + cur * costRt
    qF = KASA * TEMINAT_PCT / 100 * KALDIRAC / cur; qC = KASA * KALDIRAC * 0.95 / cur
    qL = KASA * s["tavan"] * k * 0.94 / 100 / uR
    q = min(qF * k, qC, qL)
    return dict(girme=None, cur=cur, kaynak=kaynak, rr=rr, q=q, teminat=q * cur / KALDIRAC, kayip=q * uR / KASA * 100, kasa_sinir=qL <= min(qF * k, qC))

# ---------------------------------------------------------------- vadeli (perpetual) listesi
def vadeli_semboller():
    for url in ("https://fapi.binance.com/fapi/v1/exchangeInfo",):
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                info = json.loads(r.read())
            return {x["symbol"] for x in info.get("symbols", []) if x.get("contractType") == "PERPETUAL" and x.get("status") == "TRADING"}
        except Exception as e:
            print("vadeli listesi alinamadi:", type(e).__name__, file=sys.stderr)
    return None

# ---------------------------------------------------------------- yazim yardimcilari
def fmt(x):
    if x is None: return "-"
    if x >= 100: return f"{x:,.2f}"
    if x >= 1: return f"{x:.4f}"
    return f"{x:.6g}"

def saat(ms, fmt_="%d.%m %H:%M"):
    return dt.datetime.fromtimestamp(ms / 1000, TR).strftime(fmt_)

def yon_ad(d): return "LONG" if d == 1 else "SHORT"

def page(durum, acik_bilgi, kapanan, atlanan, sinyaller, btc_line, tarama, now):
    css = """body{background:#0b1120;color:#e2e8f0;font:15px -apple-system,system-ui,sans-serif;margin:0;padding:12px}
h1{font-size:18px;margin:4px 0 2px;color:#facc15}.k{color:#94a3b8;font-size:13px}h2{font-size:16px;margin:18px 0 8px}
.c{background:#111827;border:1px solid #1f2937;border-radius:10px;padding:10px 12px;margin:8px 0}
.L{border-left:5px solid #22c55e}.S{border-left:5px solid #ef4444}.A{border-left:5px solid #f97316}.G{border-left:5px solid #475569}
.t{font-weight:700;font-size:16px}.g{color:#4ade80}.r{color:#f87171}.o{color:#fb923c;font-weight:700}
.row{display:flex;justify-content:space-between;gap:8px;margin-top:4px}.x{color:#64748b;font-size:12px;margin-top:20px}
.box{display:flex;gap:8px;flex-wrap:wrap}.box div{background:#111827;border:1px solid #1f2937;border-radius:10px;padding:8px 10px;flex:1;min-width:90px}
.box b{display:block;font-size:17px}"""
    dd = dd_yuzde(durum["eq"], durum["pk"]); k = dd_carpan(durum["eq"], durum["pk"])
    kart_k = "g" if k == 1 else "o"
    ust = (f'<div class="box"><div><span class="k">Açık işlem</span><b>{len(durum["acik"])} / {MAKS_ACIK}</b></div>'
           f'<div><span class="k">Zirveden düşüş</span><b class="{"g" if dd < 10 else "o"}">%{dd:.1f}</b></div>'
           f'<div><span class="k">Risk çarpanı</span><b class="{kart_k}">×{k:g}</b></div></div>')
    def acik_kart(a):
        cls = "A" if a.get("acil") else ("L" if a["d"] == 1 else "S")
        acil = f'<div class="o">⚠ İŞLEM KAPAT — acil: {a["acil"]}</div>' if a.get("acil") else ""
        giris = f'giriş ~{fmt(a["E"])}' if a.get("E") else f'sinyal {fmt(a["sig"])} → <b>bu mum açılışında gir</b>'
        cn = CANLI.get(a["coin"] + "USDT"); simdi = ""
        if cn and a.get("E"):
            r_ = a["d"] * (cn["c"] - a["E"]) / a["rd"]
            simdi = f' · şimdi {fmt(cn["c"])} (<span class="{"g" if r_ >= 0 else "r"}">{r_:+.2f}R</span>)'
        return (f'<div class="c {cls}"><div class="t {"g" if a["d"]==1 else "r"}">{yon_ad(a["d"])} {a["coin"]}USDT.P</div>{acil}'
                f'<div class="row"><span>{giris}{simdi}</span><span class="k">{saat(a["t"] + H4)}</span></div>'
                f'<div class="row"><span class="r">SL {fmt(a["sl"])}</span><span class="g">TP {fmt(a["tp"])}</span></div>'
                f'<div class="k">risk ×{a["k"]:g} · stop olursa kayıp ≈ kasanın %{a["kayip"] * a["k"]:.1f}</div></div>')
    def kapanan_kart(x):
        ok = x["R"] > 0
        return (f'<div class="c G"><div class="row"><span><b>{yon_ad(x["d"])} {x["coin"]}</b> · {x["why"]}</span>'
                f'<span class="{"g" if ok else "r"}"><b>{x["R"]:+.2f}R</b> (kasa {x["pct"]:+.1f}%)</span></div>'
                f'<div class="k">{saat(x["t"] + H4)} → {saat(x["cikis_t"])} · giriş {fmt(x["E"])} · çıkış {fmt(x["cikis"])}</div></div>')
    def atlanan_kart(x):
        return (f'<div class="c G"><div class="row"><span>{yon_ad(x["d"])} {x["coin"]} · sinyal {fmt(x["sig"])}</span><span class="k">{saat(x["t"])}</span></div>'
                f'<div class="k">girilmedi: {x["neden"]}</div></div>')
    acik_html = "".join(acik_kart(a) for a in acik_bilgi) or '<div class="c k">Şu an açık işlem yok.</div>'
    kap_html = "".join(kapanan_kart(x) for x in kapanan) or '<div class="c k">Henüz kapanan işlem yok.</div>'
    atl_html = "".join(atlanan_kart(x) for x in atlanan) or '<div class="c k">Atlanan sinyal yok.</div>'
    return f"""<!doctype html><html lang="tr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="refresh" content="900"><title>Sellciler Tarayıcı</title><style>{css}</style></head><body>
<h1>SELLCİLER TARAYICI</h1><div class="k">Güncelleme: {now} (TR) · kasa ayarı {KASA:g} USDT · %{TEMINAT_PCT:g} teminat × {KALDIRAC:g}x · tek işlem en fazla: SHORT %{RISK_SHORT * 0.94:.1f}, LONG %{RISK_LONG * 0.94:.1f}</div>
<div class="k">{btc_line}</div><div class="k">{tarama}</div>
<h2>DURUM</h2>{ust}
<div class="k">Risk çarpanı sistemin kendi işlem geçmişinden hesaplanır: zirveden %10 düşüşte ×0,5, %20 düşüşte ×0,25. Mesajdaki miktar buna göredir.</div>
<h2>AÇIK İŞLEMLER ({len(acik_bilgi)})</h2>{acik_html}
<div class="k">Aynı anda en fazla {MAKS_ACIK} işlem. Girdiğin işlemde SL ve TP emirlerini Binance'e hemen koy.</div>
<h2>SON KAPANANLAR</h2>{kap_html}
<h2>GİRİLMEYEN SİNYALLER ({SON_SINYAL_GUN} gün)</h2>{atl_html}
<div class="x">Fiyatlar Binance spot 4H verisinden; vadeli (.P) fiyat çok yakındır. Kasa ayarı gerçek bakiyenden farklıysa güncelle. Yatırım tavsiyesi değildir.</div>
</body></html>"""

TG_DURUM = []

def telegram(text):
    tok, chat = os.environ.get("TG_TOKEN", "").strip(), os.environ.get("TG_CHAT", "").strip()
    if not tok or not chat:
        TG_DURUM.append("eksik: " + ("TG_TOKEN " if not tok else "") + ("TG_CHAT" if not chat else ""))
        return False
    if not text: return True
    data = json.dumps(dict(chat_id=chat, text=text[:4000], disable_web_page_preview=True)).encode()
    req = urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage", data=data, headers={"Content-Type": "application/json"})
    for deneme in range(3):
        try:
            urllib.request.urlopen(req, timeout=20).read()
            TG_DURUM.append("gonderildi"); return True
        except urllib.error.HTTPError as e:
            TG_DURUM.append(f"hata {e.code}: " + e.read().decode(errors="ignore")[:200])
            if e.code < 500 and e.code != 429: break
        except Exception as e:
            TG_DURUM.append("hata: " + type(e).__name__)
        time.sleep(2 + 3 * deneme)
    print("telegram:", TG_DURUM[-1], file=sys.stderr)
    return False

def telegram_parcali(parcalar, son_not=""):
    """Mesajlari 3800 karakteri gecmeyecek sekilde birlestirip gonderir. Basarili gonderilen parcalarin indekslerini doner."""
    gonderilen, grup, uz = [], [], 0
    def yolla():
        if grup and telegram("\n\n".join(p for _, p in grup) + son_not):
            gonderilen.extend(i for i, _ in grup)
    for i, p in enumerate(parcalar):
        if grup and uz + len(p) > 3600:
            yolla(); grup.clear(); uz = 0
        grup.append((i, p)); uz += len(p) + 2
    yolla()
    return gonderilen

# ---------------------------------------------------------------- ana akis
def onceki_oku():
    try:
        return json.load(open(os.environ.get("ONCEKI", "onceki.json"), encoding="utf-8"))
    except Exception:
        return {}

def main():
    coins_all = open(os.path.join(os.path.dirname(__file__), "coins.txt")).read().split()
    vadeli = vadeli_semboller()
    vadeli_yok = [c for c in coins_all if vadeli is not None and c + "USDT" not in vadeli]
    coins = [c for c in coins_all if c not in vadeli_yok]
    btcb = klines("BTCUSDT")
    if not btcb:
        sys.exit("BTC verisi alinamadi")
    btc = btc_map(btcb); son_mum = btcb[-1]["t"]
    onceki = onceki_oku()
    gonderilen = set(onceki.get("gonderilen", []))
    durum = onceki.get("portfoy")
    ilk = not durum
    if ilk:   # ilk calisma: portfoyu ILK_GUN geriden baslat; eski formattaki gonderilmis girisleri tekrar gonderme
        durum = dict(eq=100.0, pk=100.0, son_g=son_mum - ILK_GUN * 86400 * 1000, acik=[], gecmis=[], atlanan=[])
        for p in onceki.get("acik", []):
            gonderilen.add(f"giris:{p['coin']}:{p['t']}")
    cvs, adaylar, yok = {}, [], []
    for coin in coins:
        b = klines(coin + "USDT")
        if not b: yok.append(coin); continue
        cvs[coin] = Coin(b)
        r = run(coin, b, btc)
        if r[0] is None and len(r) == 2: continue
        pos, sigs, trades, info = r
        HACIM.append(info["qv"])
        adaylar += [s for s in sigs if s["acildi"]]
        time.sleep(0.05)
    def kontrol(s):
        cp = canli_plan(s, dd_carpan(durum["eq"], durum["pk"]))
        return cp["girme"]
    yeni, kabul, kapanan = portfoy(adaylar, durum, cvs, btc, son_mum=None if ilk else son_mum, canli_kontrol=None if ilk else kontrol)
    # ilk calismada bu mumun yeni sinyali icin canli kontrol yine de yapilsin (mesaj atilacaksa)
    hv = sorted(x for x in HACIM if x is not None); HACIM[:] = [round(hv[len(hv)//4], 2), round(hv[len(hv)//2], 2), round(hv[3*len(hv)//4], 2)] if hv else []
    # ---- Telegram
    msgs, anahtarlar = [], []
    def ekle(anahtar, metin):
        if anahtar in gonderilen: return
        msgs.append(metin); anahtarlar.append(anahtar)
    k_simdi = dd_carpan(yeni["eq"], yeni["pk"])
    for a in kabul:
        if a["t"] != son_mum: continue
        cp = canli_plan(a, a["k"])
        if cp["girme"]:
            ekle(f"giris:{a['coin']}:{a['t']}", f"⛔ {yon_ad(a['d'])} {a['coin']}USDT.P — GİRME\n{cp['girme']} (fiyat {fmt(cp['cur'])})")
            yeni["acik"] = [x for x in yeni["acik"] if not (x["coin"] == a["coin"] and x["t"] == a["t"])]
            yeni["atlanan"].append(dict({k: a[k] for k in ANAHTAR}, neden=cp["girme"]))
            continue
        risk_not = "" if a["k"] == 1 else f"\n⚠️ sistem zirveden %{a['dd_giris']:.0f} düşüşte → risk ×{a['k']:g}"
        ekle(f"giris:{a['coin']}:{a['t']}", ("🟢 LONG GİRİŞ " if a["d"] == 1 else "🔴 SHORT GİRİŞ ") + a["coin"] + "USDT.P"
             + f"\n{'şimdi' if cp['kaynak'] == 'anlık' else 'sinyal'} {fmt(cp['cur'])} → şimdi gir (kalan kazanç/risk {cp['rr']:.2f})"
             + f"\nSL {fmt(a['sl'])} | TP {fmt(a['tp'])}"
             + f"\nmiktar {fmt(cp['q'])} | teminat {cp['teminat']:.2f} USDT | {KALDIRAC:g}x" + (f" | %{a['tavan'] * a['k']:g} KASA" if cp["kasa_sinir"] else "")
             + f"\nstop olursa kayıp ≈ kasanın %{cp['kayip']:.1f}" + risk_not
             + "\n(fiyat bundan çok uzaklaştıysa girme)")
    for x in kapanan:
        if ilk: gonderilen.add(f"kapat:{x['coin']}:{x['t']}"); continue
        ik = "✅" if x["R"] > 0 else "❌"
        ekle(f"kapat:{x['coin']}:{x['t']}", f"{ik} İŞLEM KAPANDI {x['coin']}USDT.P ({yon_ad(x['d'])})\n{x['why']} | çıkış ~{fmt(x['cikis'])} | {x['R']:+.2f}R (kasa {x['pct']:+.1f}%)"
             + "\n(SL/TP emrin Binance'te çalıştıysa yapacak bir şey yok; çalışmadıysa pozisyonu kapat)")
    for a in yeni["acik"]:
        if a.get("acil") and a.get("acil_t") == son_mum:
            ekle(f"acil:{a['coin']}:{a['t']}", f"⚠️ İŞLEM KAPAT {a['coin']}USDT.P ({yon_ad(a['d'])})\nacil: {a['acil']}\nHEMEN KAPAT")
        elif ilk and a.get("acil"):
            gonderilen.add(f"acil:{a['coin']}:{a['t']}")
    lb = btcb[-1]; bm = btc[lb["t"]]
    btc_line = f'BTC {fmt(bm["c"])} · EMA200 {"üstü → long açılabilir" if bm["c"] > bm["e200"] else "altı → short açılabilir"} · son mum %{bm["chg"]:+.1f}'
    tarama = (f"{len(cvs)}/{len(coins)} coin tarandı" + (f" · veri yok: {', '.join(yok)}" if yok else "")
              + (f" · vadelide yok (taranmadı): {', '.join(vadeli_yok)}" if vadeli_yok else "")
              + ("" if vadeli is not None else " · vadeli listesi alınamadı, kontrol edilmedi"))
    now = dt.datetime.now(TR).strftime("%d.%m.%Y %H:%M")
    if os.environ.get("TG_TEST") == "true":
        ozet = "\n".join(f"{yon_ad(p['d'])} {p['coin']} | SL {fmt(p['sl'])} | TP {fmt(p['tp'])}" for p in yeni["acik"]) or "açık işlem yok"
        telegram(f"✅ Sellciler Tarayıcı bağlandı ({now})\n{tarama}\n{btc_line}\nzirveden düşüş %{dd_yuzde(yeni['eq'], yeni['pk']):.1f} · risk ×{k_simdi:g}\n\nAÇIK İŞLEMLER:\n{ozet}")
    if msgs:
        ok = telegram_parcali(msgs, f"\n\n(aynı anda en fazla {MAKS_ACIK} işlem | SL ve TP emirlerini hemen koy)")
        gonderilen.update(anahtarlar[i] for i in ok)
    cut = (time.time() - SON_SINYAL_GUN * 86400) * 1000
    kap_son = sorted([x for x in yeni["gecmis"] if x["cikis_t"] >= cut - 7 * 86400 * 1000], key=lambda x: -x["cikis_t"])[:12]
    atl_son = sorted([x for x in yeni["atlanan"] if x["t"] >= cut], key=lambda x: -x["t"])[:15]
    os.makedirs("docs", exist_ok=True)
    open("docs/index.html", "w", encoding="utf-8").write(page(yeni, sorted(yeni["acik"], key=lambda a: -a["t"]), kap_son, atl_son, adaylar, btc_line, tarama, now))
    json.dump(dict(guncelleme=now, surum=2, tani={k: (len(v) if isinstance(v, set) else v) for k, v in TANI.items()}, hacim_medyan=HACIM,
                   telegram=TG_DURUM, tg_test=os.environ.get("TG_TEST", ""), ilk_calisma=ilk, vadeli_yok=vadeli_yok,
                   ayarlar=dict(KASA=KASA, RISK_SHORT=RISK_SHORT, RISK_LONG=RISK_LONG, MAKS_ACIK=MAKS_ACIK, DD_KADEME=DD_KADEME, MIN_HACIM_M=MIN_HACIM_M),
                   portfoy=yeni, gonderilen=sorted(gonderilen, key=lambda s: int(s.rsplit(":", 1)[-1]) if s.rsplit(":", 1)[-1].isdigit() else 0)[-500:], acik=yeni["acik"]),
              open("docs/data.json", "w", encoding="utf-8"), default=str, ensure_ascii=False)
    print(tarama, "| acik", len(yeni["acik"]), "| yeni kabul", len(kabul), "| kapanan", len(kapanan), "| mesaj", len(msgs))

if __name__ == "__main__":
    main()
