#!/usr/bin/env python3
"""
================================================================================
PROTOCOL MESTRE v3.8 — FONT ÚNICA DE VERITAT (foranaltic/vigilant-quantfury)
================================================================================
1. UNIVERS D'ACTIUS (37 actius sense accions borsàries):
   - 20 Criptomonedes 24/7: BTC, ETH, SOL, XRP, BCH, LTC, DOT, ZEC, HYPE, NEAR,
     ADA, AVAX, LINK, SUI, UNI, DOGE, ATOM, APT, ARB, OP.
   - 7 Divises Forex 24/5: EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD,
     EUR/JPY, GBP/JPY.
   - 10 Futurs Continus 23/5: Or (GC=F), Plata (SI=F), Coure (HG=F),
     Petroli WTI (CL=F), Petroli Brent (BZ=F), Gas Natural (NG=F),
     S&P 500 (ES=F), Nasdaq 100 (NQ=F), Dow Jones (YM=F), VIX (VXZ6 / ^VIX).

2. HORARIS I PROTECCIÓ AUTOMÀTICA (Hora Espanya / CET):
   - Candau nocturn global: 22:30 h – 09:00 h (prohibit obrir ordres).
   - Quarantena obertura EUA: 13:45 h – 15:45 h (prohibit obrir ordres).
   - Tall de seguretat Futurs/Forex (evita quedar atrapat en pausa diària o cap
     de setmana):
       * Dilluns a dijous: No obre futurs després de les 21:00 h CET.
       * Divendres: No obre futurs ni Forex després de les 19:30 h CET.
       * Cap de setmana: Només escaneja les 20 Criptomonedes 24/7.

3. FILTRES D'EFICIÈNCIA BLINDATS (Millora v3.8):
   - Termòmetre Cripto (4h): BTC + ETH alineats + mínim 4/6 del bloc principal
     (BTC, ETH, XRP, BCH, LTC, DOT). Si no -> SENSE TENDÈNCIA (Cripto BLOQUEJAT).
   - Criptomonedes: ADX(14) > 22 en 1h + Volum 15m > mitjana(20).
   - Forex: ADX(14) > 22 en 1h.
   - Futurs (Matèries primeres i Índexs): Filtre endurit ADX(14) > 26 en 1h +
     Alineació estricta d'espelma 4h i 1h + Marge d'SL entre 0,40 % i 2,0 % per
     evitar entrades en rangs laterals com l'Or/Plata anteriors.
   - Execució immediata (15m): Espelma tancada, preu sobre/sota mitjana
     Bollinger (20,2), gir Parabolic SAR (0.02, 0.02, 0.2) en últimes 2 espelmes,
     Stoch RSI (14,14,3,3) < 55 (LONG) o > 45 (SHORT), marge vàlid ±0,15 %.

4. GESTIÓ DE RISC I AUDITORIA:
   - Màxim 2 operacions obertes simultànies + Cooldown 2h per actiu.
   - Ràtio Target 1:1,7 | SL estructural 1h (0,35 % – 2,0 %).
   - Registre i tancament automàtic a operacions.csv.
================================================================================
"""

import csv
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import requests
import yfinance as yf

TZ = ZoneInfo("Europe/Madrid")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
CSV_FILE = "operacions.csv"

