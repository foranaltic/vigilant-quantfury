#!/usr/bin/env python3
"""
================================================================================
PROTOCOL MESTRE v4.0 — EFICIÈNCIA REAL (foranaltic/vigilant-quantfury)
================================================================================
1. UNIVERS D'ACTIUS (36 actius sense venciments mensuals):
   - 20 Criptomonedes 24/7: BTC, ETH, SOL, XRP, BCH, LTC, DOT, ZEC, HYPE, NEAR,
     ADA, AVAX, LINK, SUI, UNI, DOGE, ATOM, APT, ARB, OP.
   - 7 Divises Forex 24/5: EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD,
     EUR/JPY, GBP/JPY.
   - 9 Futurs Continus 23/5: Or (GC=F), Plata (SI=F), Coure (HG=F),
     Petroli WTI (CL=F), Petroli Brent (BZ=F), Gas Natural (NG=F),
     S&P 500 (ES=F), Nasdaq 100 (NQ=F), Dow Jones (YM=F).
   - Radar VIX (^VIX): Termòmetre de Por continu + avís d'oportunitats extremes.

2. HORARIS I PROTECCIÓ MACROECONÒMICA (Hora Espanya / CET):
   - Candau nocturn global: 22:30 h – 09:00 h (prohibit obrir ordres).
   - Finestra freda d'obertura EUA/Futurs: No obre futurs abans de les 09:45 h
     ni després de les 21:00 h CET (divendres tall a les 19:30 h CET).
   - Quarantena obertura EUA: 13:45 h – 15:45 h (prohibit obrir ordres).
   - Escut Calendari Econòmic (±30 min): Bloqueja noves entrades 30 min abans i
     30 min després de notícies d'alt impacte (FOMC, Fed, CPI, NFP, BCE, BoJ).
   - Barrera Institucional BoJ: Bloqueja LONG en USD/JPY >= 160.50 (zona 161.00).

3. NOU PROTOCOL D'EFICIÈNCIA v4.0 (Mantenint els 36 actius):
   - Alineació de tendència: 4h i 1h en la mateixa direcció + ADX(14) > 22
     (Cripto/Forex) o ADX(14) > 25 (Futurs).
   - Termòmetre Cripto (4h): BTC + ETH alineats + mínim 4/6 del bloc principal.
   - Recàrrega Stoch RSI (15m): Ha d'haver baixat de 35 en les últimes 4 espelmes
     i girar amunt (LONG), o superat 65 i girar avall (SHORT).
   - Ruptura real d'estructura (15m): L'espelma tancada ha de trencar el màxim
     (LONG) o mínim (SHORT) de les 3 espelmes anteriors + gir Parabolic SAR.
   - Stop-Loss dinàmic per volatilitat: 1,8 × ATR(14) d'1h (límit màx. 2,5 %)
     per donar aire real a cada actiu segons el seu nervi.
   - Ràtio Target: 1:1,6 (equilibri matemàtic al 38,46 % d'encert).
================================================================================
"""

import csv
import os
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import requests
import yfinance as yf

TZ = ZoneInfo("Europe/Madrid")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()
CSV_FILE = "operacions.csv"
MAX_OPEN_TRADES = 5
RR_RATIO = 1.6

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
    ("PLATA (SI=F)", "SI=F", "10.000 $ – 15.000 $"),
    ("COURE (HG=F)", "HG=F", "10.000 $ – 15.000 $"),
    ("PETROLI WTI (CL=F)", "CL=F", "15.000 $ – 25.000 $"),
    ("PETROLI BRENT (BZ=F)", "BZ=F", "15.000 $ – 25.000 $"),
    ("GAS NATURAL (NG=F)", "NG=F", "10.000 $ – 15.000 $"),
    ("S&P 500 (ES=F)", "ES=F", "15.000 $ – 25.000 $"),
    ("NASDAQ 100 (NQ=F)", "NQ=F", "15.000 $ – 25.000 $"),
    ("DOW JONES (YM=F)", "YM=F", "15.000 $ – 25.000 $"),
]

