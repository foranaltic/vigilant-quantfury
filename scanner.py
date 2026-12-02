"""
================================================================================
PROTOCOL MESTRE v3.5 — FONT ÚNICA DE VERITAT (foranaltic/vigilant-quantfury)
================================================================================
- Horari operatiu (CET): 09:00 - 13:45 i 15:45 - 22:30 (Candau nocturn i quarantena EUA).
- Actius vigilats (24h): Criptomonedes (BTC, ETH, SOL, XRP, BCH, LTC, DOT, ZEC, HYPE)
  i Futurs continus (Or, Plata, Coure, Petroli WTI, Brent, Gas Natural, S&P 500,
  Nasdaq 100, Dow Jones, VIX).
- Indicadors obligatoris: Bollinger (20, 2), Parabolic SAR (0.02, 0.02, 0.2),
  Stoch RSI (14, 14, 3, 3), ADX (14) > 20 en 1h i Volum 15m > Mitjana(20).
- Termòmetre Cripto (4h): BTC i ETH alineats + mínim 4/6 del bloc cripto.
- Ordres: Immediates al gir confirmat en espelma tancada de 15m (marge vàlid ±0,15 %).
- Gestió del risc: SL estructural d'1h (0,35 % - 2,0 %), Target ràtio 1:1,7,
  màxim 2 operacions obertes simultànies i cooldown de 2 hores per actiu.
================================================================================
"""

import os
import csv
from datetime import datetime, time, timedelta
import pytz
import requests
import pandas as pd
import numpy as np
import yfinance as yf

# --- CONFIGURACIÓ TELEGRAM I FITXERS ---
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", "")
TELEGRAM_CHAT_ID = os.environ.get("TELEGRAM_CHAT_ID", "7027082388")
CSV_FILE = "operacions.csv"
TZ_MADRID = pytz.timezone("Europe/Madrid")

# --- UNIVERS D'ACTIUS 24H ---
ACTIUS = {
    # Criptomonedes 24/7
    "BTC/USD": {"ticker": "BTC-USD", "tipus": "CRIPTO", "valor_max": "15.000 $ – 25.000 $"},
    "ETH/USD": {"ticker": "ETH-USD", "tipus": "CRIPTO", "valor_max": "15.000 $ – 25.000 $"},
    "SOL/USD": {"ticker": "SOL-USD", "tipus": "CRIPTO", "valor_max": "10.000 $ – 15.000 $"},
    "XRP/USD": {"ticker": "XRP-USD", "tipus": "CRIPTO", "valor_max": "10.000 $ – 15.000 $"},
    "BCH/USD": {"ticker": "BCH-USD", "tipus": "CRIPTO", "valor_max": "10.000 $ – 15.000 $"},
    "LTC/USD": {"ticker": "LTC-USD", "tipus": "CRIPTO", "valor_max": "10.000 $ – 15.000 $"},
    "DOT/USD": {"ticker": "DOT-USD", "tipus": "CRIPTO", "valor_max": "10.000 $ – 15.000 $"},
    "ZEC/USD": {"ticker": "ZEC-USD", "tipus": "CRIPTO", "valor_max": "10.000 $ – 15.000 $"},
    "HYPE/USD": {"ticker": "HYPE32196-USD", "tipus": "CRIPTO", "valor_max": "10.000 $ – 15.000 $"},
    # Futurs Continus 24h (Metalls, Energia, Índexs i Volatilitat)
    "OR (GC=F)": {"ticker": "GC=F", "tipus": "FUTUR", "valor_max": "15.000 $ – 25.000 $"},
    "PLATA (SI=F)": {"ticker": "SI=F", "tipus": "FUTUR", "valor_max": "15.000 $ – 25.000 $"},
    "COURE (HG=F)": {"ticker": "HG=F", "tipus": "FUTUR", "valor_max": "15.000 $ – 25.000 $"},
    "PETROLI WTI (CL=F)": {"ticker": "CL=F", "tipus": "FUTUR", "valor_max": "15.000 $ – 25.000 $"},
    "PETROLI BRENT (BZ=F)": {"ticker": "BZ=F", "tipus": "FUTUR", "valor_max": "15.000 $ – 25.000 $"},
    "GAS NATURAL (NG=F)": {"ticker": "NG=F", "tipus": "FUTUR", "valor_max": "10.000 $ – 15.000 $"},
    "S&P 500 (ES=F)": {"ticker": "ES=F", "tipus": "FUTUR", "valor_max": "15.000 $ – 25.000 $"},
    "NASDAQ 100 (NQ=F)": {"ticker": "NQ=F", "tipus": "FUTUR", "valor_max": "15.000 $ – 25.000 $"},
    "DOW JONES (YM=F)": {"ticker": "YM=F", "tipus": "FUTUR", "valor_max": "15.000 $ – 25.000 $"},
    "VIX (VXZ6)": {"ticker": "^VIX", "tipus": "FUTUR", "valor_max": "10.000 $ – 15.000 $"},
}