CRYPTO_ASSETS = [
    ("BTC/USD", "BTC-USD", "15.000 $ – 25.000 $"),
    ("ETH/USD", "ETH-USD", "15.000 $ – 25.000 $"),
    ("SOL/USD", "SOL-USD", "10.000 $ – 15.000 $"),
    ("XRP/USD", "XRP-USD", "10.000 $ – 15.000 $"),
    ("BCH/USD", "BCH-USD", "10.000 $ – 15.000 $"),
    ("LTC/USD", "LTC-USD", "10.000 $ – 15.000 $"),
    ("DOT/USD", "DOT-USD", "10.000 $ – 15.000 $"),
    ("ZEC/USD", "ZEC-USD", "10.000 $ – 15.000 $"),
    ("HYPE/USD", "HYPE32196-USD", "10.000 $ – 15.000 $"),
    ("NEAR/USD", "NEAR-USD", "10.000 $ – 15.000 $"),
    ("ADA/USD", "ADA-USD", "10.000 $ – 15.000 $"),
    ("AVAX/USD", "AVAX-USD", "10.000 $ – 15.000 $"),
    ("LINK/USD", "LINK-USD", "10.000 $ – 15.000 $"),
    ("SUI/USD", "SUI20947-USD", "10.000 $ – 15.000 $"),
    ("UNI/USD", "UNI7083-USD", "10.000 $ – 15.000 $"),
    ("DOGE/USD", "DOGE-USD", "10.000 $ – 15.000 $"),
    ("ATOM/USD", "ATOM-USD", "10.000 $ – 15.000 $"),
    ("APT/USD", "APT21794-USD", "10.000 $ – 15.000 $"),
    ("ARB/USD", "ARB11841-USD", "10.000 $ – 15.000 $"),
    ("OP/USD", "OP-USD", "10.000 $ – 15.000 $"),
]

FOREX_ASSETS = [
    ("EUR/USD", "EURUSD=X", "15.000 $ – 25.000 $"),
    ("GBP/USD", "GBPUSD=X", "15.000 $ – 25.000 $"),
    ("USD/JPY", "USDJPY=X", "15.000 $ – 25.000 $"),
    ("AUD/USD", "AUDUSD=X", "15.000 $ – 25.000 $"),
    ("USD/CAD", "USDCAD=X", "15.000 $ – 25.000 $"),
    ("EUR/JPY", "EURJPY=X", "15.000 $ – 25.000 $"),
    ("GBP/JPY", "GBPJPY=X", "15.000 $ – 25.000 $"),
]

FUTURES_ASSETS = [
    ("OR (GC=F)", "GC=F", "15.000 $ – 25.000 $"),
    ("PLATA (SI=F)", "SI=F", "15.000 $ – 25.000 $"),
    ("COURE (HG=F)", "HG=F", "15.000 $ – 25.000 $"),
    ("PETROLI WTI (CL=F)", "CL=F", "15.000 $ – 25.000 $"),
    ("PETROLI BRENT (BZ=F)", "BZ=F", "15.000 $ – 25.000 $"),
    ("GAS NATURAL (NG=F)", "NG=F", "10.000 $ – 15.000 $"),
    ("S&P 500 (ES=F)", "ES=F", "15.000 $ – 25.000 $"),
    ("NASDAQ 100 (NQ=F)", "NQ=F", "15.000 $ – 25.000 $"),
    ("DOW JONES (YM=F)", "YM=F", "15.000 $ – 25.000 $"),
    ("VIX (VXZ6)", "^VIX", "10.000 $ – 15.000 $"),
]

THERMO_TICKERS = ["BTC-USD", "ETH-USD", "XRP-USD", "BCH-USD", "LTC-USD", "DOT-USD"]


def send_telegram(text: str) -> None:
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Telegram no configurat:", text)
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        requests.post(url, json=payload, timeout=15)
    except Exception as e:
        print("Error enviant Telegram:", e)


def fetch_ohlcv(ticker: str, interval: str, period: str) -> pd.DataFrame:
    try:
        df = yf.download(ticker, interval=interval, period=period, progress=False, auto_adjust=False)
        if df is None or df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Open", "High", "Low", "Close"])
        return df
    except Exception:
        return pd.DataFrame()


def compute_bollinger(close: pd.Series, length: int = 20, mult: float = 2.0):
    mid = close.rolling(length).mean()
    std = close.rolling(length).std(ddof=0)
    upper = mid + mult * std
    lower = mid - mult * std
    return mid, upper, lower


