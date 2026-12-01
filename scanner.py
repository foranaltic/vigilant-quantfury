"""
=============================================================================
PROTOCOL MESTRE v3.2 — VIGILANT QUANTFURY (FONT ÚNICA DE VERITAT)
=============================================================================
1. HORARIS (Europe/Madrid):
   - Candau Nocturn: 22:30 h – 09:00 h (silenci total).
   - Quarantena EUA: 13:45 h – 15:45 h (silenci total).
2. TERMÒMETRE CRIPTO (4h):
   - Avalua BTC, ETH, XRP, BCH, LTC i DOT en 4h.
   - Requereix BTC i ETH alineats + mínim 4/6 actius en la mateixa direcció.
3. ACTIUS VIGILATS (24h):
   - Cripto: BTC, ETH, XRP, BCH, LTC, DOT, ZEC (Yahoo Finance) i HYPE/USD (Kraken).
   - Futurs continus: GC=F (Or), CL=F (Petroli WTI), NG=F (Gas Natural), ^VIX (VXZ6).
4. FILTRES TÈCNICS D'EFICIÈNCIA (4h, 1h, 15m):
   - Indicadors: Bollinger (20, 2), Parabolic SAR (0.02, 0.02, 0.2), Stoch RSI (14, 14, 3, 3), ADX (14).
   - Força de tendència: ADX (14) > 20 obligatori en 1h (evita mercats laterals).
   - Confirmació 15m (espelma tancada iloc[-2]): Stoch RSI < 40 (LONG) o > 60 (SHORT) + Volum > mitjana 20 períodes.
5. EXECUCIÓ I GESTIÓ DE RISC:
   - Només ordres immediates amb marge vàlid ±0,15 % sobre el preu actual.
   - SL estructural d'1h (distància entre 0,35 % i 2,0 %) i Target ràtio 1:1,7.
   - Màxim 2 senyals simultanis | Cooldown 2h per actiu per evitar duplicats.
   - Valor màxim: 10.000 $ – 15.000 $ (altcoins) | 15.000 $ – 25.000 $ (majors/futurs).
   - Auditoria silenciosa a operacions.csv + Batec de control cada 15 min.
=============================================================================
"""

import os
import csv
import requests
import yfinance as yf
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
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
        requests.post(url, json={"chat_id": CHAT_ID, "text": msg, "parse_mode": "Markdown"}, timeout=10)
    except Exception:
        pass


def calc_psar(df, iaf=0.02, maxaf=0.2):
    high, low, close = df["High"].values, df["Low"].values, df["Close"].values
    length = len(df)
    psar = close.copy()
    bull = True
    af = iaf
    hp = high[0]
    lp = low[0]
    for i in range(2, length):
        psar[i] = psar[i - 1] + af * (hp - psar[i - 1]) if bull else psar[i - 1] + af * (lp - psar[i - 1])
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


def calc_adx(df, period=14):
    high, low, close = df["High"], df["Low"], df["Close"]
    plus_dm = high.diff()
    minus_dm = -low.diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)

    tr1 = high - low
    tr2 = (high - close.shift()).abs()
    tr3 = (low - close.shift()).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    atr = tr.ewm(alpha=1 / period, adjust=False).mean()
    plus_di = 100 * (plus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan))
    minus_di = 100 * (minus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan))
    dx = (100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan))
    return dx.ewm(alpha=1 / period, adjust=False).mean()


def add_indicators(df):
    df["BB_MID"] = df["Close"].rolling(20).mean()
    std = df["Close"].rolling(20).std()
    df["BB_UP"] = df["BB_MID"] + 2 * std
    df["BB_LOW"] = df["BB_MID"] - 2 * std
    df["SAR"] = calc_psar(df)
    df["ADX"] = calc_adx(df, 14)

    if "Volume" in df.columns:
        df["VOL_SMA"] = df["Volume"].rolling(20).mean()
    else:
        df["VOL_SMA"] = 0.0

    delta = df["Close"].diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    min_rsi = rsi.rolling(14).min()
    max_rsi = rsi.rolling(14).max()
    stoch = 100 * (rsi - min_rsi) / (max_rsi - min_rsi).replace(0, np.nan)
    df["STOCH_K"] = stoch.rolling(3).mean()
    return df


def get_yf_data(ticker, interval, period):
    df = yf.download(ticker, interval=interval, period=period, progress=False)
    if df.empty:
        return df
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    return add_indicators(df.dropna())


