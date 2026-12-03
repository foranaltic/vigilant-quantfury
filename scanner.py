"""
PROTOCOL MESTRE v3.6 — QUANTFURY INTRADIA & SWING CURT (24H)
Font única de veritat: github.com/foranaltic/vigilant-quantfury/blob/main/scanner.py

REGLES VIGENTS:
- Univers: 9 Criptomonedes (24/7) + 10 Futurs Continus (Or, Plata, Coure, WTI, Brent, Gas Natural, S&P 500, Nasdaq 100, Dow Jones, VIX).
- Horaris (CET / Madrid):
  * Candau nocturn: 22:30 h - 09:00 h (només audita posicions obertes, no envia missatges ni obre entrades).
  * Quarantena EUA: 13:45 h - 15:45 h (només audita posicions obertes, no envia missatges ni obre entrades).
- Termòmetre Cripto (4h): BTC, ETH, XRP, BCH, LTC, DOT.
  * ALCISTA: BTC + ETH per sobre mitjana BB + >= 4/6 en verd.
  * BAIXISTA: BTC + ETH per sota mitjana BB + >= 4/6 en vermell.
  * SENSE TENDÈNCIA (Cripto BLOQUEJAT): Si no coincideixen -> bloqueja criptos, però permet futurs.
- Filtres d'Eficiència (v3.6):
  1. Força de tendència: ADX (14) > 20 en 1h (tant criptos com futurs).
  2. Confirmació 15m (espelma tancada):
     - Bollinger (20, 2) + Parabolic SAR (0.02, 0.02, 0.2) girat en les últimes 2 espelmes de 15m.
     - Stoch RSI (14, 14, 3, 3): < 55 per a LONG | > 45 per a SHORT.
     - Volum > mitjana(20): aplicat únicament a Cripto (evita bloqueig per dades de volum buides en futurs).
  3. Execució immediata: Marge vàlid +-0,15 % sobre preu actual.
  4. Gestió de risc: SL estructural d'1h (0,35 % - 2,0 %), Target 1:1,7, màxim 2 operacions obertes simultàniament i cooldown de 2h per actiu.
"""

import os
import csv
from datetime import datetime, timedelta
import pytz
import requests
import yfinance as yf
import pandas as pd
import numpy as np

# --- CONFIGURACIÓ TELEGRAM I ARXIUS ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "7027082388")
CSV_FILE = "operacions.csv"
TZ_MADRID = pytz.timezone("Europe/Madrid")

# --- UNIVERS D'ACTIUS 24H ---
ASSETS = [
    # Criptomonedes 24/7
    {"name": "BTC/USD", "ticker": "BTC-USD", "type": "CRYPTO", "max_val": "15.000 $ – 25.000 $"},
    {"name": "ETH/USD", "ticker": "ETH-USD", "type": "CRYPTO", "max_val": "15.000 $ – 25.000 $"},
    {"name": "SOL/USD", "ticker": "SOL-USD", "type": "CRYPTO", "max_val": "10.000 $ – 15.000 $"},
    {"name": "XRP/USD", "ticker": "XRP-USD", "type": "CRYPTO", "max_val": "10.000 $ – 15.000 $"},
    {"name": "BCH/USD", "ticker": "BCH-USD", "type": "CRYPTO", "max_val": "10.000 $ – 15.000 $"},
    {"name": "LTC/USD", "ticker": "LTC-USD", "type": "CRYPTO", "max_val": "10.000 $ – 15.000 $"},
    {"name": "DOT/USD", "ticker": "DOT-USD", "type": "CRYPTO", "max_val": "10.000 $ – 15.000 $"},
    {"name": "ZEC/USD", "ticker": "ZEC-USD", "type": "CRYPTO", "max_val": "10.000 $ – 15.000 $"},
    {"name": "HYPE/USD", "ticker": "HYPE32196-USD", "type": "CRYPTO", "max_val": "10.000 $ – 15.000 $"},
    # Futurs Continus (Metalls, Energia, Índexs i Volatilitat)
    {"name": "OR (GC=F)", "ticker": "GC=F", "type": "FUTURE", "max_val": "15.000 $ – 25.000 $"},
    {"name": "PLATA (SI=F)", "ticker": "SI=F", "type": "FUTURE", "max_val": "15.000 $ – 25.000 $"},
    {"name": "COURE (HG=F)", "ticker": "HG=F", "type": "FUTURE", "max_val": "15.000 $ – 25.000 $"},
    {"name": "PETROLI WTI (CL=F)", "ticker": "CL=F", "type": "FUTURE", "max_val": "15.000 $ – 25.000 $"},
    {"name": "PETROLI BRENT (BZ=F)", "ticker": "BZ=F", "type": "FUTURE", "max_val": "15.000 $ – 25.000 $"},
    {"name": "GAS NATURAL (NG=F)", "ticker": "NG=F", "type": "FUTURE", "max_val": "10.000 $ – 15.000 $"},
    {"name": "S&P 500 (ES=F)", "ticker": "ES=F", "type": "FUTURE", "max_val": "15.000 $ – 25.000 $"},
    {"name": "NASDAQ 100 (NQ=F)", "ticker": "NQ=F", "type": "FUTURE", "max_val": "15.000 $ – 25.000 $"},
    {"name": "DOW JONES (YM=F)", "ticker": "YM=F", "type": "FUTURE", "max_val": "15.000 $ – 25.000 $"},
    {"name": "VIX (VXZ6)", "ticker": "^VIX", "type": "FUTURE", "max_val": "10.000 $ – 15.000 $"},
]