BLOC_TERMOMETRE = ["BTC-USD", "ETH-USD", "XRP-USD", "BCH-USD", "LTC-USD", "DOT-USD"]


def enviar_telegram(missatge: str):
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        print("Falten credencials de Telegram.")
        return
    url = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": missatge,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    try:
        requests.post(url, json=payload, timeout=15)
    except Exception as e:
        print(f"Error enviant Telegram: {e}")


def es_horari_operatiu(ara: datetime) -> tuple[bool, str]:
    hora_actual = ara.time()
    # Candau nocturn: 22:30 - 09:00
    if hora_actual >= time(22, 30) or hora_actual < time(9, 0):
        return False, "Candau nocturn (22:30 h – 09:00 h)"
    # Quarantena obertura EUA: 13:45 - 15:45
    if time(13, 45) <= hora_actual < time(15, 45):
        return False, "Quarantena EUA (13:45 h – 15:45 h)"
    return True, "Mercat obert (Cripto + Futurs)"


def calcular_indicadors(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    close = df["Close"]
    high = df["High"]
    low = df["Low"]

    # Bollinger Bands (20, 2)
    df["BB_MID"] = close.rolling(20).mean()
    bb_std = close.rolling(20).std()
    df["BB_UP"] = df["BB_MID"] + 2 * bb_std
    df["BB_LOW"] = df["BB_MID"] - 2 * bb_std

    # Parabolic SAR (0.02, 0.02, 0.2)
    psar = close.copy()
    bull = True
    af = 0.02
    ep = low.iloc[0]
    hp = high.iloc[0]
    lp = low.iloc[0]
    for i in range(2, len(df)):
        if bull:
            psar.iloc[i] = psar.iloc[i - 1] + af * (hp - psar.iloc[i - 1])
            psar.iloc[i] = min(psar.iloc[i], low.iloc[i - 1], low.iloc[i - 2])
            if low.iloc[i] < psar.iloc[i]:
                bull = False
                psar.iloc[i] = hp
                lp = low.iloc[i]
                af = 0.02
            else:
                if high.iloc[i] > hp:
                    hp = high.iloc[i]
                    af = min(af + 0.02, 0.2)
        else:
            psar.iloc[i] = psar.iloc[i - 1] + af * (lp - psar.iloc[i - 1])
            psar.iloc[i] = max(psar.iloc[i], high.iloc[i - 1], high.iloc[i - 2])
            if high.iloc[i] > psar.iloc[i]:
                bull = True
                psar.iloc[i] = lp
                hp = high.iloc[i]
                af = 0.02
            else:
                if low.iloc[i] < lp:
                    lp = low.iloc[i]
                    af = min(af + 0.02, 0.2)
    df["PSAR"] = psar

    # Stoch RSI (14, 14, 3, 3)
    delta = close.diff()
    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    min_rsi = rsi.rolling(14).min()
    max_rsi = rsi.rolling(14).max()
    stoch = 100 * (rsi - min_rsi) / (max_rsi - min_rsi).replace(0, np.nan)
    df["STOCH_K"] = stoch.rolling(3).mean()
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
    plus_di = 100 * pd.Series(plus_dm, index=df.index).rolling(14).mean() / atr
    minus_di = 100 * pd.Series(minus_dm, index=df.index).rolling(14).mean() / atr
    dx = 100 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
    df["ADX"] = dx.rolling(14).mean()

    # Mitjana Volum (20)
    if "Volume" in df.columns:
        df["VOL_MA20"] = df["Volume"].rolling(20).mean()
    else:
        df["VOL_MA20"] = 0.0

    return df


def descarregar_dades(ticker: str, interval: str, period: str) -> pd.DataFrame | None:
    try:
        df = yf.download(ticker, interval=interval, period=period, progress=False, auto_adjust=True)
        if df is None or len(df) < 30:
            return None
        return calcular_indicadors(df)
    except Exception:
        return None


def avaluar_termometre_cripto() -> tuple[str, str]:
    estats = {}
    for tk in BLOC_TERMOMETRE:
        df4h = descarregar_dades(tk, "4h", "30d")
        if df4h is None:
            estats[tk] = "NEUTRE"
            continue
        ult = df4h.iloc[-1]
        if ult["Close"] > ult["BB_MID"] and ult["Close"] > ult["PSAR"]:
            estats[tk] = "VERD"
        elif ult["Close"] < ult["BB_MID"] and ult["Close"] < ult["PSAR"]:
            estats[tk] = "VERMELL"
        else:
            estats[tk] = "NEUTRE"

    verds = sum(1 for v in estats.values() if v == "VERD")
    vermells = sum(1 for v in estats.values() if v == "VERMELL")
    btc = estats.get("BTC-USD", "NEUTRE")
    eth = estats.get("ETH-USD", "NEUTRE")

    if btc == "VERD" and eth == "VERD" and verds >= 4:
        return "BULL", "ALCISTA (Cripto ACTIU — només LONG)"
    if btc == "VERMELL" and eth == "VERMELL" and vermells >= 4:
        return "BEAR", "BAIXISTA (Cripto ACTIU — només SHORT)"
    if btc != eth:
        return "BLOCK", "SENSE TENDÈNCIA (Cripto BLOQUEJAT — BTC i ETH no coincideixen)"
    return "BLOCK", "SENSE TENDÈNCIA (Cripto BLOQUEJAT — mercat dividit)"


def obtenir_estat_vix() -> str:
    df_vix = descarregar_dades("^VIX", "1h", "5d")
    if df_vix is None:
        return "No disponible"
    val = float(df_vix["Close"].iloc[-1])
    if val < 18:
        nivell = "CALMA"
    elif val < 25:
        nivell = "INCERTESA"
    else:
        nivell = "POR ALTA"
    return f"{val:.2f} ({nivell})"


def gestionar_csv_auditoria(ara: datetime) -> list[dict]:
    columnes = [
        "Data_Hora", "Actiu", "Direccio", "Entrada", "Marge_Min",
        "Marge_Max", "Stop_Loss", "Target_1_17", "Estat"
    ]
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=columnes)
            writer.writeheader()
        return []

    with open(CSV_FILE, "r", newline="", encoding="utf-8") as f:
        files = list(csv.DictReader(f))

    actualitzat = False
    for fila in files:
        if fila.get("Estat") != "OBERTA":
            continue
        nom_actiu = fila["Actiu"]
        info = ACTIUS.get(nom_actiu)
        if not info:
            continue
        try:
            dt_entrada = TZ_MADRID.localize(datetime.strptime(fila["Data_Hora"], "%Y-%m-%d %H:%M"))
            sl = float(fila["Stop_Loss"])
            tg = float(fila["Target_1_17"])
            direccio = fila["Direccio"]
        except Exception:
            continue

        df15 = descarregar_dades(info["ticker"], "15m", "5d")
        if df15 is None:
            continue

        idx_madrid = df15.index.tz_convert(TZ_MADRID) if df15.index.tz is not None else df15.index.tz_localize("UTC").tz_convert(TZ_MADRID)
        df_post = df15[idx_madrid > dt_entrada]
        for _, row in df_post.iterrows():
            hi = float(row["High"])
            lo = float(row["Low"])
            if direccio == "LONG":
                if lo <= sl:
                    fila["Estat"] = "NEGATIU (-1.0R)"
                    actualitzat = True
                    break
                if hi >= tg:
                    fila["Estat"] = "POSITIU (+1.7R)"
                    actualitzat = True
                    break
            elif direccio == "SHORT":
                if hi >= sl:
                    fila["Estat"] = "NEGATIU (-1.0R)"
                    actualitzat = True
                    break
                if lo <= tg:
                    fila["Estat"] = "POSITIU (+1.7R)"
                    actualitzat = True
                    break

    if actualitzat:
        with open(CSV_FILE, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=columnes)
            writer.writeheader()
            writer.writerows(files)

    return files