CSV_HEADERS = [
    "Data_Hora",
    "Actiu",
    "Direccio",
    "Entrada",
    "Marge_Min",
    "Marge_Max",
    "Stop_Loss",
    "Target_1_16",
    "Estat",
]


def send_telegram(text: str) -> None:
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "Markdown",
        "disable_web_page_preview": True,
    }
    try:
        requests.post(url, json=payload, timeout=15)
    except Exception:
        pass


def check_macro_shield(now_cet: datetime) -> tuple[bool, str]:
    url = "https://nfs.faireconomy.media/ff_calendar_thisweek.xml"
    relevant_currencies = {"USD", "EUR", "JPY", "GBP"}
    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return False, ""
        root = ET.fromstring(resp.content)
        for event in root.findall("event"):
            impact = (event.findtext("impact") or "").strip()
            currency = (event.findtext("country") or "").strip().upper()
            title = (event.findtext("title") or "").strip()
            date_str = (event.findtext("date") or "").strip()
            time_str = (event.findtext("time") or "").strip().lower()
            if impact != "High" or currency not in relevant_currencies:
                continue
            if not date_str or not time_str or "day" in time_str or "tentative" in time_str:
                continue
            dt_utc = datetime.strptime(f"{date_str} {time_str}", "%m-%d-%Y %I:%M%p").replace(
                tzinfo=timezone.utc
            )
            dt_cet = dt_utc.astimezone(TZ)
            diff_min = abs((now_cet - dt_cet).total_seconds()) / 60.0
            if diff_min <= 30.0:
                return True, f"{currency}: {title} ({dt_cet.strftime('%H:%M')} h)"
    except Exception:
        return False, ""
    return False, ""


def fetch_df(ticker: str, interval: str, period: str) -> pd.DataFrame | None:
    try:
        df = yf.download(
            ticker,
            period=period,
            interval=interval,
            progress=False,
            auto_adjust=False,
            threads=False,
        )
        if df is None or df.empty:
            return None
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        df = df[["Open", "High", "Low", "Close", "Volume"]].dropna()
        if len(df) < 35:
            return None
        return df
    except Exception:
        return None


def compute_adx_and_atr(df: pd.DataFrame, period: int = 14) -> tuple[float, float]:
    high = df["High"].values.astype(float)
    low = df["Low"].values.astype(float)
    close = df["Close"].values.astype(float)
    tr = np.maximum(
        high[1:] - low[1:],
        np.maximum(np.abs(high[1:] - close[:-1]), np.abs(low[1:] - close[:-1])),
    )
    up_move = high[1:] - high[:-1]
    down_move = low[:-1] - low[1:]
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

    def rma(arr: np.ndarray, n: int) -> np.ndarray:
        out = np.zeros_like(arr)
        out[n - 1] = np.mean(arr[:n])
        for i in range(n, len(arr)):
            out[i] = (out[i - 1] * (n - 1) + arr[i]) / n
        return out

    atr = rma(tr, period)
    plus_di = 100.0 * rma(plus_dm, period) / np.where(atr == 0, 1e-9, atr)
    minus_di = 100.0 * rma(minus_dm, period) / np.where(atr == 0, 1e-9, atr)
    dx = 100.0 * np.abs(plus_di - minus_di) / np.where((plus_di + minus_di) == 0, 1e-9, plus_di + minus_di)
    adx = rma(dx, period)
    return float(adx[-1]), float(atr[-1])