def get_kraken_ohlc(pair="HYPEUSD", interval_min=15):
    try:
        url = f"https://api.kraken.com/0/public/OHLC?pair={pair}&interval={interval_min}"
        res = requests.get(url, timeout=10).json()
        if res.get("error"):
            return pd.DataFrame()
        key = [k for k in res["result"].keys() if k != "last"][0]
        rows = res["result"][key]
        df = pd.DataFrame(rows, columns=["Time", "Open", "High", "Low", "Close", "VWAP", "Volume", "Count"])
        df["Time"] = pd.to_datetime(df["Time"], unit="s", utc=True)
        df.set_index("Time", inplace=True)
        for col in ["Open", "High", "Low", "Close", "Volume"]:
            df[col] = df[col].astype(float)
        return add_indicators(df)
    except Exception:
        return pd.DataFrame()


def check_crypto_thermometer():
    states = {}
    for t in THERMOMETER:
        df1h = get_yf_data(t, "1h", "15d")
        if df1h.empty:
            continue
        df4 = df1h.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
        df4 = add_indicators(df4)
        if len(df4) < 25:
            continue
        last = df4.iloc[-1]
        if last["Close"] > last["BB_MID"] and last["SAR"] < last["Close"]:
            states[t] = "LONG"
        elif last["Close"] < last["BB_MID"] and last["SAR"] > last["Close"]:
            states[t] = "SHORT"
        else:
            states[t] = "MIXED"

    greens = sum(1 for v in states.values() if v == "LONG")
    reds = sum(1 for v in states.values() if v == "SHORT")
    btc_state = states.get("BTC-USD", "MIXED")
    eth_state = states.get("ETH-USD", "MIXED")

    if btc_state == "LONG" and eth_state == "LONG" and greens >= 4:
        return "LONG", f"LONG ({greens}/6)"
    if btc_state == "SHORT" and eth_state == "SHORT" and reds >= 4:
        return "SHORT", f"SHORT ({reds}/6)"
    return "MIXED", f"MIXED (G:{greens} R:{reds})"


def get_vix_status():
    try:
        df = get_yf_data("^VIX", "1h", "5d")
        if df.empty:
            return "N/D"
        val = float(df["Close"].iloc[-1])
        if val < 18:
            return f"{val:.1f} (CALMA)"
        elif val < 25:
            return f"{val:.1f} (INCERTESA)"
        return f"{val:.1f} (POR ALTA)"
    except Exception:
        return "N/D"