def desar_nova_operacio(nova_fila: dict):
    columnes = [
        "Data_Hora", "Actiu", "Direccio", "Entrada", "Marge_Min",
        "Marge_Max", "Stop_Loss", "Target_1_17", "Estat"
    ]
    existeix = os.path.exists(CSV_FILE)
    with open(CSV_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columnes)
        if not existeix:
            writer.writeheader()
        writer.writerow(nova_fila)


def analitzar_actiu(nom: str, info: dict, estat_cripto: str) -> dict | None:
    if info["tipus"] == "CRIPTO" and estat_cripto == "BLOCK":
        return None

    df4h = descarregar_dades(info["ticker"], "4h", "30d")
    df1h = descarregar_dades(info["ticker"], "1h", "15d")
    df15m = descarregar_dades(info["ticker"], "15m", "5d")

    if df4h is None or df1h is None or df15m is None or len(df15m) < 3:
        return None

    u4 = df4h.iloc[-1]
    u1 = df1h.iloc[-1]
    # Última espelma tancada de 15m (-2) i l'anterior (-3)
    c15 = df15m.iloc[-2]
    p15 = df15m.iloc[-3]

    # Filtre 1: Força de tendència ADX > 20 en 1h
    if pd.isna(u1["ADX"]) or float(u1["ADX"]) <= 20:
        return None

    # Filtre 2: Volum en espelma tancada de 15m > mitjana(20) (si hi ha volum reportat)
    vol_actual = float(c15["Volume"]) if "Volume" in c15 and not pd.isna(c15["Volume"]) else 0.0
    vol_ma = float(c15["VOL_MA20"]) if "VOL_MA20" in c15 and not pd.isna(c15["VOL_MA20"]) else 0.0
    if vol_ma > 0 and vol_actual <= vol_ma:
        return None

    preu_actual = float(df15m["Close"].iloc[-1])
    direccio = None

    # Comprovació LONG
    cond_4h_long = u4["Close"] > u4["BB_MID"] and u4["Close"] > u4["PSAR"]
    cond_1h_long = u1["Close"] > u1["BB_MID"] and u1["Close"] > u1["PSAR"]
    gir_15m_long = (
        c15["Close"] > c15["BB_MID"]
        and c15["Close"] > c15["PSAR"]
        and (p15["Close"] <= p15["BB_MID"] or p15["Close"] <= p15["PSAR"])
        and float(c15["STOCH_K"]) < 40
    )
    if cond_4h_long and cond_1h_long and gir_15m_long:
        if info["tipus"] == "FUTUR" or estat_cripto == "BULL":
            direccio = "LONG"

    # Comprovació SHORT
    cond_4h_short = u4["Close"] < u4["BB_MID"] and u4["Close"] < u4["PSAR"]
    cond_1h_short = u1["Close"] < u1["BB_MID"] and u1["Close"] < u1["PSAR"]
    gir_15m_short = (
        c15["Close"] < c15["BB_MID"]
        and c15["Close"] < c15["PSAR"]
        and (p15["Close"] >= p15["BB_MID"] or p15["Close"] >= p15["PSAR"])
        and float(c15["STOCH_K"]) > 60
    )
    if cond_4h_short and cond_1h_short and gir_15m_short:
        if info["tipus"] == "FUTUR" or estat_cripto == "BEAR":
            direccio = "SHORT"

    if not direccio:
        return None

    # Càlcul SL estructural d'1h (acotat entre 0,35 % i 2,0 %) i Target 1:1,7
    if direccio == "LONG":
        sl_estructural = float(df1h["Low"].iloc[-6:].min())
        dist = preu_actual - sl_estructural
        dist_min = preu_actual * 0.0035
        dist_max = preu_actual * 0.0200
        dist = max(dist_min, min(dist, dist_max))
        sl = preu_actual - dist
        target = preu_actual + (dist * 1.7)
    else:
        sl_estructural = float(df1h["High"].iloc[-6:].max())
        dist = sl_estructural - preu_actual
        dist_min = preu_actual * 0.0035
        dist_max = preu_actual * 0.0200
        dist = max(dist_min, min(dist, dist_max))
        sl = preu_actual + dist
        target = preu_actual - (dist * 1.7)

    marge_min = preu_actual * 0.9985
    marge_max = preu_actual * 1.0015
    decimals = 4 if preu_actual < 10 else 2

    return {
        "actiu": nom,
        "direccio": direccio,
        "valor_max": info["valor_max"],
        "entrada": round(preu_actual, decimals),
        "marge_min": round(marge_min, decimals),
        "marge_max": round(marge_max, decimals),
        "sl": round(sl, decimals),
        "target": round(target, decimals),
    }


