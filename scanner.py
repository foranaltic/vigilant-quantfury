import os
import requests
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
import pytz

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")

# Llista d'actius 24h (Yahoo Finance tickers -> Nom Quantfury)
THERMOMETER = ["BTC-USD", "ETH-USD", "XRP-USD", "BCH-USD", "LTC-USD", "DOT-USD"]
CRYPTO_TARGETS = {
    "BTC-USD": ("BTC/USD", "15.000 $ – 25.000 $"),
    "ETH-USD": ("ETH/USD", "15.000 $ – 25.000 $"),
    "XRP-USD": ("XRP/USD", "10.000 $ – 15.000 $"),
    "BCH-USD": ("BCH/USD", "10.000 $ – 15.000 $"),
    "LTC-USD": ("LTC/USD", "10.000 $ – 15.000 $"),
    "DOT-USD": ("DOT/USD", "10.000 $ – 15.000 $"),
    "ZEC-USD": ("ZEC/USD", "10.000 $ – 15.000 $"),
}
FUTURES_TARGETS = {
    "GC=F": ("GCG7 (Or)", "15.000 $ – 25.000 $"),
    "CL=F": ("CLF7 (Petroli WTI)", "15.000 $ – 25.000 $"),
    "NG=F": ("NGF7 (Gas Natural)", "15.000 $ – 25.000 $"),
}

def send_telegram(msg):
    if not TOKEN or not CHAT_ID:
        print("Falten TELEGRAM_TOKEN o TELEGRAM_CHAT_ID")
        return
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "Markdown"})

def calc_psar(df, iaf=0.02, maxaf=0.2):
    high, low, close = df['High'].values, df['Low'].values, df['Close'].values
    length = len(df)
    psar = close.copy()
    bull = True
    af = iaf
    hp, lp = high[0], low[0]
    for i in range(2, length):
        psar[i] = psar[i-1] + af * (hp - psar[i-1]) if bull else psar[i-1] + af * (lp - psar[i-1])
        reverse = False
        if bull:
            if low[i] < psar[i]:
                bull, reverse, psar[i], lp, af = False, True, hp, low[i], iaf
        else:
            if high[i] > psar[i]:
                bull, reverse, psar[i], hp, af = True, True, lp, high[i], iaf
        if not reverse:
            if bull and high[i] > hp:
                hp, af = high[i], min(af + iaf, maxaf)
            elif not bull and low[i] < lp:
                lp, af = low[i], min(af + iaf, maxaf)
    return pd.Series(psar, index=df.index)

def add_indicators(df):
    df['BB_MID'] = df['Close'].rolling(20).mean()
    std = df['Close'].rolling(20).std()
    df['BB_UP'] = df['BB_MID'] + 2 * std
    df['BB_LOW'] = df['BB_MID'] - 2 * std
    df['SAR'] = calc_psar(df)
    
    delta = df['Close'].diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    min_rsi = rsi.rolling(14).min()
    max_rsi = rsi.rolling(14).max()
    stoch = 100 * (rsi - min_rsi) / (max_rsi - min_rsi).replace(0, np.nan)
    df['STOCH_K'] = stoch.rolling(3).mean()
    return df

