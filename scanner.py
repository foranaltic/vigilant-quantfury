"""
PROTOCOL MESTRE v3.4 - FONT ÚNICA DE VERITAT (vigilant-quantfury)
- Actius vigilats: Criptos 24/7 + Futurs Continus 24h (Or, Plata, Coure, WTI, Brent, Gas Natural, S&P 500, Nasdaq, Dow Jones, VIX).
- Horaris (Europe/Madrid): Candau nocturn (22:30 - 09:00) i Quarantena EUA (13:45 - 15:45).
- Filtres d'eficiència: ADX(14) > 20 en 1h, Termòmetre Cripto (BTC + ETH alineats + mín. 4/6 en 4h),
  Bollinger(20,2), Parabolic SAR(0.02,0.02,0.2), Stoch RSI(14,14,3,3) en espelma tancada de 15m + Volum > SMA(20).
- Execució immediata: Marge vàlid ±0,15 %, SL estructural d'1h (0,35 % - 2,0 %), Target ràtio 1:1,7.
- Anti-duplicats: No repeteix senyals per a un actiu si ja té una operació OBERTA o va saltar fa menys de 2h.
- Sortida Telegram: Sempre envia fitxa completa (Tipus d'ordre, Valor màxim, Precio orientatiu, Marge vàlid, SL, Target).
"""

import os
import csv
import datetime
import pytz
import requests
import yfinance as yf
import pandas as pd
import numpy as np

TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID")
CSV_FILE = "operacions.csv"
TZ = pytz.timezone("Europe/Madrid")

CRYPTOS = {
    "BTC/USD": "BTC-USD",
    "ETH/USD": "ETH-USD",
    "SOL/USD": "SOL-USD",
    "XRP/USD": "XRP-USD",
    "BCH/USD": "BCH-USD",
    "LTC/USD": "LTC-USD",
    "DOT/USD": "DOT-USD",
    "ZEC/USD": "ZEC-USD",
    "HYPE/USD": "HYPE-USD",
}

FUTURES = {
    "OR (GC=F)": "GC=F",
    "PLATA (SI=F)": "SI=F",
    "COURE (HG=F)": "HG=F",
    "PETROLI WTI (CL=F)": "CL=F",
    "PETROLI BRENT (BZ=F)": "BZ=F",
    "GAS NATURAL (NG=F)": "NG=F",
    "S&P 500 (ES=F)": "ES=F",
    "NASDAQ 100 (NQ=F)": "NQ=F",
    "DOW JONES (YM=F)": "YM=F",
    "VIX (VXZ6)": "^VIX",
}

MAJORS_AND_FUTURES = {"BTC/USD", "ETH/USD"} | set(FUTURES.keys())
THERMOMETER_COINS = ["BTC-USD", "ETH-USD", "XRP-USD", "BCH-USD", "LTC-USD", "DOT-USD"]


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
        print("Telegram status:", r.status_code)
    except Exception as e:
        print("Error enviant Telegram:", e)


def is_market_locked(now: datetime.datetime) -> tuple[bool, str]:
    t = now.time()
    # Candau nocturn: 22:30 - 09:00
    if t >= datetime.time(22, 30) or t < datetime.time(9, 0):
        return True, "Candau nocturn (22:30 h – 09:00 h)"
    # Quarantena obertura EUA: 13:45 - 15:45
    if datetime.time(13, 45) <= t < datetime.time(15, 45):
        return True, "Quarantena EUA (13:45 h – 15:45 h)"
    return False, "Mercat obert (Cripto + Futurs)"


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    # Bollinger (20, 2)
    df["BB_MID"] = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    df["BB_UP"] = df["BB_MID"] + 2 * bb_std
    df["BB_LOW"] = df["BB_MID"] - 2 * bb_std

    # Parabolic SAR (0.02, 0.02, 0.2)
    psar = close.copy()
    bull = True
    af = 0.02
    max_af = 0.2
    ep = high.iloc[0]
    psar.iloc[0] = low.iloc[0]
    for i in range(1, len(df)):
        prev_psar = psar.iloc[i - 1]
        if bull:
            psar.iloc[i] = prev_psar + af * (ep - prev_psar)
            psar.iloc[i] = min(psar.iloc[i], low.iloc[i - 1], low.iloc[max(0, i - 2)])
            if low.iloc[i] < psar.iloc[i]:
                bull = False
                psar.iloc[i] = ep
                ep = low.iloc[i]
                af = 0.02
            else:
                if high.iloc[i] > ep:
                    ep = high.iloc[i]
                    af = min(af + 0.02, max_af)
        else:
            psar.iloc[i] = prev_psar + af * (ep - prev_psar)
            psar.iloc[i] = max(psar.iloc[i], high.iloc[i - 1], high.iloc[max(0, i - 2)])
            if high.iloc[i] > psar.iloc[i]:
                bull = True
                psar.iloc[i] = ep
                ep = high.iloc[i]
                af = 0.02
            else:
                if low.iloc[i] < ep:
                    ep = low.iloc[i]
                    af = min(af + 0.02, max_af)
    df["PSAR"] = psar

    # Stoch RSI (14, 14, 3, 3)
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    min_rsi = rsi.rolling(14).min()
    max_rsi = rsi.rolling(14).max()
    stoch_rsi = ((rsi - min_rsi) / (max_rsi - min_rsi).replace(0, np.nan)) * 100
    df["STOCH_K"] = stoch_rsi.rolling(3).mean()
    df["STOCH_D"] = df["STOCH_K"].rolling(3).mean()

    # ADX (14)
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    plus_di = 100 * (pd.Series(plus_dm, index=df.index).rolling(14).mean() / atr)
    minus_di = 100 * (pd.Series(minus_dm, index=df.index).rolling(14).mean() / atr)
    dx = (abs(plus_di - minus_di) / (plus_di + minus_di).replace(0, np.nan)) * 100
    df["ADX"] = dx.rolling(14).mean()

    # Volum SMA 20
    if "Volume" in df.columns:
        df["VOL_SMA20"] = df["Volume"].rolling(20).mean()
    else:
        df["VOL_SMA20"] = 0

    return df