def load_operations():
    if not os.path.exists(CSV_FILE):
        return []
    with open(CSV_FILE, mode="r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_operations(rows):
    fieldnames = [
        "Data_Obertura", "Actiu", "Direccio", "Preu_Entrada",
        "Stop_Loss", "Target", "Estat", "Data_Tancament",
        "Resultat_R", "Encert_Acumulat_%"
    ]
    with open(CSV_FILE, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def is_in_cooldown(rows, label, now_dt):
    for r in reversed(rows):
        if r["Actiu"] == label:
            if r["Estat"] == "OBERTA":
                return True
            try:
                opened = datetime.strptime(r["Data_Obertura"], "%Y-%m-%d %H:%M")
                if (now_dt.replace(tzinfo=None) - opened) < timedelta(hours=2):
                    return True
            except Exception:
                pass
            break
    return False


def update_open_operations(rows, now_str_full):
    closed_count = sum(1 for r in rows if r["Estat"] in ("POSITIU", "NEGATIU"))
    wins_count = sum(1 for r in rows if r["Estat"] == "POSITIU")

    for r in rows:
        if r["Estat"] != "OBERTA":
            continue
        label = r["Actiu"]
        entry = float(r["Preu_Entrada"])
        sl = float(r["Stop_Loss"])
        tp = float(r["Target"])
        direction = r["Direccio"]

        df15 = pd.DataFrame()
        if label == "HYPE/USD":
            df15 = get_kraken_ohlc("HYPEUSD", 15)
        else:
            rev_map = {v[0]: k for k, v in {**CRYPTO_TARGETS, **FUTURES_TARGETS}.items()}
            ticker = rev_map.get(label)
            if ticker:
                df15 = get_yf_data(ticker, "15m", "2d")

        if df15.empty or len(df15) < 2:
            continue

        last_closed = df15.iloc[-2]
        hi, lo = float(last_closed["High"]), float(last_closed["Low"])

        if direction == "LONG":
            if lo <= sl:
                r["Estat"] = "NEGATIU"
                r["Data_Tancament"] = now_str_full
                r["Resultat_R"] = "-1.0"
                closed_count += 1
            elif hi >= tp:
                r["Estat"] = "POSITIU"
                r["Data_Tancament"] = now_str_full
                r["Resultat_R"] = "+1.7"
                closed_count += 1
                wins_count += 1
        elif direction == "SHORT":
            if hi >= sl:
                r["Estat"] = "NEGATIU"
                r["Data_Tancament"] = now_str_full
                r["Resultat_R"] = "-1.0"
                closed_count += 1
            elif lo <= tp:
                r["Estat"] = "POSITIU"
                r["Data_Tancament"] = now_str_full
                r["Resultat_R"] = "+1.7"
                closed_count += 1
                wins_count += 1

        if r["Estat"] in ("POSITIU", "NEGATIU") and closed_count > 0:
            r["Encert_Acumulat_%"] = f"{(wins_count / closed_count) * 100:.1f}%"

    return rows


def evaluate_dataframes(df4h, df1h, df15, label, max_val, allowed_bias, now_str, is_vix=False):
    if len(df4h) < 25 or len(df1h) < 25 or len(df15) < 25:
        return None

    c4 = df4h.iloc[-1]
    c1 = df1h.iloc[-1]
    p1 = df1h.iloc[-2]
    c15_closed = df15.iloc[-2]  # Espelma tancada de 15m (evita falsos girs)
    c15_live = df15.iloc[-1]    # Preu actual en viu

    # Filtre 1: Força de tendència ADX (14) > 20 en 1h
    if pd.isna(c1["ADX"]) or c1["ADX"] <= 20:
        return None

    # Filtre 2: Volum superior a la mitjana de 20 en l'espelma tancada de 15m (excepte índex VIX sense volum)
    if not is_vix and c15_closed["VOL_SMA"] > 0:
        if c15_closed["Volume"] <= c15_closed["VOL_SMA"]:
            return None

    price = float(c15_live["Close"])
    margin_low = round(price * 0.9985, 4)
    margin_high = round(price * 1.0015, 4)

    # Avaluació LONG
    if allowed_bias in ("ALL", "LONG"):
        if (
            c4["Close"] > c4["BB_MID"] and c4["SAR"] < c4["Close"]
            and c1["Close"] > c1["BB_MID"] and c1["SAR"] < c1["Close"] and c1["SAR"] > p1["SAR"]
        ):
            if price <= c15_closed["BB_UP"] and c15_closed["STOCH_K"] < 40 and price > c15_closed["SAR"]:
                sl = round(min(c1["SAR"], c1["BB_MID"]) * 0.9985, 4)
                risk_pct = (price - sl) / price
                if 0.0035 <= risk_pct <= 0.02:
                    tp = round(price + (price - sl) * 1.7, 4)
                    msg = (
                        f"🟢 *ACTIVA LONG* — `{label}` ({now_str})
"
                        f"• *Tipus d'ordre:* COMPRA IMMEDIATA
"
                        f"• *Valor màxim:* {max_val} (Risc màx. 350 $ – 500 $)
"
                        f"• *Precio orientatiu:* `{round(price, 4)}` *(Marge vàlid: `{margin_low}` – `{margin_high}`)*
"
                        f"• *Orden de stop:* `{sl}`
"
                        f"• *Orden de target:* `{tp}` *(1:1,7 | ADX 1h: {c1['ADX']:.1f})*"
                    )
                    return {"msg": msg, "direction": "LONG", "entry": round(price, 4), "sl": sl, "tp": tp}

    # Avaluació SHORT
    if allowed_bias in ("ALL", "SHORT"):
        if (
            c4["Close"] < c4["BB_MID"] and c4["SAR"] > c4["Close"]
            and c1["Close"] < c1["BB_MID"] and c1["SAR"] > c1["Close"] and c1["SAR"] < p1["SAR"]
        ):
            if price >= c15_closed["BB_LOW"] and c15_closed["STOCH_K"] > 60 and price < c15_closed["SAR"]:
                sl = round(max(c1["SAR"], c1["BB_MID"]) * 1.0015, 4)
                risk_pct = (sl - price) / price
                if 0.0035 <= risk_pct <= 0.02:
                    tp = round(price - (sl - price) * 1.7, 4)
                    msg = (
                        f"🔴 *ACTIVA SHORT* — `{label}` ({now_str})
"
                        f"• *Tipus d'ordre:* VENTA IMMEDIATA
"
                        f"• *Valor màxim:* {max_val} (Risc màx. 350 $ – 500 $)
"
                        f"• *Precio orientatiu:* `{round(price, 4)}` *(Marge vàlid: `{margin_low}` – `{margin_high}`)*
"
                        f"• *Orden de stop:* `{sl}`
"
                        f"• *Orden de target:* `{tp}` *(1:1,7 | ADX 1h: {c1['ADX']:.1f})*"
                    )
                    return {"msg": msg, "direction": "SHORT", "entry": round(price, 4), "sl": sl, "tp": tp}

    return None


def main():
    tz = pytz.timezone("Europe/Madrid")
    now = datetime.now(tz)
    now_str = now.strftime("%H:%M h")
    now_str_full = now.strftime("%Y-%m-%d %H:%M")

    # Actualitzar sempre operacions obertes a l'historial silenciós
    ops_rows = load_operations()
    ops_rows = update_open_operations(ops_rows, now_str_full)
    save_operations(ops_rows)

    # Candau Nocturn (22:30 h - 09:00 h) i Quarantena EUA (13:45 h - 15:45 h)
    mins = now.hour * 60 + now.minute
    if mins >= 22 * 60 + 30 or mins < 9 * 60 or (13 * 60 + 45 <= mins < 15 * 60 + 45):
        return

    signals = []
    thermo_dir, thermo_label = check_crypto_thermometer()
    vix_status = get_vix_status()

    # 1. Bloc Cripto (si Termòmetre marca LONG o SHORT)
    if thermo_dir in ("LONG", "SHORT"):
        for ticker, (label, max_val) in CRYPTO_TARGETS.items():
            if is_in_cooldown(ops_rows, label, now):
                continue
            df1h = get_yf_data(ticker, "1h", "10d")
            if df1h.empty:
                continue
            df4h = df1h.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
            df4h = add_indicators(df4h)
            df15 = get_yf_data(ticker, "15m", "5d")
            res = evaluate_dataframes(df4h, df1h, df15, label, max_val, thermo_dir, now_str)
            if res:
                signals.append((label, res))

        # HYPE/USD via Kraken
        if not is_in_cooldown(ops_rows, "HYPE/USD", now):
            df4h_h = get_kraken_ohlc("HYPEUSD", 240)
            df1h_h = get_kraken_ohlc("HYPEUSD", 60)
            df15_h = get_kraken_ohlc("HYPEUSD", 15)
            res_h = evaluate_dataframes(df4h_h, df1h_h, df15_h, "HYPE/USD", "10.000 $ – 15.000 $", thermo_dir, now_str)
            if res_h:
                signals.append(("HYPE/USD", res_h))

    # 2. Futurs 24h i VIX
    for ticker, (label, max_val) in FUTURES_TARGETS.items():
        if is_in_cooldown(ops_rows, label, now):
            continue
        df1h = get_yf_data(ticker, "1h", "10d")
        if df1h.empty:
            continue
        df4h = df1h.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
        df4h = add_indicators(df4h)
        df15 = get_yf_data(ticker, "15m", "5d")
        res = evaluate_dataframes(df4h, df1h, df15, label, max_val, "ALL", now_str, is_vix=(ticker == "^VIX"))
        if res:
            signals.append((label, res))

    # Enviar màxim 2 operacions simultànies i registrar-les a operacions.csv
    for label, res in signals[:2]:
        send_telegram(res["msg"])
        ops_rows.append({
            "Data_Obertura": now_str_full,
            "Actiu": label,
            "Direccio": res["direction"],
            "Preu_Entrada": res["entry"],
            "Stop_Loss": res["sl"],
            "Target": res["tp"],
            "Estat": "OBERTA",
            "Data_Tancament": "",
            "Resultat_R": "",
            "Encert_Acumulat_%": ""
        })

    if signals:
        save_operations(ops_rows)
    else:
        send_telegram(f"✅ *Vigilant Actiu* ({now_str}) — Termòmetre: `{thermo_label}` | VIX: `{vix_status}` | Sense entrades.")


if __name__ == "__main__":
    main()