def get_data(ticker, interval, period):
    df = yf.download(ticker, interval=interval, period=period, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return add_indicators(df.dropna())

def check_crypto_thermometer():
    greens, reds = 0, 0
    for t in THERMOMETER:
        df1h = get_data(t, "1h", "15d")
        if df1h.empty:
            continue
        df4 = df1h.resample("4h").agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
        df4 = add_indicators(df4)
        last = df4.iloc[-1]
        if last['Close'] > last['BB_MID'] and last['SAR'] < last['Close']:
            greens += 1
        elif last['Close'] < last['BB_MID'] and last['SAR'] > last['Close']:
            reds += 1
    if greens == len(THERMOMETER):
        return "LONG"
    if reds == len(THERMOMETER):
        return "SHORT"
    return "MIXED"

def evaluate_asset(ticker, label, max_val, allowed_bias, now_str):
    df1h = get_data(ticker, "1h", "10d")
    df15 = get_data(ticker, "15m", "5d")
    if len(df1h) < 25 or len(df15) < 25:
        return None
    df4h = df1h.resample("4h").agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    df4h = add_indicators(df4h)
    
    c4, c1, c15 = df4h.iloc[-1], df1h.iloc[-1], df15.iloc[-1]
    price = c15['Close']
    
    # Comprovar LONG
    if allowed_bias in ("ALL", "LONG"):
        if (c4['Close'] > c4['BB_MID'] and c4['SAR'] < c4['Close'] and
            c1['Close'] > c1['BB_MID'] and c1['SAR'] < c1['Close'] and c1['SAR'] > df1h.iloc[-2]['SAR']):
            if price <= c15['BB_UP'] and c15['STOCH_K'] < 40:
                entry = round(max(c15['BB_MID'], c15['SAR']), 4)
                sl = round(min(c1['SAR'], c1['BB_MID']) * 0.9985, 4)
                risk_pct = (entry - sl) / entry
                if 0.0035 <= risk_pct <= 0.02:
                    tp = round(entry + (entry - sl) * 1.7, 4)
                    kind = "ORDEN DE COMPRA LÍMITE" if price > c15['BB_MID'] else "ORDEN DE COMPRA STOP (Condicional)"
                    return f"🟢 *ACTIVA LONG* — `{label}` ({now_str})\n• *Tipus d'ordre:* {kind}\n• *Valor màxim:* {max_val} (Risc màx. 350 $ – 500 $)\n• *Precio:* `{entry}`\n• *Orden de stop:* `{sl}`\n• *Orden de target:* `{tp}` *(1:1,7)*"

    # Comprovar SHORT
    if allowed_bias in ("ALL", "SHORT"):
        if (c4['Close'] < c4['BB_MID'] and c4['SAR'] > c4['Close'] and
            c1['Close'] < c1['BB_MID'] and c1['SAR'] > c1['Close'] and c1['SAR'] < df1h.iloc[-2]['SAR']):
            if price >= c15['BB_LOW'] and c15['STOCH_K'] > 60:
                entry = round(min(c15['BB_MID'], c15['SAR']), 4)
                sl = round(max(c1['SAR'], c1['BB_MID']) * 1.0015, 4)
                risk_pct = (sl - entry) / entry
                if 0.0035 <= risk_pct <= 0.02:
                    tp = round(entry - (sl - entry) * 1.7, 4)
                    kind = "ORDEN DE VENTA LÍMITE" if price < c15['BB_MID'] else "ORDEN DE VENTA STOP (Condicional)"
                    return f"🔴 *ACTIVA SHORT* — `{label}` ({now_str})\n• *Tipus d'ordre:* {kind}\n• *Valor màxim:* {max_val} (Risc màx. 350 $ – 500 $)\n• *Precio:* `{entry}`\n• *Orden de stop:* `{sl}`\n• *Orden de target:* `{tp}` *(1:1,7)*"
    return None

def main():
    tz = pytz.timezone("Europe/Madrid")
    now = datetime.now(tz)
    now_str = now.strftime("%H:%M h")
    
    # Candau Nocturn (22:30 h - 09:00 h) i Quarantena EUA (13:45 h - 15:45 h)
    mins = now.hour * 60 + now.minute
    if mins >= 22 * 60 + 30 or mins < 9 * 60 or (13 * 60 + 45 <= mins < 15 * 60 + 45):
        return


    signals = []
    # 1. Bloc Cripto amb Termòmetre
    thermo = check_crypto_thermometer()
    if thermo in ("LONG", "SHORT"):
        for t, (lbl, mval) in CRYPTO_TARGETS.items():
            sig = evaluate_asset(t, lbl, mval, thermo, now_str)
            if sig:
                signals.append(sig)
            
    # 2. Futurs 24h
    for t, (lbl, mval) in FUTURES_TARGETS.items():
        sig = evaluate_asset(t, lbl, mval, "ALL", now_str)
        if sig:
            signals.append(sig)

    for s in signals[:2]:
        send_telegram(s)

    if not signals:
        send_telegram(f"✅ *Vigilant Actiu* ({now_str}) — Termòmetre Cripto: `{thermo}` | Sense entrades ara mateix.")

if __name__ == "__main__":
    main()