def fetch_df(ticker: str, period: str, interval: str) -> pd.DataFrame | None:
    try:
        df = yf.download(ticker, period=period, interval=interval, progress=False, auto_adjust=True)
        if df is None or df.empty:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df.dropna(subset=["Close", "High", "Low"])
        if len(df) < 30:
            return None
        return compute_indicators(df)
    except Exception:
        return None


def get_crypto_thermometer() -> tuple[str, int, int]:
    bulls = 0
    bears = 0
    btc_dir = 0
    eth_dir = 0

    for ticker in THERMOMETER_COINS:
        df4 = fetch_df(ticker, period="30d", interval="1h")
        if df4 is None:
            continue
        df4 = df4.resample("4h").agg({
            "Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"
        }).dropna()
        if len(df4) < 25:
            continue
        df4 = compute_indicators(df4)
        last = df4.iloc[-1]
        is_bull = (last["Close"] > last["BB_MID"]) and (last["Close"] > last["PSAR"])
        is_bear = (last["Close"] < last["BB_MID"]) and (last["Close"] < last["PSAR"])

        if is_bull:
            bulls += 1
            if ticker == "BTC-USD":
                btc_dir = 1
            elif ticker == "ETH-USD":
                eth_dir = 1
        elif is_bear:
            bears += 1
            if ticker == "BTC-USD":
                btc_dir = -1
            elif ticker == "ETH-USD":
                eth_dir = -1

    if btc_dir == 1 and eth_dir == 1 and bulls >= 4:
        return "BULL", bulls, bears
    if btc_dir == -1 and eth_dir == -1 and bears >= 4:
        return "BEAR", bulls, bears
    return "MIXED", bulls, bears


def get_vix_status() -> tuple[float, str]:
    df = fetch_df("^VIX", period="5d", interval="15m")
    if df is None or df.empty:
        return 0.0, "SENSE DADES"
    val = float(df["Close"].iloc[-1])
    if val < 18.0:
        return val, "CALMA"
    if val < 25.0:
        return val, "INCERTESA"
    return val, "POR ALTA"