THERMOMETER_TICKERS = ["BTC-USD", "ETH-USD", "XRP-USD", "BCH-USD", "LTC-USD", "DOT-USD"]


def send_telegram(text: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Falten credencials de Telegram.")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        r = requests.post(url, json=payload, timeout=15)
        r.raise_for_status()
    except Exception as e:
        print(f"Error enviant Telegram: {e}")


# --- CÀLCUL D'INDICADORS TÈCNICS ---
def compute_bollinger(df: pd.DataFrame, period: int = 20, std_dev: float = 2.0):
    mid = df["Close"].rolling(window=period).mean()
    std = df["Close"].rolling(window=period).std()
    upper = mid + std_dev * std
    lower = mid - std_dev * std
    return mid, upper, lower


def compute_stoch_rsi(df: pd.DataFrame, rsi_period: int = 14, stoch_period: int = 14, k_period: int = 3, d_period: int = 3):
    delta = df["Close"].diff()
    gain = delta.clip(lower=0).rolling(window=rsi_period).mean()
    loss = (-delta.clip(upper=0)).rolling(window=rsi_period).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    min_rsi = rsi.rolling(window=stoch_period).min()
    max_rsi = rsi.rolling(window=stoch_period).max()
    stoch = ((rsi - min_rsi) / (max_rsi - min_rsi).replace(0, np.nan)) * 100
    k = stoch.rolling(window=k_period).mean()
    d = k.rolling(window=d_period).mean()
    return k, d


def compute_adx(df: pd.DataFrame, period: int = 14):
    high = df["High"]
    low = df["Low"]
    close = df["Close"]
    plus_dm = high.diff()
    minus_dm = -low.diff()
    plus_dm = plus_dm.where((plus_dm > minus_dm) & (plus_dm > 0), 0.0)
    minus_dm = minus_dm.where((minus_dm > plus_dm) & (minus_dm > 0), 0.0)

    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)

    atr = tr.ewm(alpha=1 / period, adjust=False).mean()
    plus_di = 100 * (plus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan))
    minus_di = 100 * (minus_dm.ewm(alpha=1 / period, adjust=False).mean() / atr.replace(0, np.nan))
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di).replace(0, np.nan)) * 100
    adx = dx.ewm(alpha=1 / period, adjust=False).mean()
    return adx


def compute_parabolic_sar(df: pd.DataFrame, step: float = 0.02, max_step: float = 0.2):
    high = df["High"].values
    low = df["Low"].values
    close = df["Close"].values
    n = len(df)
    sar = np.zeros(n)
    trend = np.ones(n, dtype=int)  # 1 = alcista, -1 = baixista
    af = step
    ep = high[0]
    sar[0] = low[0]

    for i in range(1, n):
        prev_sar = sar[i - 1]
        if trend[i - 1] == 1:
            sar[i] = prev_sar + af * (ep - prev_sar)
            sar[i] = min(sar[i], low[i - 1], low[i - 2] if i >= 2 else low[i - 1])
            if low[i] < sar[i]:
                trend[i] = -1
                sar[i] = ep
                ep = low[i]
                af = step
            else:
                trend[i] = 1
                if high[i] > ep:
                    ep = high[i]
                    af = min(af + step, max_step)
        else:
            sar[i] = prev_sar + af * (ep - prev_sar)
            sar[i] = max(sar[i], high[i - 1], high[i - 2] if i >= 2 else high[i - 1])
            if high[i] > sar[i]:
                trend[i] = 1
                sar[i] = ep
                ep = high[i]
                af = step
            else:
                trend[i] = -1
                if low[i] < ep:
                    ep = low[i]
                    af = min(af + step, max_step)

    return pd.Series(sar, index=df.index), pd.Series(trend, index=df.index)


