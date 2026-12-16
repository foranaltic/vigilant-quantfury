#!/usr/bin/env python3
"""
================================================================================
PROTOCOL MESTRE v4.2 — BLINDATGE MACRO & CRIPTO (foranaltic/vigilant-quantfury)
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

2. HORARIS I PROTECCIÓ MACROECONÒMICA / CRIPTO (Hora Espanya / CET):
   - Candau nocturn global: 22:30 h – 09:00 h (prohibit obrir ordres).
   - Finestra freda d'obertura EUA/Futurs: No obre futurs abans de les 09:45 h
     ni després de les 21:00 h CET (divendres tall a les 19:30 h CET).
   - Quarantena obertura EUA: 13:45 h – 15:45 h (prohibit obrir ordres).
   - Escut Calendari Econòmic (±45 min): Bloqueja noves entrades 45 min abans i
     45 min després de notícies d'alt impacte (FOMC, Fed, CPI, NFP, Retail Sales,
     BCE, BoE, BoJ).
   - Escut Esdeveniments Especials Cripto & Venciments Opcions BTC:
     * Bloqueja noves entrades en Cripto durant dates crítiques configurades
       (p. ex. 18/12 límit fusió Trump Media, 25/12 venciment opcions BTC).
     * Bloqueja automàticament Cripto cada últim divendres de mes de 09:00 h a
       11:00 h CET (venciment mensual/trimestral d'opcions Deribit 08:00 UTC).
   - Barrera Institucional BoJ: Bloqueja LONG en USD/JPY >= 160.50 (zona 161.00).

3. PROTOCOL D'EFICIÈNCIA v4.2:
   - Kill-Switch Diari: Si hi ha >= 2 operacions negatives (-2,0 R) el mateix dia,
     atura noves entrades fins l'endemà a les 09:00 h CET.
   - Alineació de tendència: 4h, 1h i EMA(50) en 15m a favor + ADX(14) > 22
     (Cripto/Forex) o ADX(14) > 25 (Futurs).
   - Termòmetre Cripto (4h): BTC + ETH alineats + mínim 4/6 del bloc principal.
   - Stoch RSI Blindat (15m): Recàrrega (< 35 LONG / > 65 SHORT) + encreuament
     real K > D (amb K > 20 en LONG) o K < D (amb K < 80 en SHORT).
   - Ruptura real d'estructura (15m): Espelma tancada trencant màxim/mínim de
     3 espelmes anteriors + gir Parabolic SAR + filtre anti-walking the band.
   - Stop-Loss dinàmic: 1,8 × ATR(14) d'1h (límit màx. 2,5 %) | Target 1:1,6.
================================================================================
"""

import calendar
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
MAX_DAILY_LOSSES = 2
RR_RATIO = 1.6

# Dates i finestres horàries (CET) d'esdeveniments especials que afecten Cripto
# Format: ("YYYY-MM-DD", hora_inici_HHMM, hora_fi_HHMM, "Descripció")
SPECIAL_CRYPTO_EVENTS = [
    ("2026-12-18", "09:00", "22:30", "Límit fusió Trump Media (garantia BTC) + Decisió BoJ"),
    ("2026-12-25", "09:00", "22:30", "Venciment trimestral d'opcions BTC (9.840 M$)"),
]