def compute_psar(df: pd.DataFrame, step: float = 0.02, max_step: float = 0.2) -> np.ndarray:
    high = df["High"].values.astype(float)
    low = df["Low"].values.astype(float)
    close = df["Close"].values.astype(float)
    n = len(close)
    psar = np.zeros(n)
    bull = bool(close[1] >= close[0])
    af = step
    ep = float(high[0]) if bull else float(low[0])
    psar[0] = float(low[0]) if bull else float(high[0])

    for i in range(1, n):
        prev_psar = psar[i - 1]
        if bull:
            psar[i] = prev_psar + af * (ep - prev_psar)
            if i >= 2:
                psar[i] = min(psar[i], low[i - 1], low[i - 2])
            else:
                psar[i] = min(psar[i], low[i - 1])
            if low[i] < psar[i]:
                bull = False
                psar[i] = ep
                ep = low[i]
                af = step
            else:
                if high[i] > ep:
                    ep = high[i]
                    af = min(af + step, max_step)
        else:
            psar[i] = prev_psar + af * (ep - prev_psar)
            if i >= 2:
                psar[i] = max(psar[i], high[i - 1], high[i - 2])
            else:
                psar[i] = max(psar[i], high[i - 1])
            if high[i] > psar[i]:
                bull = True
                psar[i] = ep
                ep = high[i]
                af = step
            else:
                if low[i] < ep:
                    ep = low[i]
                    af = min(af + step, max_step)
    return psar


def compute_stoch_rsi_series(close: pd.Series, period: int = 14, k_smooth: int = 3) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / period, min_periods=period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    min_rsi = rsi.rolling(period).min()
    max_rsi = rsi.rolling(period).max()
    stoch = 100.0 * (rsi - min_rsi) / (max_rsi - min_rsi).replace(0, np.nan)
    return stoch.rolling(k_smooth).mean().fillna(50.0)


