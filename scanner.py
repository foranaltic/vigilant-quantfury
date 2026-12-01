import os
import csv
import requests
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime
import pytz

TOKEN = os.environ.get("TELEGRAM_TOKEN")
CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
CSV_FILE = "operacions.csv"

THERMOMETER = ["BTC-USD", "ETH-USD", "XRP-USD", "BCH-USD", "LTC-USD", "DOT-USD"]

CRYPTO_TARGETS = {
    "BTC-USD": ("BTC/USD", "15.000 $ – 25.000 $"),
    "ETH-USD": ("ETH/USD", "15.000 $ – 25.000 $"),
    "XRP-USD": ("XRP/USD", "10.000 $ – 15.000 $"),
    "BCH-USD": ("BCH/USD", "10.000 $ – 15.000 $"),
    "LTC-USD": ("LTC/USD", "10.000 $ – 15.000 $"),
    "DOT-USD": ("DOT/USD", "10.000 $ – 15.000 $"),
    "ZEC-USD": ("ZEC/USD", "10.000 $ – 15.000 $"),
    "HYPE-KRAKEN": ("HYPE/USD", "10.000 $ – 15.000 $"),
}

FUTURES_TARGETS = {
    "GC=F": ("GCG7 (Or)", "15.000 $ – 25.000 $"),
    "CL=F": ("CLF7 (Petroli WTI)", "15.000 $ – 25.000 $"),
    "NG=F": ("NGF7 (Gas Natural)", "15.000 $ – 25.000 $"),
    "^VIX": ("VXZ6 (VIX - Por/Incertesa)", "15.000 $ – 25.000 $"),
}

def send_telegram(msg):
    if not TOKEN or not CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TOKEN}/sendMessage"
    try:
        requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "Markdown"}, timeout=15)
    except Exception:
        pass

def calc_psar(df, iaf=0.02, maxaf=0.2):
    high = df['High'].values
    low = df['Low'].values
    close = df['Close'].values
    length = len(df)
    psar = close.copy()
    if length < 3:
        return pd.Series(psar, index=df.index)
    bull = True
    af = iaf
    hp = high[0]
    lp = low[0]
    for i in range(2, length):
        if bull:
            psar[i] = psar[i - 1] + af * (hp - psar[i - 1])
            psar[i] = min(psar[i], low[i - 1], low[i - 2])
        else:
            psar[i] = psar[i - 1] + af * (lp - psar[i - 1])
            psar[i] = max(psar[i], high[i - 1], high[i - 2])

        reverse = False
        if bull:
            if low[i] < psar[i]:
                bull = False
                reverse = True
                psar[i] = hp
                lp = low[i]
                af = iaf
        else:
            if high[i] > psar[i]:
                bull = True
                reverse = True
                psar[i] = lp
                hp = high[i]
                af = iaf

        if not reverse:
            if bull:
                if high[i] > hp:
                    hp = high[i]
                    af = min(af + iaf, maxaf)
            else:
                if low[i] < lp:
                    lp = low[i]
                    af = min(af + iaf, maxaf)
    return pd.Series(psar, index=df.index)

def add_indicators(df):
    df = df.copy()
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

def get_kraken_ohlc(pair="HYPEUSD", interval=15):
    url = f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval={interval}"
    r = requests.get(url, timeout=15).json()
    if r.get("error"):
        return pd.DataFrame()
    res = r["result"]
    key = [k for k in res.keys() if k != "last"][0]
    rows = res[key]
    df = pd.DataFrame(rows, columns=["Time", "Open", "High", "Low", "Close", "VWAP", "Volume", "Count"])
    df["Date"] = pd.to_datetime(df["Time"], unit="s", utc=True)
    df.set_index("Date", inplace=True)
    for col in ["Open", "High", "Low", "Close"]:
        df[col] = df[col].astype(float)
    return add_indicators(df[["Open", "High", "Low", "Close"]].dropna())

def get_data(ticker, interval, period):
    if ticker == "HYPE-KRAKEN":
        mins = 15 if interval == "15m" else 60
        return get_kraken_ohlc("HYPEUSD", mins)
    df = yf.download(ticker, interval=interval, period=period, progress=False)
    if df is None or df.empty:
        return pd.DataFrame()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return add_indicators(df[["Open", "High", "Low", "Close"]].dropna())

def check_crypto_thermometer():
    greens, reds = 0, 0
    for t in THERMOMETER:
        df1h = get_data(t, "1h", "15d")
        if df1h.empty or len(df1h) < 30:
            return "MIXED"
        df4 = df1h.resample("4h").agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
        if len(df4) < 22:
            return "MIXED"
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

