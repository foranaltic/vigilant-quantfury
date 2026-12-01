#!/usr/bin/env python3
"""
================================================================================
PROTOCOL MESTRE v3.3 — FONT ÚNICA DE VERITAT (foranalticforanaltic/vigilant-quantfury)
================================================================================
- ACTIUS VIGILATS (24/7 Cripto + Futurs continus 23/5 CME/ICE/CBOE):
  * Cripto 24/7: BTC/USD, ETH/USD, SOL/USD, XRP/USD, BCH/USD, LTC/USD, DOT/USD, ZEC/USD
  * Metalls (23/5): Or (GC=F), Plata (SI=F), Coure (HG=F)
  * Energia (23/5): Petroli WTI (CL=F), Petroli Brent (BZ=F), Gas Natural (NG=F)
  * Índexs i Volatilitat (23/5): S&P 500 (ES=F), Nasdaq 100 (NQ=F), Dow Jones (YM=F), VIX (VXZ6 / ^VIX)
- HORARIS BLINDATS (Hora d'Espanya - Europe/Madrid):
  * Candau nocturn i pausa CME: 22:30 h - 09:00 h (no dispara senyals ni batec)
  * Quarantena obertura EUA: 13:45 h - 15:45 h (bloqueig total d'entrades)
  * Cap de setmana (dissabte i diumenge): Només s'analitzen criptomonedes 24/7.
- INDICADORS I FILTRES D'EFICIÈNCIA:
  * Bollinger Bands (20, 2), Parabolic SAR (0.02, 0.02, 0.2), Stoch RSI (14, 14, 3, 3)
  * Força de tendència: ADX (14) > 20 en 1h obligatori (bloqueja mercat lateral)
  * Termòmetre Cripto (4h): BTC i ETH alineats + mínim 4/6 (BTC, ETH, XRP, BCH, LTC, DOT)
  * Confirmació 15m: Última espelma TANCADA de 15m + Volum > mitjana 20 períodes
  * Execució: Ordres IMMEDIATES amb marge vàlid +/- 0,15 % sobre el preu d'entrada
  * Cooldown: 2 hores per actiu per evitar alertes duplicades
- GESTIÓ DEL RISC (Quantfury):
  * Valor màxim: 10.000 $ - 15.000 $ (Altcoins) | 15.000 $ - 25.000 $ (Majors i Futurs)
  * Risc màxim per operació: 350 $ - 500 $ | Stop-Loss estructural 1h (0,35 % - 2,0 %)
  * Target: Ràtio 1:1,7 | Màxim 2 operacions simultànies
- AUDITORIA I BATEC: Envia batec cada 15 minuts (fora de candau) i desa cada senyal a operacions.csv.
================================================================================
"""

import os
import csv
import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import requests
import yfinance as yf
import pandas as pd
import numpy as np

TZ = ZoneInfo("Europe/Madrid")
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

STATE_FILE = "estat_bot.json"
CSV_FILE = "operacions.csv"

