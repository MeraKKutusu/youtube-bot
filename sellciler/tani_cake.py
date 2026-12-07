"""Tani: CAKE sinyalinde tarayici ile v4.4 neden ayrisiyor? Kosullari mum mum yazar."""
import json, os, sys, time, datetime as dt
import tarayici as T
COIN = os.environ.get("COIN", "CAKE")
out = {}
btcb = T.klines("BTCUSDT"); btc = T.btc_map(btcb)
b = T.klines(COIN + "USDT")
pos, sigs, trades, info = T.run(COIN, b, btc)
f = lambda t: dt.datetime.fromtimestamp(t/1000, T.TR).strftime("%d.%m %H:%M")
out["son_mum"] = f(b[-1]["t"]); out["canli"] = T.CANLI.get(COIN+"USDT")
out["trades"] = [dict(giris=f(x["t"]), d=x["d"], sig=x["sig"], sl=x["sl"], tp=x["tp"], why=x["why"], R=round(x["R"],2), cikis=f(x["cikis_t"])) for x in trades if x["t"] > b[-1]["t"] - 60*86400000]
out["sinyaller"] = [dict(t=f(s["t"]), d=s["d"], sig=s["sig"], sl=s["sl"], tp=s["tp"], acildi=s["acildi"], qv=round(s["qv"],2)) for s in sigs if s["t"] > b[-1]["t"] - 60*86400000]
out["pos"] = None if pos is None else {k: pos[k] for k in ("t","d","sig","sl","tp")}
# son 8 mumun kosul dokumu
n = len(b); o=[x["o"] for x in b]; h=[x["h"] for x in b]; l=[x["l"] for x in b]; c=[x["c"] for x in b]
e50,e200,rs,at = T.ema(c,50),T.ema(c,200),T.rsi(c),T.atr(b)
def pivots(mode):
    res=[]; L,R=12,4
    for i in range(n):
        if i>=L+R:
            j=i-R
            left=h[j-L:j]; right=h[j+1:i+1]
            if mode=="tarayici": ok = h[j]==max(h[j-L:i+1]) and h[j]>max(left)
            elif mode=="kati": ok = h[j]>max(left) and h[j]>max(right)
            else: ok = h[j]>=max(left) and h[j]>max(right)
            if ok: res.append((i, h[j], rs[j]))
    return res
dok=[]
for i in range(n-8, n):
    bt = btc.get(b[i]["t"]); zw = at[i]*0.55; hi2=max(h[i],h[i-1]); cr=max(h[i]-l[i],1e-12)
    satir=dict(mum=f(b[i]["t"]), o=o[i], h=h[i], l=l[i], c=c[i], e200=round(e200[i],4), e50=round(e50[i],4), rsi=round(rs[i],2), rsi_onceki=round(rs[i-1],2),
               mx3=round(max(rs[i],rs[i-1],rs[i-2]),2), atr=round(at[i],4),
               bearRev = c[i]<o[i] and c[i]<c[i-1] and (h[i]-c[i])/cr>=0.5,
               btc=dict(c=bt["c"], e200=round(bt["e200"],1), e50=round(bt["e50"],1), r=round(bt["r"],1)) if bt else None)
    for mode in ("tarayici","kati","sol_esit"):
        lv=[(p,r) for (k,p,r) in pivots(mode) if k<=i][-22:]
        aR=aRR=None
        for p,r in lv:
            if abs(hi2-p)<=zw*1.6: aR,aRR=p,r
        satir["direnc_"+mode]=dict(aR=aR, aRR=None if aRR is None else round(aRR,2), son5=[round(p,4) for p,_ in lv[-5:]])
    dok.append(satir)
out["dokum"]=dok
os.makedirs("tani", exist_ok=True)
json.dump(out, open(f"tani/{COIN}.json","w"), indent=1, default=str, ensure_ascii=False)
print(json.dumps(out, indent=1, default=str, ensure_ascii=False)[:6000])