CRYPTO_ASSETS = [
    ("BTC/USD", "BTC-USD", "3.000 $ – 5.000 $"),
    ("ETH/USD", "ETH-USD", "3.000 $ – 5.000 $"),
    ("SOL/USD", "SOL-USD", "3.000 $ – 5.000 $"),
    ("XRP/USD", "XRP-USD", "3.000 $ – 5.000 $"),
    ("BCH/USD", "BCH-USD", "3.000 $ – 5.000 $"),
    ("LTC/USD", "LTC-USD", "3.000 $ – 5.000 $"),
    ("DOT/USD", "DOT-USD", "3.000 $ – 5.000 $"),
    ("ZEC/USD", "ZEC-USD", "3.000 $ – 5.000 $"),
    ("HYPE/USD", "HYPE32196-USD", "3.000 $ – 5.000 $"),
    ("NEAR/USD", "NEAR-USD", "3.000 $ – 5.000 $"),
    ("ADA/USD", "ADA-USD", "3.000 $ – 5.000 $"),
    ("AVAX/USD", "AVAX-USD", "3.000 $ – 5.000 $"),
    ("LINK/USD", "LINK-USD", "3.000 $ – 5.000 $"),
    ("SUI/USD", "SUI20947-USD", "3.000 $ – 5.000 $"),
    ("UNI/USD", "UNI7083-USD", "3.000 $ – 5.000 $"),
    ("DOGE/USD", "DOGE-USD", "3.000 $ – 5.000 $"),
    ("ATOM/USD", "ATOM-USD", "3.000 $ – 5.000 $"),
    ("APT/USD", "APT21794-USD", "3.000 $ – 5.000 $"),
    ("ARB/USD", "ARB11841-USD", "3.000 $ – 5.000 $"),
    ("OP/USD", "OP-USD", "3.000 $ – 5.000 $"),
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
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        requests.post(url, json=payload, timeout=15)
    except Exception:
        pass


def check_macro_shield(now_cet: datetime) -> tuple[bool, str]:
    """Comprova notícies vermelles (High Impact) ±45 min a ForexFactory XML."""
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
            if diff_min <= 45.0:
                return True, f"{currency}: {title} ({dt_cet.strftime('%H:%M')} h)"
    except Exception:
        return False, ""
    return False, ""


def check_crypto_event_shield(now_cet: datetime) -> tuple[bool, str]:
    """Bloqueja Cripto en dates crítiques o en venciments mensuals d'opcions BTC (Deribit)."""
    today_str = now_cet.strftime("%Y-%m-%d")
    t_minutes = now_cet.hour * 60 + now_cet.minute

    # 1) Dates especials configurades manualment
    for ev_date, start_hm, end_hm, desc in SPECIAL_CRYPTO_EVENTS:
        if today_str == ev_date:
            sh, sm = map(int, start_hm.split(":"))
            eh, em = map(int, end_hm.split(":"))
            if (sh * 60 + sm) <= t_minutes <= (eh * 60 + em):
                return True, desc

    # 2) Últim divendres de cada mes entre 09:00 h i 11:00 h CET (venciment opcions 08:00 UTC)
    if now_cet.weekday() == 4:
        last_day = calendar.monthrange(now_cet.year, now_cet.month)[1]
        if (last_day - now_cet.day) < 7 and (9 * 60) <= t_minutes <= (11 * 60):
            return True, "Venciment mensual d'opcions BTC/ETH (08:00 UTC / 09:00–11:00 CET)"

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
        if len(df) < 55:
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
    bull = bool(close[1] >= close[0]) if n > 1 else True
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


def compute_stoch_rsi_kd(close: pd.Series, period: int = 14, k_smooth: int = 3, d_smooth: int = 3) -> tuple[pd.Series, pd.Series]:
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
    k = stoch.rolling(k_smooth).mean().fillna(50.0)
    d = k.rolling(d_smooth).mean().fillna(50.0)
    return k, d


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
    k_series, d_series = compute_stoch_rsi_kd(df["Close"])
    k_val = float(k_series.iloc[-2])
    d_val = float(d_series.iloc[-2])

    if val < 18.0:
        label = "CALMA"
    elif val <= 25.0:
        label = "INCERTESA"
    else:
        label = "PÀNIC"

    status_txt = f"{val:.2f} ({label})"
    alert_txt = ""

    if val > 25.0 and val < mid and psar[-1] > val and k_val < d_val and k_val < 80.0:
        alert_txt = (
            f"SHORT VIX (^VIX a {val:.2f} — pic de pànic girant a la baixa; "
            f"revisa el futur VXF7/vigent a Quantfury)"
        )
    elif val < 16.0 and val > mid and psar[-1] < val and k_val > d_val and k_val > 20.0:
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


def count_today_losses(rows: list[dict], now_cet: datetime) -> int:
    today_prefix = now_cet.strftime("%Y-%m-%d")
    losses = 0
    for r in rows:
        if r.get("Data_Hora", "").startswith(today_prefix) and "NEGATIU" in r.get("Estat", ""):
            losses += 1
    return losses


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
    if df15 is None or df1h is None or len(df1h) < 55 or len(df15) < 55:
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

    # Dades de 15m (espelma tancada -2)
    c_15 = float(df15["Close"].iloc[-2])
    o_15 = float(df15["Open"].iloc[-2])
    h_15 = float(df15["High"].iloc[-2])
    l_15 = float(df15["Low"].iloc[-2])
    prev_h_15 = float(df15["High"].iloc[-3])
    prev_l_15 = float(df15["Low"].iloc[-3])

    bb_mid = df15["Close"].rolling(20).mean()
    bb_std = df15["Close"].rolling(20).std()
    mid_15 = float(bb_mid.iloc[-2])
    upper_15 = float((bb_mid + 2.0 * bb_std).iloc[-2])
    lower_15 = float((bb_mid - 2.0 * bb_std).iloc[-2])
    prev_upper_15 = float((bb_mid + 2.0 * bb_std).iloc[-3])
    prev_lower_15 = float((bb_mid - 2.0 * bb_std).iloc[-3])

    ema50_15 = float(df15["Close"].ewm(span=50, adjust=False).mean().iloc[-2])
    ema50_prev = float(df15["Close"].ewm(span=50, adjust=False).mean().iloc[-3])

    prev3_high = float(df15["High"].iloc[-5:-2].max())
    prev3_low = float(df15["Low"].iloc[-5:-2].min())

    psar_15 = compute_psar(df15.iloc[:-1])
    k_series, d_series = compute_stoch_rsi_kd(df15["Close"])
    k_now = float(k_series.iloc[-2])
    d_now = float(d_series.iloc[-2])
    k_prev = float(k_series.iloc[-3])
    k_recent_min = float(k_series.iloc[-6:-2].min())
    k_recent_max = float(k_series.iloc[-6:-2].max())

    # Barrera institucional USD/JPY >= 160.50 (zona BoJ 161.00)
    if name == "USD/JPY" and dir_4h == "LONG" and c_15 >= 160.50:
        return None

    direction = None
    if dir_4h == "LONG":
        # 1) Tendència EMA 50 alcista + ruptura màxim 3 espelmes + dins de Bollinger
        trend_ok = (c_15 > ema50_15) and (ema50_15 >= ema50_prev)
        breakout_up = (c_15 > o_15) and (c_15 > mid_15) and (c_15 > prev3_high) and (c_15 < upper_15)
        # 2) Anti-walking the band baixista previ + Parabolic SAR alcista
        not_walking_lower = (prev_l_15 > prev_lower_15) and (l_15 > lower_15)
        sar_bull = psar_15[-1] < c_15
        # 3) Stoch RSI venint de recàrrega (< 35), creuant K > D i per sobre de 20
        stoch_ok = (k_recent_min < 35.0) and (k_now > d_now) and (k_now > k_prev) and (20.0 < k_now < 65.0)
        if trend_ok and breakout_up and not_walking_lower and sar_bull and stoch_ok:
            direction = "LONG"
    else:
        # 1) Tendència EMA 50 baixista + ruptura mínim 3 espelmes + dins de Bollinger
        trend_ok = (c_15 < ema50_15) and (ema50_15 <= ema50_prev)
        breakout_down = (c_15 < o_15) and (c_15 < mid_15) and (c_15 < prev3_low) and (c_15 > lower_15)
        # 2) Anti-walking the band alcista (evita vendre monedes enganxades a banda superior)
        not_walking_upper = (prev_h_15 < prev_upper_15) and (h_15 < upper_15)
        sar_bear = psar_15[-1] > c_15
        # 3) Stoch RSI venint de recàrrega (> 65), creuant K < D i per sota de 80
        stoch_ok = (k_recent_max > 65.0) and (k_now < d_now) and (k_now < k_prev) and (35.0 < k_now < 80.0)
        if trend_ok and breakout_down and not_walking_upper and sar_bear and stoch_ok:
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

    # Candau nocturn (22:30 - 09:00) i Quarantena EUA (13:45 - 15:45)
    if t_minutes >= (22 * 60 + 30) or t_minutes < (9 * 60):
        return
    if (13 * 60 + 45) <= t_minutes < (15 * 60 + 45):
        return

    # Kill-Switch Diari (màx. 2 pèrdues al dia)
    today_losses = count_today_losses(rows, now)
    if today_losses >= MAX_DAILY_LOSSES:
        msg_ks = chr(10).join([
            f"🛑 <b>KILL-SWITCH DIARI ACTIU ({hora_str} h)</b>",
            f"• <b>Motiu:</b> S'han assolit {today_losses} operacions negatives avui (-{today_losses}.0 R).",
            "• <b>Acció:</b> Noves entrades bloquejades fins demà a les 09:00 h CET.",
        ])
        send_telegram(msg_ks)
        return

    macro_blocked, macro_reason = check_macro_shield(now)
    crypto_event_blocked, crypto_event_reason = check_crypto_event_shield(now)
    vix_text, vix_alert = get_vix_radar()
    crypto_bias, thermo_text = get_crypto_thermometer()

    if macro_blocked:
        msg = chr(10).join([
            f"🛡️ <b>ESCUT MACRO ACTIU ({hora_str} h)</b>",
            f"• <b>Bloqueig temporal (±45 min):</b> {macro_reason}",
            f"• <b>Termòmetre Cripto (4h):</b> {thermo_text}",
            f"• <b>Termòmetre Por VIX (^VIX):</b> {vix_text}",
            "• <b>Escàner:</b> Pausat per notícia d'alt impacte",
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
            f"🌪️ <b>RADAR VIX — OPORTUNITAT MANUAL ({hora_str} h)</b>",
            f"• <b>Senyal detectat:</b> {vix_alert}",
            "• <b>Nota:</b> No s'ha registrat al CSV; comprova el venciment vigent i les 4 captures abans d'entrar.",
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
        scan_list = []
        if not crypto_event_blocked:
            scan_list += [(n, tk, mv, "CRYPTO") for n, tk, mv in CRYPTO_ASSETS]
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
                header = f"🟢 <b>ACTIVA LONG — {s['actiu']} ({hora_str} h)</b>"
                ordre = "COMPRA IMMEDIATA (Mercat)"
            else:
                header = f"🔴 <b>ACTIVA SHORT — {s['actiu']} ({hora_str} h)</b>"
                ordre = "VENTA IMMEDIATA (Mercat)"
            msg = chr(10).join([
                f"{header}",
                f"• <b>Tipus d'ordre:</b> {ordre}",
                f"• <b>Valor màxim:</b> {s['max_val']} (Risc màx. 350 $ – 500 $)",
                f"• <b>Precio orientatiu:</b> {s['entry']}",
                f"• <b>Marge vàlid (±0,15 %):</b> {s['marge_min']} – {s['marge_max']}",
                f"• <b>Orden de stop:</b> {s['sl']} (1,8x ATR)",
                f"• <b>Orden de target:</b> {s['tp']} (1:1,6)",
                f"• <b>Context:</b> {thermo_text} | VIX {vix_text}",
            ])
            send_telegram(msg)
    else:
        if is_weekend:
            sessio_txt = "Cap de setmana (Només Cripto 24/7)"
        elif not allow_futures:
            sessio_txt = "Finestra protecció Futurs (Cripto + Forex)"
        else:
            sessio_txt = "Mercat obert (36 actius: Cripto + Forex + Futurs)"

        if crypto_event_blocked:
            crypto_status_line = f"🛡️ Cripto BLOQUEJAT: {crypto_event_reason}"
        else:
            crypto_status_line = thermo_text

        estat_pos = f"{len(open_trades)}/{MAX_OPEN_TRADES} obertes" if open_trades else "Cap entrada confirmada"
        msg = chr(10).join([
            f"🔵 <b>Vigilant Actiu v4.2 ({hora_str} h)</b>",
            f"• <b>Sessió:</b> {sessio_txt}",
            f"• <b>Termòmetre Cripto (4h):</b> {crypto_status_line}",
            f"• <b>Termòmetre Por VIX (^VIX):</b> {vix_text}",
            f"• <b>Escàner (36 actius):</b> {estat_pos} | Pèrdues avui: {today_losses}/{MAX_DAILY_LOSSES}",
        ])
        send_telegram(msg)


if __name__ == "__main__":
    main()