def compute_psar(high: pd.Series, low: pd.Series, af_start: float = 0.02, af_step: float = 0.02, af_max: float = 0.2):
    n = len(high)
    if n < 5:
        return pd.Series(dtype=float), pd.Series(dtype=int)
    h = high.values
    l = low.values
    psar = np.zeros(n)
    trend = np.ones(n, dtype=int)
    af = af_start
    ep = h[0]
    psar[0] = l[0]

    for i in range(1, n):
        prev_psar = psar[i - 1]
        if trend[i - 1] == 1:
            curr_psar = prev_psar + af * (ep - prev_psar)
            curr_psar = min(curr_psar, l[i - 1], l[i - 2] if i >= 2 else l[i - 1])
            if l[i] < curr_psar:
                trend[i] = -1
                psar[i] = ep
                ep = l[i]
                af = af_start
            else:
                trend[i] = 1
                psar[i] = curr_psar
                if h[i] > ep:
                    ep = h[i]
                    af = min(af + af_step, af_max)
        else:
            curr_psar = prev_psar + af * (ep - prev_psar)
            curr_psar = max(curr_psar, h[i - 1], h[i - 2] if i >= 2 else h[i - 1])
            if h[i] > curr_psar:
                trend[i] = 1
                psar[i] = ep
                ep = h[i]
                af = af_start
            else:
                trend[i] = -1
                psar[i] = curr_psar
                if l[i] < ep:
                    ep = l[i]
                    af = min(af + af_step, af_max)

    return pd.Series(psar, index=high.index), pd.Series(trend, index=high.index)


def compute_stoch_rsi(close: pd.Series, rsi_len: int = 14, stoch_len: int = 14, smooth_k: int = 3):
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1 / rsi_len, min_periods=rsi_len, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / rsi_len, min_periods=rsi_len, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    min_rsi = rsi.rolling(stoch_len).min()
    max_rsi = rsi.rolling(stoch_len).max()
    denom = (max_rsi - min_rsi).replace(0, np.nan)
    stoch = 100 * (rsi - min_rsi) / denom
    k = stoch.rolling(smooth_k).mean()
    return k


def compute_adx(high: pd.Series, low: pd.Series, close: pd.Series, length: int = 14) -> pd.Series:
    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    plus_di = 100 * pd.Series(plus_dm, index=high.index).ewm(alpha=1 / length, min_periods=length, adjust=False).mean() / atr
    minus_di = 100 * pd.Series(minus_dm, index=high.index).ewm(alpha=1 / length, min_periods=length, adjust=False).mean() / atr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    adx = dx.ewm(alpha=1 / length, min_periods=length, adjust=False).mean()
    return adx


def get_crypto_thermometer():
    states = {}
    for tk in THERMO_TICKERS:
        df4 = fetch_ohlcv(tk, "4h", "30d")
        if len(df4) < 25:
            states[tk] = 0
            continue
        mid, _, _ = compute_bollinger(df4["Close"])
        last_c = float(df4["Close"].iloc[-1])
        last_m = float(mid.iloc[-1])
        states[tk] = 1 if last_c > last_m else -1

    bull_count = sum(1 for v in states.values() if v == 1)
    bear_count = sum(1 for v in states.values() if v == -1)
    btc_state = states.get("BTC-USD", 0)
    eth_state = states.get("ETH-USD", 0)

    if btc_state == 1 and eth_state == 1 and bull_count >= 4:
        return "LONG", "ALCISTA (Cripto ACTIU — només LONG)"
    if btc_state == -1 and eth_state == -1 and bear_count >= 4:
        return "SHORT", "BAIXISTA (Cripto ACTIU — només SHORT)"
    if btc_state != eth_state:
        return "NONE", "SENSE TENDÈNCIA (Cripto BLOQUEJAT — BTC i ETH no coincideixen)"
    return "NONE", "SENSE TENDÈNCIA (Cripto BLOQUEJAT — mercat dividit)"


def get_vix_status() -> str:
    df = fetch_ohlcv("^VIX", "1h", "5d")
    if df.empty:
        return "N/D"
    val = float(df["Close"].iloc[-1])
    if val < 18:
        label = "CALMA"
    elif val < 25:
        label = "INCERTESA"
    else:
        label = "POR ALTA"
    return f"{val:.2f} ({label})"


def format_price(val: float) -> str:
    if val >= 1000:
        return f"{val:.2f}"
    if val >= 10:
        return f"{val:.3f}"
    return f"{val:.5f}"