def main():
    ara = datetime.now(TZ_MADRID)
    hora_str = ara.strftime("%H:%M")

    # 1. Actualitzar auditoria de operacions.csv sempre
    historial = gestionar_csv_auditoria(ara)

    # 2. Comprovar horari operatiu
    obert, desc_sessio = es_horari_operatiu(ara)
    if not obert:
        print(f"[{hora_str}] Fora d'horari operatiu: {desc_sessio}")
        return

    # 3. Termòmetre Cripto i VIX
    estat_cripto, text_cripto = avaluar_termometre_cripto()
    text_vix = obtenir_estat_vix()

    # 4. Control d'operacions obertes i cooldown de 2h
    obertes = [f for f in historial if f.get("Estat") == "OBERTA"]
    actius_oberts = {f["Actiu"] for f in obertes}

    senyals_nous = []
    if len(obertes) < 2:
        for nom, info in ACTIUS.items():
            if len(obertes) + len(senyals_nous) >= 2:
                break
            if nom in actius_oberts:
                continue

            # Cooldown de 2 hores per actiu
            en_cooldown = False
            for f in historial:
                if f.get("Actiu") == nom:
                    try:
                        dt_prev = TZ_MADRID.localize(datetime.strptime(f["Data_Hora"], "%Y-%m-%d %H:%M"))
                        if ara - dt_prev < timedelta(hours=2):
                            en_cooldown = True
                            break
                    except Exception:
                        pass
            if en_cooldown:
                continue

            res = analitzar_actiu(nom, info, estat_cripto)
            if res:
                senyals_nous.append(res)
                desar_nova_operacio({
                    "Data_Hora": ara.strftime("%Y-%m-%d %H:%M"),
                    "Actiu": res["actiu"],
                    "Direccio": res["direccio"],
                    "Entrada": res["entrada"],
                    "Marge_Min": res["marge_min"],
                    "Marge_Max": res["marge_max"],
                    "Stop_Loss": res["sl"],
                    "Target_1_17": res["target"],
                    "Estat": "OBERTA",
                })

    # 5. Enviar missatges a Telegram
    if senyals_nous:
        for s in senyals_nous:
            icona = "🟢" if s["direccio"] == "LONG" else "🔴"
            tipus_ordre = "COMPRA IMMEDIATA (Mercat)" if s["direccio"] == "LONG" else "VENTA IMMEDIATA (Mercat)"
            msg_senyal = (
                f"{icona} <b>ACTIVA {s['direccio']} — {s['actiu']} ({hora_str} h)</b>\n"
                f"• <b>Tipus d'ordre:</b> {tipus_ordre}\n"
                f"• <b>Valor màxim:</b> {s['valor_max']} (Risc màx. 350 $ – 500 $)\n"
                f"• <b>Precio orientatiu:</b> {s['entrada']}\n"
                f"• <b>Marge vàlid (±0,15 %):</b> {s['marge_min']} – {s['marge_max']}\n"
                f"• <b>Orden de stop:</b> {s['sl']}\n"
                f"• <b>Orden de target:</b> {s['target']} (1:1,7)\n"
                f"⚠️ <i>Valida l'espelma d'1m abans d'entrar.</i>"
            )
            enviar_telegram(msg_senyal)
    else:
        msg_batec = (
            f"✅ <b>Vigilant Actiu ({hora_str} h)</b>\n"
            f"• <b>Sessió:</b> {desc_sessio}\n"
            f"• <b>Termòmetre Cripto (4h):</b> {text_cripto}\n"
            f"• <b>Índex Por VIX (VXZ6):</b> {text_vix}\n"
            f"• <b>Operacions obertes:</b> {len(obertes)}/2\n"
            f"• <b>Escàner:</b> Cap entrada confirmada"
        )
        enviar_telegram(msg_batec)


if __name__ == "__main__":
    main()