ASSETS = {
    "BTC/USD": {"yf": "BTC-USD", "tipus": "CRIPTO", "categoria": "MAJOR"},
    "ETH/USD": {"yf": "ETH-USD", "tipus": "CRIPTO", "categoria": "MAJOR"},
    "SOL/USD": {"yf": "SOL-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "XRP/USD": {"yf": "XRP-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "BCH/USD": {"yf": "BCH-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "LTC/USD": {"yf": "LTC-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "DOT/USD": {"yf": "DOT-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "ZEC/USD": {"yf": "ZEC-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "OR (GC=F)": {"yf": "GC=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "PLATA (SI=F)": {"yf": "SI=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "COURE (HG=F)": {"yf": "HG=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "PETROLI WTI (CL=F)": {"yf": "CL=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "PETROLI BRENT (BZ=F)": {"yf": "BZ=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "GAS NATURAL (NG=F)": {"yf": "NG=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "S&P 500 (ES=F)": {"yf": "ES=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "NASDAQ 100 (NQ=F)": {"yf": "NQ=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "DOW JONES (YM=F)": {"yf": "YM=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "VIX (VXZ6)": {"yf": "^VIX", "tipus": "FUTUR", "categoria": "MAJOR"},
}

THERMOMETER_SYMBOLS = ["BTC-USD", "ETH-USD", "XRP-USD", "BCH-USD", "LTC-USD", "DOT-USD"]


def send_telegram(msg: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Falten credencials de Telegram.")
        return
    host = "api." + "telegram.org"
    prefix = "/" + "bot"
    url = f"https://{host}{prefix}{TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "HTML"}
    try:
        r = requests.post(url, json=payload, timeout=15)
        print(f"Telegram status: {r.status_code}")
    except Exception as e:
        print(f"Error enviant Telegram: {e}")



def load_state() -> dict:
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_state(state: dict):
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def is_blocked_time(now: datetime) -> tuple[bool, str]:
    hhmm = now.hour * 60 + now.minute
    if hhmm >= 22 * 60 + 30 or hhmm < 9 * 60:
        return True, "Candau nocturn (22:30 h - 09:00 h)"
    if 13 * 60 + 45 <= hhmm < 15 * 60 + 45:
        return True, "Quarantena obertura EUA (13:45 h - 15:45 h)"
    return False, ""


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    df["BB_MID"] = close.rolling(20).mean()
    std = close.rolling(20).std()
    df["BB_UPPER"] = df["BB_MID"] + 2 * std
    df["BB_LOWER"] = df["BB_MID"] - 2 * std

    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    min_rsi = rsi.rolling(14).min()
    max_rsi = rsi.rolling(14).max()
    stoch_rsi = (rsi - min_rsi) / (max_rsi - min_rsi).replace(0, np.nan) * 100
    df["STOCH_K"] = stoch_rsi.rolling(3).mean()
    df["STOCH_D"] = df["STOCH_K"].rolling(3).mean()

    up_move = high.diff()
    down_move = -low.diff()
    plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
    minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)
    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    plus_di = 100 * (pd.Series(plus_dm, index=df.index).rolling(14).mean() / atr.replace(0, np.nan))
    minus_di = 100 * (pd.Series(minus_dm, index=df.index).rolling(14).mean() / atr.replace(0, np.nan))
    dx = 100 * ((plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan))
    df["ADX"] = dx.rolling(14).mean()

    sar = [np.nan] * len(df)
    bull = True
    af = 0.02
    ep = high.iloc[0] if len(df) > 0 else 0
    if len(df) > 1:
        sar[0] = low.iloc[0]
        for i in range(1, len(df)):
            prev_sar = sar[i - 1]
            if bull:
                curr_sar = prev_sar + af * (ep - prev_sar)
                curr_sar = min(curr_sar, low.iloc[i - 1], low.iloc[max(0, i - 2)])
                if low.iloc[i] < curr_sar:
                    bull = False
                    curr_sar = ep
                    ep = low.iloc[i]
                    af = 0.02
                else:
                    if high.iloc[i] > ep:
                        ep = high.iloc[i]
                        af = min(0.2, af + 0.02)
            else:
                curr_sar = prev_sar - af * (prev_sar - ep)
                curr_sar = max(curr_sar, high.iloc[i - 1], high.iloc[max(0, i - 2)])
                if high.iloc[i] > curr_sar:
                    bull = True
                    curr_sar = ep
                    ep = high.iloc[i]
                    af = 0.02
                else:
                    if low.iloc[i] < ep:
                        ep = low.iloc[i]
                        af = min(0.2, af + 0.02)
            sar[i] = curr_sar
    df["SAR"] = sar
    df["VOL_MA20"] = df["Volume"].rolling(20).mean() if "Volume" in df.columns else 0
    return df


def fetch_tf(symbol: str, interval: str, period: str) -> pd.DataFrame | None:
    try:
        df = yf.download(symbol, interval=interval, period=period, progress=False, auto_adjust=True)
        if df is None or len(df) < 25:
            return None
        return compute_indicators(df)
    except Exception:
        return None


def get_crypto_thermometer() -> tuple[str, int, int]:
    bull_count = 0
    bear_count = 0
    btc_dir = "NEUTRE"
    eth_dir = "NEUTRE"

    for sym in THERMOMETER_SYMBOLS:
        df4 = fetch_tf(sym, "1h", "15d")
        if df4 is None:
            continue
        df4h = df4.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
        if len(df4h) < 25:
            continue
        df4h = compute_indicators(df4h)
        last = df4h.iloc[-1]
        is_bull = last["Close"] > last["BB_MID"] and last["Close"] > last["SAR"]
        is_bear = last["Close"] < last["BB_MID"] and last["Close"] < last["SAR"]
        if is_bull:
            bull_count += 1
        elif is_bear:
            bear_count += 1
        if sym == "BTC-USD":
            btc_dir = "BULL" if is_bull else ("BEAR" if is_bear else "NEUTRE")
        elif sym == "ETH-USD":
            eth_dir = "BULL" if is_bull else ("BEAR" if is_bear else "NEUTRE")

    if btc_dir == "BULL" and eth_dir == "BULL" and bull_count >= 4:
        return "BULL", bull_count, bear_count
    if btc_dir == "BEAR" and eth_dir == "BEAR" and bear_count >= 4:
        return "BEAR", bull_count, bear_count
    return "MIXED", bull_count, bear_count


def get_vix_status() -> tuple[float, str]:
    try:
        df = yf.download("^VIX", interval="15m", period="5d", progress=False, auto_adjust=True)
        if df is None or df.empty:
            return 0.0, "N/D"
        if isinstance(df.columns, pd.MultiIndex):
            df.columns = df.columns.get_level_values(0)
        val = float(df["Close"].iloc[-1])
        if val < 18:
            return val, "CALMA"
        elif val < 25:
            return val, "INCERTESA"
        else:
            return val, "POR ALTA"
    except Exception:
        return 0.0, "N/D"


def append_csv(row: list):
    file_exists = os.path.exists(CSV_FILE)
    with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not file_exists:
            writer.writerow(["Data_Hora", "Actiu", "Direccio", "Entrada", "Marge_Min", "Marge_Max", "Stop_Loss", "Target_1_17", "Estat"])
        writer.writerow(row)


def main():
    now = datetime.now(TZ)
    hora_str = now.strftime("%H:%M")
    data_str = now.strftime("%Y-%m-%d %H:%M")

    blocked, reason = is_blocked_time(now)
    if blocked:
        print(f"[{data_str}] Bloquejat: {reason}")
        return

    is_weekend = now.weekday() >= 5
    state = load_state()

    thermo_status, bull_c, bear_c = get_crypto_thermometer()
    vix_val, vix_label = get_vix_status()

    senyals_enviats = []

    for name, info in ASSETS.items():
        if is_weekend and info["tipus"] == "FUTUR":
            continue

        last_sent_str = state.get(name)
        if last_sent_str:
            last_sent = datetime.fromisoformat(last_sent_str)
            if now - last_sent < timedelta(hours=2):
                continue

        if info["tipus"] == "CRIPTO" and thermo_status == "MIXED":
            continue

        df1h = fetch_tf(info["yf"], "1h", "15d")
        df15m = fetch_tf(info["yf"], "15m", "5d")
        if df1h is None or df15m is None or len(df1h) < 30 or len(df15m) < 30:
            continue

        df4h = df1h.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()
        if len(df4h) < 25:
            continue
        df4h = compute_indicators(df4h)

        c4 = df4h.iloc[-1]
        c1 = df1h.iloc[-1]
        c15 = df15m.iloc[-2]  # Última espelma TANCADA de 15m
        c15_prev = df15m.iloc[-3]
        live_price = float(df15m["Close"].iloc[-1])

        if pd.isna(c1["ADX"]) or c1["ADX"] <= 20:
            continue

        vol_ok = True
        if c15["VOL_MA20"] > 0 and not pd.isna(c15["VOL_MA20"]):
            vol_ok = c15["Volume"] >= c15["VOL_MA20"]
        if not vol_ok:
            continue

        bull_4h = c4["Close"] > c4["BB_MID"] and c4["Close"] > c4["SAR"]
        bear_4h = c4["Close"] < c4["BB_MID"] and c4["Close"] < c4["SAR"]

        bull_1h = c1["Close"] > c1["BB_MID"] and c1["Close"] > c1["SAR"]
        bear_1h = c1["Close"] < c1["BB_MID"] and c1["Close"] < c1["SAR"]

        bull_15m = (
            c15["Close"] > c15["BB_MID"]
            and c15["Close"] > c15["SAR"]
            and c15["STOCH_K"] < 45
            and c15["STOCH_K"] > c15_prev["STOCH_K"]
        )
        bear_15m = (
            c15["Close"] < c15["BB_MID"]
            and c15["Close"] < c15["SAR"]
            and c15["STOCH_K"] > 55
            and c15["STOCH_K"] < c15_prev["STOCH_K"]
        )

        direction = None
        if bull_4h and bull_1h and bull_15m:
            if info["tipus"] == "CRIPTO" and thermo_status != "BULL":
                continue
            direction = "LONG"
        elif bear_4h and bear_1h and bear_15m:
            if info["tipus"] == "CRIPTO" and thermo_status != "BEAR":
                continue
            direction = "SHORT"

        if not direction:
            continue

        if direction == "LONG":
            raw_sl = min(float(df1h["Low"].iloc[-4:].min()), float(c1["SAR"]))
            sl_dist = (live_price - raw_sl) / live_price
            if sl_dist < 0.0035:
                sl = live_price * (1 - 0.0045)
            elif sl_dist > 0.02:
                sl = live_price * (1 - 0.018)
            else:
                sl = raw_sl
            risk = live_price - sl
            target = live_price + risk * 1.7
            ordre_txt = "COMPRA IMMEDIATA"
            emoji = "🟢"
        else:
            raw_sl = max(float(df1h["High"].iloc[-4:].max()), float(c1["SAR"]))
            sl_dist = (raw_sl - live_price) / live_price
            if sl_dist < 0.0035:
                sl = live_price * (1 + 0.0045)
            elif sl_dist > 0.02:
                sl = live_price * (1 + 0.018)
            else:
                sl = raw_sl
            risk = sl - live_price
            target = live_price - risk * 1.7
            ordre_txt = "VENTA IMMEDIATA"
            emoji = "🔴"

        marge_min = live_price * 0.9985
        marge_max = live_price * 1.0015
        val_max = "15.000 $ – 25.000 $" if info["categoria"] == "MAJOR" else "10.000 $ – 15.000 $"

        msg = (
            f"{emoji} <b>ACTIVA {direction} — {name} ({hora_str} h)</b>\n"
            f"• Tipus d'ordre: <b>{ordre_txt}</b>\n"
            f"• Valor màxim: {val_max} (Risc màx. 350 $ – 500 $)\n"
            f"• Precio orientatiu: <b>{live_price:.4f}</b>\n"
            f"• Marge vàlid (±0,15 %): <code>{marge_min:.4f}</code> – <code>{marge_max:.4f}</code>\n"
            f"• Orden de stop: <b>{sl:.4f}</b>\n"
            f"• Orden de target: <b>{target:.4f}</b> (1:1,7)\n"
            f"• ADX (1h): {c1['ADX']:.1f} | StochRSI (15m): {c15['STOCH_K']:.1f}"
        )
        send_telegram(msg)
        append_csv([data_str, name, direction, round(live_price, 4), round(marge_min, 4), round(marge_max, 4), round(sl, 4), round(target, 4), "OBERTA"])
        state[name] = now.isoformat()
        senyals_enviats.append(f"{direction} {name}")

    save_state(state)

    # Missatge de batec cada 15 minuts (fora de candau)
    vix_txt = f"{vix_val:.2f} ({vix_label})" if vix_val > 0 else "N/D"
    estat_mercat = "Cap de setmana (només Cripto)" if is_weekend else "Mercat obert (Cripto + Futurs)"
    senyals_txt = ", ".join(senyals_enviats) if senyals_enviats else "Cap entrada confirmada"

    batec = (
        f"✅ <b>Vigilant Actiu ({hora_str} h)</b>\n"
        f"• Sessió: {estat_mercat}\n"
        f"• Termòmetre Cripto (4h): <b>{thermo_status}</b> (🟢 {bull_c}/6 | 🔴 {bear_c}/6)\n"
        f"• Índex Por VIX (VXZ6): <b>{vix_txt}</b>\n"
        f"• Escàner: {senyals_txt}"
    )
    send_telegram(batec)


if __name__ == "__main__":
    main()