def load_csv_rows() -> list[dict]:
    if not os.path.exists(CSV_FILE):
        return []
    with open(CSV_FILE, mode="r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_csv_rows(rows: list[dict]):
    fieldnames = [
        "Data_Hora", "Actiu", "Direccio", "Entrada",
        "Marge_Min", "Marge_Max", "Stop_Loss", "Target_1_17", "Estat"
    ]
    with open(CSV_FILE, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def audit_open_operations(rows: list[dict], all_assets: dict) -> list[dict]:
    for row in rows:
        if row.get("Estat") != "OBERTA":
            continue
        actiu = row["Actiu"]
        ticker = all_assets.get(actiu)
        if not ticker:
            continue
        df = fetch_df(ticker, period="5d", interval="15m")
        if df is None or df.empty:
            continue
        try:
            open_dt = TZ.localize(datetime.datetime.strptime(row["Data_Hora"], "%Y-%m-%d %H:%M"))
            df_idx = df.index.tz_convert(TZ) if df.index.tzinfo else df.index.tz_localize("UTC").tz_convert(TZ)
            sub = df[df_idx >= open_dt]
            if sub.empty:
                continue
            sl = float(row["Stop_Loss"])
            tp = float(row["Target_1_17"])
            direccio = row["Direccio"]
            for _, candle in sub.iterrows():
                if direccio == "LONG":
                    if candle["Low"] <= sl:
                        row["Estat"] = "NEGATIU (-1.0R)"
                        break
                    if candle["High"] >= tp:
                        row["Estat"] = "POSITIU (+1.7R)"
                        break
                elif direccio == "SHORT":
                    if candle["High"] >= sl:
                        row["Estat"] = "NEGATIU (-1.0R)"
                        break
                    if candle["Low"] <= tp:
                        row["Estat"] = "POSITIU (+1.7R)"
                        break
        except Exception:
            continue
    return rows


def has_recent_or_open_signal(rows: list[dict], actiu: str, now: datetime.datetime) -> bool:
    for row in rows:
        if row.get("Actiu") != actiu:
            continue
        if row.get("Estat") == "OBERTA":
            return True
        try:
            dt = TZ.localize(datetime.datetime.strptime(row["Data_Hora"], "%Y-%m-%d %H:%M"))
            if (now - dt).total_seconds() < 7200:  # Cooldown de 2 hores
                return True
        except Exception:
            continue
    return False


def evaluate_asset(name: str, ticker: str, is_crypto: bool, thermo_state: str) -> dict | None:
    if is_crypto and thermo_state == "MIXED":
        return None

    df1h = fetch_df(ticker, period="30d", interval="1h")
    if df1h is None or len(df1h) < 30:
        return None

    df4h = df1h.resample("4h").agg({
        "Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"
    }).dropna()
    if len(df4h) < 25:
        return None
    df4h = compute_indicators(df4h)

    df15 = fetch_df(ticker, period="5d", interval="15m")
    if df15 is None or len(df15) < 30:
        return None

    last4 = df4h.iloc[-1]
    last1 = df1h.iloc[-1]
    # Espelma tancada de 15m (-2) i preu actual (-1)
    closed15 = df15.iloc[-2]
    current_price = float(df15["Close"].iloc[-1])

    # Filtre ADX > 20 en 1h
    if pd.isna(last1["ADX"]) or last1["ADX"] <= 20:
        return None

    # Filtre de volum en espelma tancada de 15m (si el ticker reporta volum > 0)
    if closed15["VOL_SMA20"] > 0 and closed15["Volume"] < closed15["VOL_SMA20"]:
        return None

    # Avaluació LONG
    bull_4h = (last4["Close"] > last4["BB_MID"]) and (last4["Close"] > last4["PSAR"])
    bull_1h = (last1["Close"] > last1["BB_MID"]) and (last1["Close"] > last1["PSAR"])
    bull_15m = (
        (closed15["Close"] > closed15["BB_MID"])
        and (closed15["Close"] > closed15["PSAR"])
        and (closed15["STOCH_K"] < 45)
        and (closed15["STOCH_K"] > closed15["STOCH_D"])
    )

    if bull_4h and bull_1h and bull_15m:
        if is_crypto and thermo_state != "BULL":
            return None
        sl_candidate = min(float(df1h["PSAR"].iloc[-1]), float(df1h["Low"].iloc[-3:].min()))
        dist_pct = (current_price - sl_candidate) / current_price
        if dist_pct < 0.0035:
            sl_candidate = current_price * (1 - 0.0045)
            dist_pct = 0.0045
        if dist_pct > 0.020:
            return None
        tp = current_price + (current_price - sl_candidate) * 1.7
        return {
            "actiu": name,
            "direccio": "LONG",
            "entrada": current_price,
            "marge_min": current_price * (1 - 0.0015),
            "marge_max": current_price * (1 + 0.0015),
            "sl": sl_candidate,
            "tp": tp,
        }

    # Avaluació SHORT
    bear_4h = (last4["Close"] < last4["BB_MID"]) and (last4["Close"] < last4["PSAR"])
    bear_1h = (last1["Close"] < last1["BB_MID"]) and (last1["Close"] < last1["PSAR"])
    bear_15m = (
        (closed15["Close"] < closed15["BB_MID"])
        and (closed15["Close"] < closed15["PSAR"])
        and (closed15["STOCH_K"] > 55)
        and (closed15["STOCH_K"] < closed15["STOCH_D"])
    )

    if bear_4h and bear_1h and bear_15m:
        if is_crypto and thermo_state != "BEAR":
            return None
        sl_candidate = max(float(df1h["PSAR"].iloc[-1]), float(df1h["High"].iloc[-3:].max()))
        dist_pct = (sl_candidate - current_price) / current_price
        if dist_pct < 0.0035:
            sl_candidate = current_price * (1 + 0.0045)
            dist_pct = 0.0045
        if dist_pct > 0.020:
            return None
        tp = current_price - (sl_candidate - current_price) * 1.7
        return {
            "actiu": name,
            "direccio": "SHORT",
            "entrada": current_price,
            "marge_min": current_price * (1 - 0.0015),
            "marge_max": current_price * (1 + 0.0015),
            "sl": sl_candidate,
            "tp": tp,
        }

    return None


def fmt_price(val: float) -> str:
    if val >= 1000:
        return f"{val:.2f}"
    if val >= 10:
        return f"{val:.3f}"
    return f"{val:.4f}"


def main():
    now = datetime.datetime.now(TZ)
    hora_str = now.strftime("%H:%M")
    data_hora_str = now.strftime("%Y-%m-%d %H:%M")

    all_assets = {**CRYPTOS, **FUTURES}
    rows = load_csv_rows()
    rows = audit_open_operations(rows, all_assets)
    save_csv_rows(rows)

    locked, session_msg = is_market_locked(now)
    if locked:
        print(f"[{hora_str}] Fora d'horari operatiu: {session_msg}")
        return

    thermo_state, bulls, bears = get_crypto_thermometer()
    vix_val, vix_label = get_vix_status()

    signals = []
    # Respectem màxim 2 operacions obertes simultàniament
    open_count = sum(1 for r in rows if r.get("Estat") == "OBERTA")

    for name, ticker in all_assets.items():
        if open_count + len(signals) >= 2:
            break
        if has_recent_or_open_signal(rows, name, now):
            continue
        is_crypto = name in CRYPTOS
        sig = evaluate_asset(name, ticker, is_crypto, thermo_state)
        if sig:
            signals.append(sig)
            rows.append({
                "Data_Hora": data_hora_str,
                "Actiu": sig["actiu"],
                "Direccio": sig["direccio"],
                "Entrada": fmt_price(sig["entrada"]),
                "Marge_Min": fmt_price(sig["marge_min"]),
                "Marge_Max": fmt_price(sig["marge_max"]),
                "Stop_Loss": fmt_price(sig["sl"]),
                "Target_1_17": fmt_price(sig["tp"]),
                "Estat": "OBERTA",
            })

    if signals:
        save_csv_rows(rows)
        for s in signals:
            is_long = s["direccio"] == "LONG"
            emoji = "🟢" if is_long else "🔴"
            ordre_txt = "ORDEN DE COMPRA IMMEDIATA" if is_long else "ORDEN DE VENTA IMMEDIATA"
            val_max = "15.000 $ – 25.000 $" if s["actiu"] in MAJORS_AND_FUTURES else "10.000 $ – 15.000 $"
            msg = (
                f"{emoji} <b>ACTIVA {s['direccio']} — {s['actiu']} ({hora_str} h)</b>
"
                f"• <b>Tipus d'ordre:</b> {ordre_txt}
"
                f"• <b>Valor màxim:</b> {val_max} (Risc màx. 350 $ – 500 $)
"
                f"• <b>Precio orientatiu:</b> {fmt_price(s['entrada'])}
"
                f"• <b>Marge vàlid (±0,15 %):</b> {fmt_price(s['marge_min'])} – {fmt_price(s['marge_max'])}
"
                f"• <b>Orden de stop:</b> {fmt_price(s['sl'])}
"
                f"• <b>Orden de target:</b> {fmt_price(s['tp'])} (1:1,7)
"
                f"<i>(Valida la captura d'1m abans d'executar a Quantfury)</i>"
            )
            send_telegram(msg)
    else:
        heartbeat = (
            f"✅ <b>Vigilant Actiu ({hora_str} h)</b>
"
            f"• <b>Sessió:</b> {session_msg}
"
            f"• <b>Termòmetre Cripto (4h):</b> {thermo_state} (🟢 {bulls}/6 | 🔴 {bears}/6)
"
            f"• <b>Índex Por VIX (VXZ6):</b> {vix_val:.2f} ({vix_label})
"
            f"• <b>Operacions obertes al registre:</b> {open_count}/2
"
            f"• <b>Escàner:</b> Cap entrada confirmada"
        )
        send_telegram(heartbeat)


if __name__ == "__main__":
    main()