def fetch_ohlcv(ticker: str, interval: str, period: str) -> pd.DataFrame:
    try:
        df = yf.download(ticker, interval=interval, period=period, progress=False, auto_adjust=False)
        if df is None or df.empty:
            return pd.DataFrame()
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.dropna(subset=["Open", "High", "Low", "Close"])
        return df
    except Exception:
        return pd.DataFrame()


# --- GESTIÓ I AUDITORIA DEL CSV ---
def init_csv():
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode="w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                "Data_Hora", "Actiu", "Direccio", "Entrada",
                "Marge_Min", "Marge_Max", "Stop_Loss", "Target_1_17", "Estat"
            ])


def load_csv_rows():
    init_csv()
    with open(CSV_FILE, mode="r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_csv_rows(rows):
    fieldnames = [
        "Data_Hora", "Actiu", "Direccio", "Entrada",
        "Marge_Min", "Marge_Max", "Stop_Loss", "Target_1_17", "Estat"
    ]
    with open(CSV_FILE, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def audit_open_trades(ticker_map: dict):
    rows = load_csv_rows()
    updated = False
    for row in rows:
        if row.get("Estat") != "OBERTA":
            continue
        actiu = row["Actiu"]
        ticker = ticker_map.get(actiu)
        if not ticker:
            continue
        try:
            dt_entry = TZ_MADRID.localize(datetime.strptime(row["Data_Hora"], "%Y-%m-%d %H:%M"))
            sl = float(row["Stop_Loss"])
            tp = float(row["Target_1_17"])
            direction = row["Direccio"]
        except Exception:
            continue

        df_15m = fetch_ohlcv(ticker, "15m", "5d")
        if df_15m.empty:
            continue

        if df_15m.index.tz is None:
            df_15m.index = df_15m.index.tz_localize("UTC").tz_convert(TZ_MADRID)
        else:
            df_15m.index = df_15m.index.tz_convert(TZ_MADRID)

        after = df_15m[df_15m.index > dt_entry]
        for _, candle in after.iterrows():
            high = float(candle["High"])
            low = float(candle["Low"])
            if direction == "LONG":
                if low <= sl:
                    row["Estat"] = "NEGATIU (-1.0R)"
                    updated = True
                    break
                if high >= tp:
                    row["Estat"] = "POSITIU (+1.7R)"
                    updated = True
                    break
            elif direction == "SHORT":
                if high >= sl:
                    row["Estat"] = "NEGATIU (-1.0R)"
                    updated = True
                    break
                if low <= tp:
                    row["Estat"] = "POSITIU (+1.7R)"
                    updated = True
                    break

    if updated:
        save_csv_rows(rows)
    return rows


# --- TERMÒMETRE CRIPTO I VIX ---
def check_crypto_thermometer():
    bull_count = 0
    bear_count = 0
    btc_dir = 0
    eth_dir = 0

    for t in THERMOMETER_TICKERS:
        df_4h = fetch_ohlcv(t, "1h", "15d")
        if df_4h.empty or len(df_4h) < 40:
            continue
        df_4h = df_4h.resample("4h").agg({
            "Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"
        }).dropna()
        if len(df_4h) < 22:
            continue
        mid, _, _ = compute_bollinger(df_4h, 20, 2.0)
        close_now = float(df_4h["Close"].iloc[-1])
        mid_now = float(mid.iloc[-1])

        if close_now > mid_now:
            bull_count += 1
            if t == "BTC-USD":
                btc_dir = 1
            elif t == "ETH-USD":
                eth_dir = 1
        elif close_now < mid_now:
            bear_count += 1
            if t == "BTC-USD":
                btc_dir = -1
            elif t == "ETH-USD":
                eth_dir = -1

    if btc_dir == 1 and eth_dir == 1 and bull_count >= 4:
        return "BULL", "ALCISTA (Cripto ACTIU — només LONG)"
    elif btc_dir == -1 and eth_dir == -1 and bear_count >= 4:
        return "BEAR", "BAIXISTA (Cripto ACTIU — només SHORT)"
    else:
        if btc_dir != eth_dir or btc_dir == 0:
            motiu = "BTC i ETH no coincideixen"
        else:
            motiu = "mercat dividit"
        return "MIXED", f"SENSE TENDÈNCIA (Cripto BLOQUEJAT — {motiu})"


def check_vix_status():
    df_vix = fetch_ohlcv("^VIX", "15m", "2d")
    if df_vix.empty:
        return "N/D"
    val = float(df_vix["Close"].iloc[-1])
    if val >= 25.0:
        label = "POR ALTA"
    elif val >= 18.0:
        label = "INCERTESA"
    else:
        label = "CALMA"
    return f"{val:.2f} ({label})"


# --- ESCÀNER D'ENTRADA MULTI-TEMPORAL ---
def evaluate_asset(asset: dict, crypto_bias: str):
    if asset["type"] == "CRYPTO" and crypto_bias == "MIXED":
        return None

    ticker = asset["ticker"]
    df_1h = fetch_ohlcv(ticker, "1h", "30d")
    df_15m = fetch_ohlcv(ticker, "15m", "5d")

    if df_1h.empty or len(df_1h) < 30 or df_15m.empty or len(df_15m) < 30:
        return None

    # Construcció de 4h a partir d'1h
    df_4h = df_1h.resample("4h").agg({
        "Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"
    }).dropna()
    if len(df_4h) < 22:
        return None

    # 1. Context 4h (Bollinger + SAR)
    mid_4h, _, _ = compute_bollinger(df_4h, 20, 2.0)
    _, sar_trend_4h = compute_parabolic_sar(df_4h)
    c_4h = float(df_4h["Close"].iloc[-1])
    m_4h = float(mid_4h.iloc[-1])
    t_4h = int(sar_trend_4h.iloc[-1])

    dir_4h = None
    if c_4h > m_4h and t_4h == 1:
        dir_4h = "LONG"
    elif c_4h < m_4h and t_4h == -1:
        dir_4h = "SHORT"
    else:
        return None

    if asset["type"] == "CRYPTO":
        if dir_4h == "LONG" and crypto_bias != "BULL":
            return None
        if dir_4h == "SHORT" and crypto_bias != "BEAR":
            return None

    # 2. Context 1h (Bollinger + ADX > 20 + SL estructural)
    mid_1h, _, _ = compute_bollinger(df_1h, 20, 2.0)
    adx_1h = compute_adx(df_1h, 14)
    c_1h = float(df_1h["Close"].iloc[-1])
    m_1h = float(mid_1h.iloc[-1])
    adx_now = float(adx_1h.iloc[-1])

    if np.isnan(adx_now) or adx_now <= 20.0:
        return None

    if dir_4h == "LONG" and c_1h <= m_1h:
        return None
    if dir_4h == "SHORT" and c_1h >= m_1h:
        return None

    # 3. Confirmació 15m (última espelma tancada: iloc[-2])
    mid_15m, _, _ = compute_bollinger(df_15m, 20, 2.0)
    _, sar_trend_15m = compute_parabolic_sar(df_15m)
    k_15m, _ = compute_stoch_rsi(df_15m)

    idx_closed = -2
    c_15m = float(df_15m["Close"].iloc[idx_closed])
    m_15m = float(mid_15m.iloc[idx_closed])
    t_15m_now = int(sar_trend_15m.iloc[idx_closed])
    t_15m_prev1 = int(sar_trend_15m.iloc[idx_closed - 1])
    t_15m_prev2 = int(sar_trend_15m.iloc[idx_closed - 2])
    stoch_15m = float(k_15m.iloc[idx_closed])

    if np.isnan(stoch_15m):
        return None

    # Filtre de volum només per a Cripto
    if asset["type"] == "CRYPTO":
        vol_now = float(df_15m["Volume"].iloc[idx_closed])
        vol_avg = float(df_15m["Volume"].iloc[idx_closed - 20:idx_closed].mean())
        if vol_avg > 0 and vol_now < vol_avg:
            return None

    # Gir confirmat de SAR en les últimes 2 espelmes tancades + Stoch RSI ampliat (<55 / >45)
    if dir_4h == "LONG":
        sar_turned = (t_15m_now == 1) and (t_15m_prev1 == -1 or t_15m_prev2 == -1)
        if not (c_15m > m_15m and sar_turned and stoch_15m < 55.0):
            return None
    else:
        sar_turned = (t_15m_now == -1) and (t_15m_prev1 == 1 or t_15m_prev2 == 1)
        if not (c_15m < m_15m and sar_turned and stoch_15m > 45.0):
            return None

    # Preu actual i càlcul de risc (SL estructural d'1h entre 0,35 % i 2,0 %)
    entry = float(df_15m["Close"].iloc[-1])
    recent_1h = df_1h.iloc[-6:]

    if dir_4h == "LONG":
        raw_sl = float(recent_1h["Low"].min())
        risk_pct = (entry - raw_sl) / entry
        if risk_pct < 0.0035:
            sl = entry * (1 - 0.0035)
        elif risk_pct > 0.020:
            sl = entry * (1 - 0.020)
        else:
            sl = raw_sl
        risk = entry - sl
        tp = entry + (1.7 * risk)
    else:
        raw_sl = float(recent_1h["High"].max())
        risk_pct = (raw_sl - entry) / entry
        if risk_pct < 0.0035:
            sl = entry * (1 + 0.0035)
        elif risk_pct > 0.020:
            sl = entry * (1 + 0.020)
        else:
            sl = raw_sl
        risk = sl - entry
        tp = entry - (1.7 * risk)

    marge_min = entry * (1 - 0.0015)
    marge_max = entry * (1 + 0.0015)

    decimals = 4 if entry < 10 else 2
    return {
        "actiu": asset["name"],
        "direccio": dir_4h,
        "max_val": asset["max_val"],
        "entry": round(entry, decimals),
        "marge_min": round(marge_min, decimals),
        "marge_max": round(marge_max, decimals),
        "sl": round(sl, decimals),
        "tp": round(tp, decimals),
    }


def is_blocked_time(now_madrid: datetime) -> bool:
    t = now_madrid.time()
    # Candau nocturn: 22:30 h - 09:00 h
    if t >= datetime.strptime("22:30", "%H:%M").time() or t < datetime.strptime("09:00", "%H:%M").time():
        return True
    # Quarantena EUA: 13:45 h - 15:45 h
    if datetime.strptime("13:45", "%H:%M").time() <= t < datetime.strptime("15:45", "%H:%M").time():
        return True
    return False


def main():
    now_madrid = datetime.now(TZ_MADRID)
    hora_str = now_madrid.strftime("%H:%M")
    data_hora_str = now_madrid.strftime("%Y-%m-%d %H:%M")

    ticker_map = {a["name"]: a["ticker"] for a in ASSETS}
    rows = audit_open_trades(ticker_map)

    # Respectar candaus horaris (no envia missatges fora d'hores operatives)
    if is_blocked_time(now_madrid):
        print(f"[{hora_str}] Fora d'horari operatiu (candau actiu). Auditoria CSV completada.")
        return

    open_trades = [r for r in rows if r.get("Estat") == "OBERTA"]
    open_assets = {r["Actiu"] for r in open_trades}

    # Cooldown de 2 hores per actiu
    recent_assets = set()
    for r in rows:
        try:
            dt_prev = TZ_MADRID.localize(datetime.strptime(r["Data_Hora"], "%Y-%m-%d %H:%M"))
            if (now_madrid - dt_prev) < timedelta(hours=2):
                recent_assets.add(r["Actiu"])
        except Exception:
            pass

    crypto_bias, thermo_text = check_crypto_thermometer()
    vix_text = check_vix_status()

    signals = []
    slots_available = max(0, 2 - len(open_trades))

    if slots_available > 0:
        for asset in ASSETS:
            if asset["name"] in open_assets or asset["name"] in recent_assets:
                continue
            sig = evaluate_asset(asset, crypto_bias)
            if sig:
                signals.append(sig)
                rows.append({
                    "Data_Hora": data_hora_str,
                    "Actiu": sig["actiu"],
                    "Direccio": sig["direccio"],
                    "Entrada": sig["entry"],
                    "Marge_Min": sig["marge_min"],
                    "Marge_Max": sig["marge_max"],
                    "Stop_Loss": sig["sl"],
                    "Target_1_17": sig["tp"],
                    "Estat": "OBERTA",
                })
                if len(signals) >= slots_available:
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
                f"• <b>Tipus d'ordre:</b> {ordre}\n"
                f"• <b>Valor màxim:</b> {s['max_val']} (Risc màx. 350 $ – 500 $)\n"
                f"• <b>Precio orientatiu:</b> {s['entry']}\n"
                f"• <b>Marge vàlid (±0,15 %):</b> {s['marge_min']} – {s['marge_max']}\n"
                f"• <b>Orden de stop:</b> {s['sl']}\n"
                f"• <b>Orden de target:</b> {s['tp']} (1:1,7)\n"
                f"• <b>Context:</b> {thermo_text} | VIX {vix_text}"
            )
            send_telegram(msg)

    else:
        estat_pos = f"{len(open_trades)}/2 obertes" if open_trades else "Cap entrada confirmada"
        msg = (
            f"✅ <b>Vigilant Actiu ({hora_str} h)</b>\n"
            f"• <b>Sessió:</b> Mercat obert (Cripto + Futurs)\n"
            f"• <b>Termòmetre Cripto (4h):</b> {thermo_text}\n"
            f"• <b>Índex Por VIX (VXZ6):</b> {vix_text}\n"
            f"• <b>Escàner:</b> {estat_pos}"
        )
        send_telegram(msg)


if __name__ == "__main__":
    main()