def get_vix_regime():
    df = get_data("^VIX", "1h", "10d")
    if df.empty or len(df) < 22:
        return "N/D"
    last = df.iloc[-1]
    val = round(float(last['Close']), 2)
    if val >= 25:
        estado = "POR ALTA"
    elif val >= 18:
        estado = "INCERTESA"
    else:
        estado = "CALMA"
    return f"{val} ({estado})"

def init_csv():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Data_Obertura", "Actiu", "Direccio", "Preu_Entrada",
                "Stop_Loss", "Target", "Estat", "Data_Tancament",
                "Resultat_R", "Encert_Acumulat_%"
            ])

def update_open_trades(now_str):
    init_csv()
    rows = []
    with open(CSV_FILE, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = list(reader)

    if not rows:
        return set()

    open_assets = set()
    changed = False

    # Calcular estadistica previa
    closed_before = [r for r in rows if r["Estat"] in ("POSITIU", "NEGATIU")]
    wins = sum(1 for r in closed_before if r["Estat"] == "POSITIU")
    total_closed = len(closed_before)

    # Mapa invers etiqueta -> ticker
    label_to_ticker = {}
    for k, (lbl, _) in {**CRYPTO_TARGETS, **FUTURES_TARGETS}.items():
        label_to_ticker[lbl] = k

    for r in rows:
        if r["Estat"] == "OBERTA":
            lbl = r["Actiu"]
            ticker = label_to_ticker.get(lbl)
            if not ticker:
                open_assets.add(lbl)
                continue
            df15 = get_data(ticker, "15m", "2d")
            if df15.empty:
                open_assets.add(lbl)
                continue
            last_candle = df15.iloc[-1]
            hi = float(last_candle["High"])
            lo = float(last_candle["Low"])
            sl = float(r["Stop_Loss"])
            tp = float(r["Target"])
            direction = r["Direccio"]

            outcome = None
            if direction == "LONG":
                if lo <= sl:
                    outcome = ("NEGATIU", "-1.0")
                elif hi >= tp:
                    outcome = ("POSITIU", "+1.7")
            elif direction == "SHORT":
                if hi >= sl:
                    outcome = ("NEGATIU", "-1.0")
                elif lo <= tp:
                    outcome = ("POSITIU", "+1.7")

            if outcome:
                r["Estat"] = outcome[0]
                r["Resultat_R"] = outcome[1]
                r["Data_Tancament"] = now_str
                total_closed += 1
                if outcome[0] == "POSITIU":
                    wins += 1
                win_rate = round((wins / total_closed) * 100, 1)
                r["Encert_Acumulat_%"] = f"{win_rate}%"
                changed = True
            else:
                open_assets.add(lbl)

    if changed:
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            fieldnames = [
                "Data_Obertura", "Actiu", "Direccio", "Preu_Entrada",
                "Stop_Loss", "Target", "Estat", "Data_Tancament",
                "Resultat_R", "Encert_Acumulat_%"
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)

    return open_assets

def append_new_trade(now_full, label, direction, entry, sl, tp):
    init_csv()
    with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow([
            now_full, label, direction, entry, sl, tp, "OBERTA", "", "", ""
        ])

def fmt_price(val):
    if val >= 1000:
        return round(val, 2)
    elif val >= 10:
        return round(val, 3)
    return round(val, 4)

def evaluate_asset(ticker, label, max_val, allowed_bias, now_str):
    df1h = get_data(ticker, "1h", "10d")
    df15 = get_data(ticker, "15m", "5d")
    if df1h.empty or df15.empty or len(df1h) < 25 or len(df15) < 25:
        return None

    df4h = df1h.resample("4h").agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    if len(df4h) < 22:
        return None
    df4h = add_indicators(df4h)

    c4 = df4h.iloc[-1]
    c1 = df1h.iloc[-1]
    p1 = df1h.iloc[-2]
    c15 = df15.iloc[-1]
    price = float(c15['Close'])

    # Només ordres immediates: el preu actual ha d'estar enganxat a la mitjana/SAR 15m (<= 0.35%)
    support_15 = max(float(c15['BB_MID']), float(c15['SAR']))
    resist_15 = min(float(c15['BB_MID']), float(c15['SAR']))

    # LONG IMMEDIAT
    if allowed_bias in ("ALL", "LONG"):
        if (c4['Close'] > c4['BB_MID'] and c4['SAR'] < c4['Close'] and
            c1['Close'] > c1['BB_MID'] and c1['SAR'] < c1['Close'] and c1['SAR'] > p1['SAR']):
            dist_support = (price - support_15) / price
            if price > support_15 and 0 <= dist_support <= 0.0035 and price < float(c15['BB_UP']) and float(c15['STOCH_K']) < 40:
                entry = fmt_price(price)
                low_m = fmt_price(price * 0.9985)
                high_m = fmt_price(price * 1.0015)
                sl_raw = min(float(c1['SAR']), float(c1['BB_MID'])) * 0.9985
                sl = fmt_price(sl_raw)
                risk_pct = (price - sl_raw) / price
                if 0.0035 <= risk_pct <= 0.02:
                    tp = fmt_price(price + (price - sl_raw) * 1.7)
                    msg = (
                        f"🟢 *ACTIVA LONG (IMMEDIATA)* — `{label}` ({now_str})
"
                        f"• *Tipus d'ordre:* COMPRA IMMEDIATA (Mercat / Límite ajustada)
"
                        f"• *Valor màxim:* {max_val} (Risc màx. 350 $ – 500 $)
"
                        f"• *Precio orientatiu:* `{entry}` *(Marge vàlid: {low_m} – {high_m})*
"
                        f"• *Orden de stop:* `{sl}`
"
                        f"• *Orden de target:* `{tp}` *(1:1,7)*"
                    )
                    return ("LONG", entry, sl, tp, msg)

    # SHORT IMMEDIAT
    if allowed_bias in ("ALL", "SHORT"):
        if (c4['Close'] < c4['BB_MID'] and c4['SAR'] > c4['Close'] and
            c1['Close'] < c1['BB_MID'] and c1['SAR'] > c1['Close'] and c1['SAR'] < p1['SAR']):
            dist_resist = (resist_15 - price) / price
            if price < resist_15 and 0 <= dist_resist <= 0.0035 and price > float(c15['BB_LOW']) and float(c15['STOCH_K']) > 60:
                entry = fmt_price(price)
                low_m = fmt_price(price * 0.9985)
                high_m = fmt_price(price * 1.0015)
                sl_raw = max(float(c1['SAR']), float(c1['BB_MID'])) * 1.0015
                sl = fmt_price(sl_raw)
                risk_pct = (sl_raw - price) / price
                if 0.0035 <= risk_pct <= 0.02:
                    tp = fmt_price(price - (sl_raw - price) * 1.7)
                    msg = (
                        f"🔴 *ACTIVA SHORT (IMMEDIATA)* — `{label}` ({now_str})
"
                        f"• *Tipus d'ordre:* VENTA IMMEDIATA (Mercat / Límite ajustada)
"
                        f"• *Valor màxim:* {max_val} (Risc màx. 350 $ – 500 $)
"
                        f"• *Precio orientatiu:* `{entry}` *(Marge vàlid: {low_m} – {high_m})*
"
                        f"• *Orden de stop:* `{sl}`
"
                        f"• *Orden de target:* `{tp}` *(1:1,7)*"
                    )
                    return ("SHORT", entry, sl, tp, msg)

    return None

def main():
    tz = pytz.timezone("Europe/Madrid")
    now = datetime.now(tz)
    now_str = now.strftime("%H:%M h")
    now_full = now.strftime("%Y-%m-%d %H:%M")

    # Actualitzar sempre operacions obertes a l'historial en silenci
    open_assets = update_open_trades(now_full)

    # Candau Nocturn (22:30 h - 09:00 h) i Quarantena EUA (13:45 h - 15:45 h)
    mins = now.hour * 60 + now.minute
    if mins >= 22 * 60 + 30 or mins < 9 * 60 or (13 * 60 + 45 <= mins < 15 * 60 + 45):
        return

    signals = []
    thermo = check_crypto_thermometer()
    vix_status = get_vix_regime()

    # 1. Bloc Cripto amb Termòmetre
    if thermo in ("LONG", "SHORT"):
        for t, (lbl, mval) in CRYPTO_TARGETS.items():
            if lbl in open_assets:
                continue
            res = evaluate_asset(t, lbl, mval, thermo, now_str)
            if res:
                signals.append((lbl, res))

    # 2. Futurs 24h (inclou VXZ6 / ^VIX)
    for t, (lbl, mval) in FUTURES_TARGETS.items():
        if lbl in open_assets:
            continue
        res = evaluate_asset(t, lbl, mval, "ALL", now_str)
        if res:
            signals.append((lbl, res))

    for lbl, (direction, entry, sl, tp, msg) in signals[:2]:
        send_telegram(msg)
        append_new_trade(now_full, lbl, direction, entry, sl, tp)

    if not signals:
        send_telegram(
            f"✅ *Vigilant Actiu* ({now_str}) — Termòmetre Cripto: `{thermo}` | VIX (Por): `{vix_status}` | Sense entrades immediates."
        )

if __name__ == "__main__":
    main()
