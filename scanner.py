#!/usr/bin/env python3
"""
================================================================================
PROTOCOL MESTRE v3.3 — FONT ÚNICA DE VERITAT (foranalticforanaltic/vigilant-quantfury)
================================================================================
- ACTIUS VIGILATS (24/7 Cripto + Futurs continus 23/5 CME/ICE/CBOE):
  * Cripto 24/7: BTC/USD, ETH/USD, SOL/USD, XRP/USD, BCH/USD, LTC/USD, DOT/USD, ZEC/USD, HYPE/USD
  * Metalls (23/5): Or (GC=F), Plata (SI=F), Coure (HG=F)
  * Energia (23/5): Petroli WTI (CL=F), Petroli Brent (BZ=F), Gas Natural (NG=F)
  * Índexs i Volatilitat (23/5): S&P 500 (ES=F), Nasdaq 100 (NQ=F), Dow Jones (YM=F), VIX (VXZ6 / ^VIX)
- HORARIS BLINDATS (Hora d'Espanya - Europe/Madrid):
  * Candau nocturn i pausa CME: 22:30 h - 09:00 h (no dispara senyals; avisa per tancar futurs abans pausa)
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
- AUDITORIA SILENCIOSA: Desa cada senyal immediat a operacions.csv i en verifica el resultat.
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
    # Criptomonedes 24/7
    "BTC/USD": {"yf": "BTC-USD", "tipus": "CRIPTO", "categoria": "MAJOR"},
    "ETH/USD": {"yf": "ETH-USD", "tipus": "CRIPTO", "categoria": "MAJOR"},
    "SOL/USD": {"yf": "SOL-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "XRP/USD": {"yf": "XRP-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "BCH/USD": {"yf": "BCH-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "LTC/USD": {"yf": "LTC-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "DOT/USD": {"yf": "DOT-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    "ZEC/USD": {"yf": "ZEC-USD", "tipus": "CRIPTO", "categoria": "ALT"},
    # Metalls 23/5
    "OR (GC=F)": {"yf": "GC=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "PLATA (SI=F)": {"yf": "SI=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "COURE (HG=F)": {"yf": "HG=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    # Energia 23/5
    "PETROLI WTI (CL=F)": {"yf": "CL=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "PETROLI BRENT (BZ=F)": {"yf": "BZ=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    "GAS NATURAL (NG=F)": {"yf": "NG=F", "tipus": "FUTUR", "categoria": "MAJOR"},
    # Índexs i Volatilitat 23/5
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
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": msg, "parse_mode": "HTML"}
    try:
        requests.post(url, json=payload, timeout=15)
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

    # Bollinger Bands (20, 2)
    df["BB_MID"] = close.rolling(20).mean()
    std = close.rolling(20).std()
    df["BB_UPPER"] = df["BB_MID"] + 2 * std
    df["BB_LOWER"] = df["BB_MID"] - 2 * std

    # Stoch RSI (14, 14, 3, 3)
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

    # ADX (14)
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

    # Parabolic SAR (0.02, 0.02, 0.2)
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
        df = yf.download(symbol, interval=interval, period=period, progress=False, auto_adjust=False)
        if df is None or df.empty or len(df) < 30:
            return None
        return compute_indicators(df)
    except Exception:
        return None


def get_crypto_thermometer() -> tuple[str, int, int]:
    bulls = 0
    bears = 0
    btc_dir = 0
    eth_dir = 0
    for sym in THERMOMETER_SYMBOLS:
        df4h = fetch_tf(sym, "1h", "30d")
        if df4h is None:
            continue
        df4h_res = df4h.resample("4h").agg({
            "Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"
        }).dropna()
        if len(df4h_res) < 25:
            continue
        df4h_ind = compute_indicators(df4h_res)
        last = df4h_ind.iloc[-1]
        is_bull = last["Close"] > last["BB_MID"] and last["Close"] > last["SAR"]
        is_bear = last["Close"] < last["BB_MID"] and last["Close"] < last["SAR"]
        if is_bull:
            bulls += 1
            if sym == "BTC-USD":
                btc_dir = 1
            elif sym == "ETH-USD":
                eth_dir = 1
        elif is_bear:
            bears += 1
            if sym == "BTC-USD":
                btc_dir = -1
            elif sym == "ETH-USD":
                eth_dir = -1

    if btc_dir == 1 and eth_dir == 1 and bulls >= 4:
        return "LONG", bulls, bears
    if btc_dir == -1 and eth_dir == -1 and bears >= 4:
        return "SHORT", bulls, bears
    return "MIXED", bulls, bears


def get_vix_status() -> tuple[float, str]:
    try:
        df = yf.download("^VIX", interval="15m", period="5d", progress=False, auto_adjust=False)
        if df is not None and not df.empty:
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
        pass
    return 0.0, "N/D"


def log_signal_csv(now: datetime, asset: str, direction: str, entry: float, sl: float, tp: float):
    exists = os.path.exists(CSV_FILE)
    with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if not exists:
            writer.writerow([
                "Data_Hora", "Actiu", "Direccio", "Tipus_Ordre",
                "Preu_Entrada", "Marge_Min", "Marge_Max",
                "Stop_Loss", "Target_1_17", "Estat_Auditoria", "Resultat_R"
            ])
        m_min = round(entry * 0.9985, 4)
        m_max = round(entry * 1.0015, 4)
        writer.writerow([
            now.strftime("%Y-%m-%d %H:%M"), asset, direction, "IMMEDIATA",
            round(entry, 4), m_min, m_max, round(sl, 4), round(tp, 4),
            "OBERTA", "0.0"
        ])


def update_csv_audits():
    if not os.path.exists(CSV_FILE):
        return
    rows = []
    changed = False
    with open(CSV_FILE, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fieldnames = reader.fieldnames
        for row in reader:
            if row["Estat_Auditoria"] == "OBERTA":
                asset_name = row["Actiu"]
                yf_sym = ASSETS.get(asset_name, {}).get("yf")
                if yf_sym:
                    try:
                        df = yf.download(yf_sym, interval="15m", period="5d", progress=False, auto_adjust=False)
                        if df is not None and not df.empty:
                            if isinstance(df.columns, pd.MultiIndex):
                                df.columns = df.columns.get_level_values(0)
                            dt_entry = datetime.strptime(row["Data_Hora"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
                            df.index = df.index.tz_convert(TZ) if df.index.tzinfo else df.index.tz_localize("UTC").tz_convert(TZ)
                            sub = df[df.index >= dt_entry]
                            sl = float(row["Stop_Loss"])
                            tp = float(row["Target_1_17"])
                            for _, candle in sub.iterrows():
                                if row["Direccio"] == "LONG":
                                    if candle["Low"] <= sl:
                                        row["Estat_Auditoria"] = "NEGATIU (SL)"
                                        row["Resultat_R"] = "-1.0"
                                        changed = True
                                        break
                                    if candle["High"] >= tp:
                                        row["Estat_Auditoria"] = "POSITIU (TP)"
                                        row["Resultat_R"] = "+1.7"
                                        changed = True
                                        break
                                else:
                                    if candle["High"] >= sl:
                                        row["Estat_Auditoria"] = "NEGATIU (SL)"
                                        row["Resultat_R"] = "-1.0"
                                        changed = True
                                        break
                                    if candle["Low"] <= tp:
                                        row["Estat_Auditoria"] = "POSITIU (TP)"
                                        row["Resultat_R"] = "+1.7"
                                        changed = True
                                        break
                    except Exception:
                        pass
            rows.append(row)

    if changed and fieldnames:
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)


def main():
    now = datetime.now(TZ)
    update_csv_audits()

    blocked, reason = is_blocked_time(now)
    if blocked:
        print(f"[{now.strftime('%H:%M')}] Bloquejat: {reason}")
        return

    is_weekend = now.weekday() >= 5
    state = load_state()
    thermo_dir, bulls, bears = get_crypto_thermometer()
    vix_val, vix_label = get_vix_status()

    signals_sent = 0

    for name, info in ASSETS.items():
        if is_weekend and info["tipus"] != "CRIPTO":
            continue

        # Cooldown 2 hores per actiu
        last_alert_str = state.get(name)
        if last_alert_str:
            last_dt = datetime.fromisoformat(last_alert_str)
            if now - last_dt < timedelta(hours=2):
                continue

        if info["tipus"] == "CRIPTO" and thermo_dir == "MIXED":
            continue

        df1h = fetch_tf(info["yf"], "1h", "15d")
        df15m = fetch_tf(info["yf"], "15m", "5d")
        if df1h is None or df15m is None or len(df15m) < 3:
            continue

        # Filtre ADX > 20 en 1h
        last_1h = df1h.iloc[-1]
        if pd.isna(last_1h["ADX"]) or last_1h["ADX"] <= 20:
            continue

        # Avaluem l'última espelma TANCADA de 15m (iloc[-2]) i el preu actual (iloc[-1])
        closed_15m = df15m.iloc[-2]
        prev_15m = df15m.iloc[-3]
        live_price = float(df15m["Close"].iloc[-1])

        # Filtre de volum (si l'actiu reporta volum)
        if closed_15m["Volume"] > 0 and closed_15m["VOL_MA20"] > 0:
            if closed_15m["Volume"] < closed_15m["VOL_MA20"]:
                continue

        direction = None
        # LONG immediat: 1h alcista + 15m tancada gira sobre BB_MID i SAR + Stoch < 40
        if (
            last_1h["Close"] > last_1h["BB_MID"]
            and last_1h["Close"] > last_1h["SAR"]
            and closed_15m["Close"] > closed_15m["BB_MID"]
            and closed_15m["Close"] > closed_15m["SAR"]
            and (prev_15m["Close"] <= prev_15m["BB_MID"] or prev_15m["Close"] <= prev_15m["SAR"])
            and closed_15m["STOCH_K"] < 40
        ):
            if info["tipus"] != "CRIPTO" or thermo_dir == "LONG":
                direction = "LONG"

        # SHORT immediat: 1h baixista + 15m tancada gira sota BB_MID i SAR + Stoch > 60
        elif (
            last_1h["Close"] < last_1h["BB_MID"]
            and last_1h["Close"] < last_1h["SAR"]
            and closed_15m["Close"] < closed_15m["BB_MID"]
            and closed_15m["Close"] < closed_15m["SAR"]
            and (prev_15m["Close"] >= prev_15m["BB_MID"] or prev_15m["Close"] >= prev_15m["SAR"])
            and closed_15m["STOCH_K"] > 60
        ):
            if info["tipus"] != "CRIPTO" or thermo_dir == "SHORT":
                direction = "SHORT"

        if not direction:
            continue

        # Comprovem que el preu actual no s'ha escapat més del 0,15 % del tancament de 15m
        ref_entry = float(closed_15m["Close"])
        if abs(live_price - ref_entry) / ref_entry > 0.0015:
            continue

        # Càlcul SL estructural d'1h (acotat entre 0,35 % i 2,0 %)
        if direction == "LONG":
            raw_sl = float(df1h["Low"].tail(4).min())
            sl_dist = max(0.0035, min(0.02, (live_price - raw_sl) / live_price))
            sl = live_price * (1 - sl_dist)
            tp = live_price * (1 + sl_dist * 1.7)
            icon = "🟢"
            ordre_txt = "COMPRA IMMEDIATA (Mercat)"
        else:
            raw_sl = float(df1h["High"].tail(4).max())
            sl_dist = max(0.0035, min(0.02, (raw_sl - live_price) / live_price))
            sl = live_price * (1 + sl_dist)
            tp = live_price * (1 - sl_dist * 1.7)
            icon = "🔴"
            ordre_txt = "VENTA IMMEDIATA (Mercat)"

        m_min = live_price * 0.9985
        m_max = live_price * 1.0015
        val_max = "15.000 $ – 25.000 $" if info["categoria"] == "MAJOR" else "10.000 $ – 15.000 $"

        msg = (
            f"{icon} <b>ACTIVA {direction} — {name} ({now.strftime('%H:%M')} h)</b>\n"
            f"• Tipus d'ordre: <b>{ordre_txt}</b>\n"
            f"• Valor màxim: {val_max} (Risc màx. 350 $ – 500 $)\n"
            f"• Precio orientatiu: <b>{live_price:.4f}</b>\n"
            f"• Marge vàlid (±0,15 %): <b>{m_min:.4f} – {m_max:.4f}</b>\n"
            f"• Orden de stop: <b>{sl:.4f}</b> ({sl_dist*100:.2f} %)\n"
            f"• Orden de target: <b>{tp:.4f}</b> (1:1,7)\n"
            f"• Filtres: ADX 1h={last_1h['ADX']:.1f} | VIX={vix_val:.1f} ({vix_label})\n"
            f"⚠️ <i>Valida captura d'1m abans de prémer el botó a Quantfury.</i>"
        )
        send_telegram(msg)
        log_signal_csv(now, name, direction, live_price, sl, tp)
        state[name] = now.isoformat()
        signals_sent += 1

    save_state(state)

    # Batec cada hora en punt (minut < 15) si no hi ha hagut alertes
    if signals_sent == 0 and now.minute < 15:
        batec = (
            f"✅ <b>Vigilant Actiu ({now.strftime('%H:%M')} h)</b>\n"
            f"• Termòmetre Cripto (4h): <b>{thermo_dir}</b> ({bulls}🟢 / {bears}🔴)\n"
            f"• VIX Incertesa: <b>{vix_val:.2f} ({vix_label})</b>\n"
            f"• Actius 24h/23h supervisats: <b>{len(ASSETS)}</b> (sense entrada immediata ara)."
        )
        send_telegram(batec)


if __name__ == "__main__":
    main()