def load_csv_rows():
    if not os.path.exists(CSV_FILE):
        return []
    with open(CSV_FILE, mode="r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader)


def save_csv_rows(rows):
    fieldnames = [
        "Data_Hora",
        "Actiu",
        "Direccio",
        "Entrada",
        "Marge_Min",
        "Marge_Max",
        "Stop_Loss",
        "Target_1_17",
        "Estat",
    ]
    with open(CSV_FILE, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def update_open_trades(rows, ticker_map):
    updated = False
    for row in rows:
        if row.get("Estat") != "OBERTA":
            continue
        actiu = row["Actiu"]
        ticker = ticker_map.get(actiu)
        if not ticker:
            continue
        try:
            entry_dt = datetime.strptime(row["Data_Hora"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
            sl = float(row["Stop_Loss"])
            tp = float(row["Target_1_17"])
            direccio = row["Direccio"]
        except Exception:
            continue

        df15 = fetch_ohlcv(ticker, "15m", "5d")
        if df15.empty:
            continue
        idx = df15.index
        if idx.tz is None:
            df15.index = idx.tz_localize("UTC").tz_convert(TZ)
        else:
            df15.index = idx.tz_convert(TZ)

        after = df15[df15.index > entry_dt]
        for _, candle in after.iterrows():
            hi = float(candle["High"])
            lo = float(candle["Low"])
            if direccio == "LONG":
                if lo <= sl:
                    row["Estat"] = "NEGATIU (-1.0R)"
                    updated = True
                    break
                if hi >= tp:
                    row["Estat"] = "POSITIU (+1.7R)"
                    updated = True
                    break
            else:
                if hi >= sl:
                    row["Estat"] = "NEGATIU (-1.0R)"
                    updated = True
                    break
                if lo <= tp:
                    row["Estat"] = "POSITIU (+1.7R)"
                    updated = True
                    break
    return updated


def analyze_asset(name: str, ticker: str, max_val: str, asset_class: str, crypto_bias: str):
    if asset_class == "CRYPTO" and crypto_bias == "NONE":
        return None

    df4 = fetch_ohlcv(ticker, "4h", "30d")
    df1 = fetch_ohlcv(ticker, "1h", "14d")
    df15 = fetch_ohlcv(ticker, "15m", "5d")

    if len(df4) < 25 or len(df1) < 30 or len(df15) < 30:
        return None

    # 1. Filtre 4h (Marea)
    mid4, _, _ = compute_bollinger(df4["Close"])
    _, psar4_tr = compute_psar(df4["High"], df4["Low"])
    c4 = float(df4["Close"].iloc[-1])
    m4 = float(mid4.iloc[-1])
    t4 = int(psar4_tr.iloc[-1])

    if c4 > m4 and t4 == 1:
        bias_4h = "LONG"
    elif c4 < m4 and t4 == -1:
        bias_4h = "SHORT"
    else:
        return None

    if asset_class == "CRYPTO" and bias_4h != crypto_bias:
        return None

    # 2. Filtre 1h (Força ADX + Estructura)
    mid1, _, _ = compute_bollinger(df1["Close"])
    _, psar1_tr = compute_psar(df1["High"], df1["Low"])
    adx1 = compute_adx(df1["High"], df1["Low"], df1["Close"])
    c1 = float(df1["Close"].iloc[-1])
    m1 = float(mid1.iloc[-1])
    t1 = int(psar1_tr.iloc[-1])
    last_adx = float(adx1.iloc[-1]) if not np.isnan(adx1.iloc[-1]) else 0.0

    # Futurs requereixen ADX > 26 (evita entrades en rang lateral com l'Or/Plata anteriors)
    min_adx = 26.0 if asset_class == "FUTURES" else 22.0
    if last_adx < min_adx:
        return None

    if bias_4h == "LONG" and not (c1 > m1 and t1 == 1):
        return None
    if bias_4h == "SHORT" and not (c1 < m1 and t1 == -1):
        return None

    # 3. Filtre 15m (Espelma tancada + Bollinger + Gir SAR + Stoch RSI + Volum en cripto)
    df15_closed = df15.iloc[:-1]
    if len(df15_closed) < 25:
        return None

    mid15, _, _ = compute_bollinger(df15_closed["Close"])
    _, psar15_tr = compute_psar(df15_closed["High"], df15_closed["Low"])
    stoch15 = compute_stoch_rsi(df15_closed["Close"])

    c15 = float(df15_closed["Close"].iloc[-1])
    m15 = float(mid15.iloc[-1])
    tr_now = int(psar15_tr.iloc[-1])
    tr_prev1 = int(psar15_tr.iloc[-2])
    tr_prev2 = int(psar15_tr.iloc[-3])
    k15 = float(stoch15.iloc[-1]) if not np.isnan(stoch15.iloc[-1]) else 50.0

    if asset_class == "CRYPTO":
        vol_now = float(df15_closed["Volume"].iloc[-1])
        vol_avg = float(df15_closed["Volume"].iloc[-21:-1].mean())
        if vol_avg > 0 and vol_now < vol_avg:
            return None

    entry = float(df15["Close"].iloc[-1])
    recent_1h = df1.iloc[-8:]

    if bias_4h == "LONG":
        sar_turned = (tr_now == 1) and (tr_prev1 == -1 or tr_prev2 == -1)
        if not (c15 > m15 and sar_turned and k15 < 55):
            return None
        sl_raw = float(recent_1h["Low"].min())
        risk_pct = (entry - sl_raw) / entry
        min_sl_pct = 0.0040 if asset_class == "FUTURES" else 0.0035
        if risk_pct < min_sl_pct:
            sl = entry * (1 - min_sl_pct)
        elif risk_pct > 0.020:
            return None
        else:
            sl = sl_raw
        risk = entry - sl
        tp = entry + 1.7 * risk
    else:
        sar_turned = (tr_now == -1) and (tr_prev1 == 1 or tr_prev2 == 1)
        if not (c15 < m15 and sar_turned and k15 > 45):
            return None
        sl_raw = float(recent_1h["High"].max())
        risk_pct = (sl_raw - entry) / entry
        min_sl_pct = 0.0040 if asset_class == "FUTURES" else 0.0035
        if risk_pct < min_sl_pct:
            sl = entry * (1 + min_sl_pct)
        elif risk_pct > 0.020:
            return None
        else:
            sl = sl_raw
        risk = sl - entry
        tp = entry - 1.7 * risk

    marge_min = entry * 0.9985
    marge_max = entry * 1.0015

    return {
        "actiu": name,
        "classe": asset_class,
        "direccio": bias_4h,
        "max_val": max_val,
        "entry": format_price(entry),
        "marge_min": format_price(marge_min),
        "marge_max": format_price(marge_max),
        "sl": format_price(sl),
        "tp": format_price(tp),
        "adx": round(last_adx, 1),
    }


def main():
    now = datetime.now(TZ)
    hora_str = now.strftime("%H:%M")
    weekday = now.weekday()  # 0=Dl ... 4=Dv, 5=Ds, 6=Dg
    hm = now.hour * 60 + now.minute

    # Candau nocturn (22:30 - 09:00)
    if hm >= 22 * 60 + 30 or hm < 9 * 60:
        print(f"[{hora_str}] Candau nocturn actiu.")
        return

    # Quarantena obertura EUA (13:45 - 15:45)
    if (13 * 60 + 45) <= hm < (15 * 60 + 45):
        print(f"[{hora_str}] Quarantena EUA activa.")
        return

    all_assets = (
        [(n, t, mv, "CRYPTO") for n, t, mv in CRYPTO_ASSETS]
        + [(n, t, mv, "FOREX") for n, t, mv in FOREX_ASSETS]
        + [(n, t, mv, "FUTURES") for n, t, mv in FUTURES_ASSETS]
    )
    ticker_map = {n: t for n, t, _, _ in all_assets}

    rows = load_csv_rows()
    csv_changed = update_open_trades(rows, ticker_map)
    if csv_changed:
        save_csv_rows(rows)

    open_trades = [r for r in rows if r.get("Estat") == "OBERTA"]
    open_assets = {r["Actiu"] for r in open_trades}

    recent_assets = set()
    for r in rows:
        try:
            dt_r = datetime.strptime(r["Data_Hora"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
            if (now - dt_r) < timedelta(hours=2):
                recent_assets.add(r["Actiu"])
        except Exception:
            pass

    crypto_bias, thermo_text = get_crypto_thermometer()
    vix_text = get_vix_status()

    # Filtre de sessió per evitar quedar atrapat en pauses diàries o cap de setmana
    is_weekend = weekday >= 5
    allow_forex = not is_weekend and not (weekday == 4 and hm >= 19 * 60 + 30)
    allow_futures = (
        not is_weekend
        and (hm < 21 * 60)
        and not (weekday == 4 and hm >= 19 * 60 + 30)
    )

    signals = []
    if len(open_trades) < 2:
        for name, ticker, max_val, asset_class in all_assets:
            if name in open_assets or name in recent_assets:
                continue
            if asset_class == "FOREX" and not allow_forex:
                continue
            if asset_class == "FUTURES" and not allow_futures:
                continue

            sig = analyze_asset(name, ticker, max_val, asset_class, crypto_bias)
            if sig:
                signals.append(sig)
                rows.append(
                    {
                        "Data_Hora": now.strftime("%Y-%m-%d %H:%M"),
                        "Actiu": sig["actiu"],
                        "Direccio": sig["direccio"],
                        "Entrada": sig["entry"],
                        "Marge_Min": sig["marge_min"],
                        "Marge_Max": sig["marge_max"],
                        "Stop_Loss": sig["sl"],
                        "Target_1_17": sig["tp"],
                        "Estat": "OBERTA",
                    }
                )
                open_assets.add(name)
                if len(open_assets) >= 2:
                    break

    if signals:
        save_csv_rows(rows)
        for s in signals:
            if s["direccio"] == "LONG":
                header = f"🟢 <b>ACTIVA LONG — {s['actiu']} ({hora_str} h)</b>"
                ordre = "COMPRA IMMEDIATA (Mercat)"
            else:
                header = f"🔴 <b>ACTIVA SHORT — {s['actiu']} ({hora_str} h)</b>"
                ordre = "VENTA IMMEDIATA (Mercat)"

            msg = (
                f"{header}\n"
"
                f"• <b>Tipus d'ordre:</b> {ordre}
"
                f"• <b>Valor màxim:</b> {s['max_val']} (Risc màx. 350 $ – 500 $)
"
                f"• <b>Precio orientatiu:</b> {s['entry']}
"
                f"• <b>Marge vàlid (±0,15 %):</b> {s['marge_min']} – {s['marge_max']}
"
                f"• <b>Orden de stop:</b> {s['sl']}
"
                f"• <b>Orden de target:</b> {s['tp']} (1:1,7)
"
                f"• <b>Força ADX (1h):</b> {s['adx']} | VIX {vix_text}
"
                f"• <b>Termòmetre Cripto:</b> {thermo_text}"
            )
            send_telegram(msg)
    else:
        if is_weekend:
            sessio_txt = "Cap de setmana (Només Cripto 24/7)"
        elif not allow_futures:
            sessio_txt = "Tall seguretat Futurs (Cripto + Forex)"
        else:
            sessio_txt = "Mercat obert (Cripto + Forex + Futurs)"

        estat_pos = f"{len(open_trades)}/2 obertes" if open_trades else "Cap entrada confirmada"
        msg = (
            f"✅ <b>Vigilant Actiu ({hora_str} h)</b>
"
            f"• <b>Sessió:</b> {sessio_txt}
"
            f"• <b>Termòmetre Cripto (4h):</b> {thermo_text}
"
            f"• <b>Índex Por VIX (VXZ6):</b> {vix_text}
"
            f"• <b>Escàner (37 actius):</b> {estat_pos}"
        )
        send_telegram(msg)


if __name__ == "__main__":
    main()