def get_crypto_thermometer() -> tuple[str, str]:
    core = ["BTC-USD", "ETH-USD", "XRP-USD", "BCH-USD", "LTC-USD", "DOT-USD"]
    bulls = 0
    bears = 0
    btc_dir = "NEUTRAL"
    eth_dir = "NEUTRAL"

    for sym in core:
        df4 = fetch_df(sym, "1h", "14d")
        if df4 is None:
            continue
        df4h = df4.resample("4h").agg(
            {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
        ).dropna()
        if len(df4h) < 22:
            continue
        mid = df4h["Close"].rolling(20).mean().iloc[-2]
        c = float(df4h["Close"].iloc[-2])
        d = "BULL" if c > mid else "BEAR"
        if d == "BULL":
            bulls += 1
        else:
            bears += 1
        if sym == "BTC-USD":
            btc_dir = d
        elif sym == "ETH-USD":
            eth_dir = d

    if btc_dir == "BULL" and eth_dir == "BULL" and bulls >= 4:
        return "LONG", "ALCISTA (Cripto ACTIU — només LONG)"
    if btc_dir == "BEAR" and eth_dir == "BEAR" and bears >= 4:
        return "SHORT", "BAIXISTA (Cripto ACTIU — només SHORT)"
    if btc_dir != eth_dir:
        return "BLOCKED", "SENSE TENDÈNCIA (Cripto BLOQUEJAT — BTC i ETH no coincideixen)"
    return "BLOCKED", "SENSE TENDÈNCIA (Cripto BLOQUEJAT — mercat dividit)"


def get_vix_radar() -> tuple[str, str]:
    df = fetch_df("^VIX", "15m", "5d")
    if df is None or len(df) < 25:
        return "N/D", ""
    val = float(df["Close"].iloc[-2])
    mid = float(df["Close"].rolling(20).mean().iloc[-2])
    psar = compute_psar(df.iloc[:-1])
    stoch = float(compute_stoch_rsi_series(df["Close"]).iloc[-2])

    if val < 18.0:
        label = "CALMA"
    elif val <= 25.0:
        label = "INCERTESA"
    else:
        label = "PÀNIC"

    status_txt = f"{val:.2f} ({label})"
    alert_txt = ""

    if val > 25.0 and val < mid and psar[-1] > val and stoch > 45.0:
        alert_txt = (
            f"SHORT VIX (^VIX a {val:.2f} — pic de pànic girant a la baixa; "
            f"revisa el futur VXF7/vigent a Quantfury)"
        )
    elif val < 16.0 and val > mid and psar[-1] < val and stoch < 55.0:
        alert_txt = (
            f"LONG VIX (^VIX a {val:.2f} — repunt des de calma extrema; "
            f"revisa el futur VXF7/vigent a Quantfury)"
        )

    return status_txt, alert_txt


def load_csv_rows() -> list[dict]:
    if not os.path.exists(CSV_FILE):
        return []
    with open(CSV_FILE, mode="r", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def save_csv_rows(rows: list[dict]) -> None:
    with open(CSV_FILE, mode="w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_HEADERS)
        writer.writeheader()
        writer.writerows(rows)


def update_open_trades(rows: list[dict]) -> list[dict]:
    ticker_map = {name: tk for name, tk, _ in (CRYPTO_ASSETS + FOREX_ASSETS + FUTURES_ASSETS)}
    for r in rows:
        if r.get("Estat") != "OBERTA":
            continue
        actiu = r["Actiu"]
        tk = ticker_map.get(actiu)
        if not tk:
            continue
        df = fetch_df(tk, "15m", "5d")
        if df is None:
            continue
        try:
            dt_open = datetime.strptime(r["Data_Hora"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        except Exception:
            continue
        idx_tz = df.index.tz_convert(TZ) if df.index.tzinfo else df.index.tz_localize("UTC").tz_convert(TZ)
        after = df[idx_tz > dt_open]
        if after.empty:
            continue
        sl = float(r["Stop_Loss"])
        tp = float(r.get("Target_1_16") or r.get("Target_1_17"))
        if r["Direccio"] == "LONG":
            if float(after["Low"].min()) <= sl:
                r["Estat"] = "NEGATIU (-1.0R)"
            elif float(after["High"].max()) >= tp:
                r["Estat"] = f"POSITIU (+{RR_RATIO}R)"
        else:
            if float(after["High"].max()) >= sl:
                r["Estat"] = "NEGATIU (-1.0R)"
            elif float(after["Low"].min()) <= tp:
                r["Estat"] = f"POSITIU (+{RR_RATIO}R)"
    return rows


def fmt_price(val: float) -> str:
    if val >= 1000:
        return f"{val:.2f}"
    if val >= 10:
        return f"{val:.3f}"
    return f"{val:.5f}"


def evaluate_asset(name: str, ticker: str, max_val: str, asset_type: str, crypto_bias: str) -> dict | None:
    if asset_type == "CRYPTO" and crypto_bias == "BLOCKED":
        return None

    df15 = fetch_df(ticker, "15m", "5d")
    df1h = fetch_df(ticker, "1h", "14d")
    if df15 is None or df1h is None or len(df1h) < 35 or len(df15) < 25:
        return None

    df4h = df1h.resample("4h").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}
    ).dropna()
    if len(df4h) < 22:
        return None

    adx_1h, atr_1h = compute_adx_and_atr(df1h.iloc[:-1], 14)
    min_adx = 25.0 if asset_type == "FUTURES" else 22.0
    if adx_1h <= min_adx or atr_1h <= 0:
        return None

    if asset_type == "CRYPTO":
        vol_closed = float(df15["Volume"].iloc[-2])
        vol_avg = float(df15["Volume"].iloc[-22:-2].mean())
        if vol_avg > 0 and vol_closed <= vol_avg:
            return None

    mid_4h = float(df4h["Close"].rolling(20).mean().iloc[-2])
    c_4h = float(df4h["Close"].iloc[-2])
    dir_4h = "LONG" if c_4h > mid_4h else "SHORT"

    mid_1h = float(df1h["Close"].rolling(20).mean().iloc[-2])
    c_1h = float(df1h["Close"].iloc[-2])
    dir_1h = "LONG" if c_1h > mid_1h else "SHORT"

    if dir_4h != dir_1h:
        return None
    if asset_type == "CRYPTO" and dir_4h != crypto_bias:
        return None

    c_15 = float(df15["Close"].iloc[-2])
    o_15 = float(df15["Open"].iloc[-2])
    mid_15 = float(df15["Close"].rolling(20).mean().iloc[-2])
    prev3_high = float(df15["High"].iloc[-5:-2].max())
    prev3_low = float(df15["Low"].iloc[-5:-2].min())

    psar_15 = compute_psar(df15.iloc[:-1])
    stoch_series = compute_stoch_rsi_series(df15["Close"])
    stoch_now = float(stoch_series.iloc[-2])
    stoch_prev = float(stoch_series.iloc[-3])
    stoch_recent_min = float(stoch_series.iloc[-6:-2].min())
    stoch_recent_max = float(stoch_series.iloc[-6:-2].max())

    if name == "USD/JPY" and dir_4h == "LONG" and c_15 >= 160.50:
        return None

    direction = None
    if dir_4h == "LONG":
        breakout_up = (c_15 > o_15) and (c_15 > mid_15) and (c_15 > prev3_high)
        sar_bull = psar_15[-1] < c_15
        stoch_recharged = (stoch_recent_min < 35.0) and (stoch_now > stoch_prev) and (stoch_now < 65.0)
        if breakout_up and sar_bull and stoch_recharged:
            direction = "LONG"
    else:
        breakout_down = (c_15 < o_15) and (c_15 < mid_15) and (c_15 < prev3_low)
        sar_bear = psar_15[-1] > c_15
        stoch_recharged = (stoch_recent_max > 65.0) and (stoch_now < stoch_prev) and (stoch_now > 35.0)
        if breakout_down and sar_bear and stoch_recharged:
            direction = "SHORT"

    if not direction:
        return None

    entry = c_15
    risk_dist = 1.8 * atr_1h
    risk_pct = risk_dist / entry
    if risk_pct > 0.025:
        return None

    if direction == "LONG":
        sl = entry - risk_dist
        tp = entry + (risk_dist * RR_RATIO)
    else:
        sl = entry + risk_dist
        tp = entry - (risk_dist * RR_RATIO)

    marge_min = entry * (1.0 - 0.0015)
    marge_max = entry * (1.0 + 0.0015)

    return {
        "actiu": name,
        "direccio": direction,
        "max_val": max_val,
        "entry": fmt_price(entry),
        "marge_min": fmt_price(marge_min),
        "marge_max": fmt_price(marge_max),
        "sl": fmt_price(sl),
        "tp": fmt_price(tp),
    }


def main() -> None:
    now = datetime.now(TZ)
    hora_str = now.strftime("%H:%M")
    t_minutes = now.hour * 60 + now.minute
    weekday = now.weekday()

    rows = load_csv_rows()
    rows = update_open_trades(rows)
    save_csv_rows(rows)

    if t_minutes >= (22 * 60 + 30) or t_minutes < (9 * 60):
        return
    if (13 * 60 + 45) <= t_minutes < (15 * 60 + 45):
        return

    macro_blocked, macro_reason = check_macro_shield(now)
    vix_text, vix_alert = get_vix_radar()
    crypto_bias, thermo_text = get_crypto_thermometer()

    if macro_blocked:
        msg = chr(10).join([
            f"🛡️ **ESCUT MACRO ACTIU ({hora_str} h)**",
            f"• **Bloqueig temporal (±30 min):** {macro_reason}",
            f"• **Termòmetre Cripto (4h):** {thermo_text}",
            f"• **Termòmetre Por VIX (^VIX):** {vix_text}",
            "• **Escàner:** Pausat per notícia d'alt impacte",
        ])
        send_telegram(msg)
        return

    is_weekend = weekday >= 5
    is_friday = weekday == 4
    allow_forex = (not is_weekend) and (not (is_friday and t_minutes >= (19 * 60 + 30)))
    allow_futures = (
        (not is_weekend)
        and (t_minutes >= (9 * 60 + 45))
        and (not (is_friday and t_minutes >= (19 * 60 + 30)))
        and (not (weekday < 4 and t_minutes >= (21 * 60)))
    )

    if vix_alert and allow_futures:
        msg_vix = chr(10).join([
            f"🌪️ **RADAR VIX — OPORTUNITAT MANUAL ({hora_str} h)**",
            f"• **Senyal detectat:** {vix_alert}",
            "• **Nota:** No s'ha registrat al CSV; comprova el venciment vigent i les 4 captures abans d'entrar.",
        ])
        send_telegram(msg_vix)

    open_trades = [r for r in rows if r.get("Estat") == "OBERTA"]
    open_assets = {r["Actiu"] for r in open_trades}

    recent_assets = set()
    for r in rows:
        try:
            dt_prev = datetime.strptime(r["Data_Hora"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
            if (now - dt_prev) < timedelta(hours=2):
                recent_assets.add(r["Actiu"])
        except Exception:
            pass

    signals = []
    slots_left = max(0, MAX_OPEN_TRADES - len(open_trades))

    if slots_left > 0:
        scan_list = [(n, tk, mv, "CRYPTO") for n, tk, mv in CRYPTO_ASSETS]
        if allow_forex:
            scan_list += [(n, tk, mv, "FOREX") for n, tk, mv in FOREX_ASSETS]
        if allow_futures:
            scan_list += [(n, tk, mv, "FUTURES") for n, tk, mv in FUTURES_ASSETS]

        for name, ticker, max_val, atype in scan_list:
            if len(signals) >= slots_left:
                break
            if name in open_assets or name in recent_assets:
                continue
            sig = evaluate_asset(name, ticker, max_val, atype, crypto_bias)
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
                        "Target_1_16": sig["tp"],
                        "Estat": "OBERTA",
                    }
                )

    if signals:
        save_csv_rows(rows)
        for s in signals:
            if s["direccio"] == "LONG":
                header = f"🟢 **ACTIVA LONG — {s['actiu']} ({hora_str} h)**"
                ordre = "COMPRA IMMEDIATA (Mercat)"
            else:
                header = f"🔴 **ACTIVA SHORT — {s['actiu']} ({hora_str} h)**"
                ordre = "VENTA IMMEDIATA (Mercat)"
            msg = chr(10).join([
                f"{header}",
                f"• **Tipus d'ordre:** {ordre}",
                f"• **Valor màxim:** {s['max_val']} (Risc màx. 350 $ – 500 $)",
                f"• **Precio orientatiu:** {s['entry']}",
                f"• **Marge vàlid (±0,15 %):** {s['marge_min']} – {s['marge_max']}",
                f"• **Orden de stop:** {s['sl']} (1,8x ATR)",
                f"• **Orden de target:** {s['tp']} (1:1,6)",
                f"• **Context:** {thermo_text} | VIX {vix_text}",
            ])
            send_telegram(msg)
    else:
        if is_weekend:
            sessio_txt = "Cap de setmana (Només Cripto 24/7)"
        elif not allow_futures:
            sessio_txt = "Finestra protecció Futurs (Cripto + Forex)"
        else:
            sessio_txt = "Mercat obert (36 actius: Cripto + Forex + Futurs)"

        estat_pos = f"{len(open_trades)}/{MAX_OPEN_TRADES} obertes" if open_trades else "Cap entrada confirmada"
        msg = chr(10).join([
            f"🔵 <b>Vigilant Actiu v4.0 ({hora_str} h)</b>",
            f"• <b>Sessió:</b> {sessio_txt}",
            f"• <b>Termòmetre Cripto (4h):</b> {thermo_text}",
            f"• <b>Termòmetre Por VIX (^VIX):</b> {vix_text}",
            f"• <b>Escàner (36 actius):</b> {estat_pos}",
        ])
        send_telegram(msg)


if __name__ == "__main__":
    main()
