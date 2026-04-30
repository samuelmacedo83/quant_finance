from __future__ import annotations

import requests
import numpy as np
import pandas as pd
import yfinance as yf
from bs4 import BeautifulSoup


# =========================
# RSI (Wilder)
# =========================
def compute_rsi(close: pd.Series, period: int = 14) -> pd.Series:
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)

    avg_gain = gain.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()
    avg_loss = loss.ewm(alpha=1 / period, adjust=False, min_periods=period).mean()

    rs = avg_gain / avg_loss.replace(0, np.nan)
    rsi = 100 - (100 / (1 + rs))
    return rsi.fillna(50.0)


# =========================
# StatusInvest – preço atual (ações + FIIs)
# =========================
def _ticker_to_statusinvest_slug(ticker: str) -> str:
    # "BBAS3.SA" -> "bbas3" | "HGLG11.SA" -> "hglg11"
    return ticker.replace(".SA", "").replace(".sa", "").lower()


def get_statusinvest_last_price_brl(ticker: str) -> float:
    """
    Tenta raspar o preço atual do StatusInvest.
    - Primeiro tenta /acoes/{slug}
    - Se falhar, tenta /fundos-imobiliarios/{slug}
    """
    slug = _ticker_to_statusinvest_slug(ticker)

    candidates = [
        f"https://statusinvest.com.br/acoes/{slug}",
        f"https://statusinvest.com.br/fundos-imobiliarios/{slug}",
    ]

    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        )
    }

    last_error: Exception | None = None

    for url in candidates:
        try:
            r = requests.get(url, headers=headers, timeout=15)
            r.raise_for_status()

            soup = BeautifulSoup(r.text, "html.parser")

            box = soup.find("div", attrs={"title": "Valor atual do ativo"})
            if box is None:
                raise RuntimeError("bloco 'Valor atual do ativo' não encontrado")

            value_tag = box.find("strong", class_="value")
            if value_tag is None:
                raise RuntimeError("tag strong.value não encontrada")

            raw = value_tag.get_text(strip=True)
            return float(raw.replace(".", "").replace(",", "."))

        except Exception as e:
            last_error = e
            continue

    raise RuntimeError(f"StatusInvest: não consegui obter preço para {ticker}. Último erro: {last_error}")


# =========================
# Yahoo – histórico (Close)
# =========================
def download_close_history(
    ticker: str,
    start: str = "2015-01-01",
    end: str | None = None,
    auto_adjust: bool = True,
) -> pd.DataFrame:
    df = yf.download(
        ticker,
        start=start,
        end=end,
        auto_adjust=auto_adjust,
        progress=False,
        threads=True,
    )

    if df.empty:
        raise ValueError(f"No price data returned for {ticker}")

    # yfinance às vezes retorna colunas multi-index
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] for c in df.columns]

    df = df.rename(columns=str.title)

    if "Close" not in df.columns:
        raise ValueError("yfinance retornou DF sem coluna Close")

    df = df[["Close"]].copy()
    df.index = pd.to_datetime(df.index).tz_localize(None)
    return df


def append_today_price(df: pd.DataFrame, today_price: float) -> pd.DataFrame:
    df2 = df.copy()
    today = pd.Timestamp.today().normalize()

    # sobrescreve se já existir linha “hoje”
    if (df2.index.normalize() == today).any():
        idx = df2.index[df2.index.normalize() == today].max()
        df2.loc[idx, "Close"] = float(today_price)
    else:
        df2.loc[today, "Close"] = float(today_price)
        df2 = df2.sort_index()

    return df2


# =========================
# PROD: RSI same_day + sinal (1 ticker)
# =========================
def rsi_same_day_signal(
    ticker: str,
    buy_below: float,
    sell_above: float,
    rsi_period: int = 14,
    start: str = "2015-01-01",
    auto_adjust: bool = True,
) -> dict:
    # 1) histórico Yahoo
    df = download_close_history(ticker, start=start, auto_adjust=auto_adjust)

    # 2) preço atual (StatusInvest)
    today_price = get_statusinvest_last_price_brl(ticker)

    # 3) cola hoje na série
    df = append_today_price(df, today_price=today_price)

    # 4) RSI same_day
    df["RSI"] = compute_rsi(df["Close"], period=rsi_period)

    last_idx = df.index[-1]
    last_price = float(df.loc[last_idx, "Close"])
    last_rsi = float(df.loc[last_idx, "RSI"])

    # 5) sinal
    if last_rsi < float(buy_below):
        signal = "BUY"
    elif last_rsi > float(sell_above):
        signal = "SELL"
    else:
        signal = "HOLD"

    return {
        "ticker": ticker,
        "date": str(last_idx.date()),
        "price_same_day": last_price,
        "rsi_same_day": last_rsi,
        "buy_below": float(buy_below),
        "sell_above": float(sell_above),
        "signal": signal,
    }


# =========================
# PROD: lista de tickers -> DataFrame
# =========================
def rsi_same_day_dataframe(
    tickers: list[str],
    buy_below: float,
    sell_above: float,
    rsi_period: int = 14,
    start: str = "2015-01-01",
    auto_adjust: bool = True,
    include_error_reason: bool = True,
) -> pd.DataFrame:
    rows: list[dict] = []

    for ticker in tickers:
        try:
            result = rsi_same_day_signal(
                ticker=ticker,
                buy_below=buy_below,
                sell_above=sell_above,
                rsi_period=rsi_period,
                start=start,
                auto_adjust=auto_adjust,
            )

            row = {
                "ticker": result["ticker"],
                "date": result["date"],
                "price_same_day": round(result["price_same_day"], 2),
                "rsi_same_day": round(result["rsi_same_day"], 2),  # <- 2 casas
                "signal": result["signal"],
            }
            if include_error_reason:
                row["error_reason"] = None

            rows.append(row)

        except Exception as e:
            row = {
                "ticker": ticker,
                "date": None,
                "price_same_day": np.nan,
                "rsi_same_day": np.nan,
                "signal": "ERROR",
            }
            if include_error_reason:
                row["error_reason"] = str(e)

            rows.append(row)

    df = pd.DataFrame(rows)

    # Ordena: BUY primeiro, depois HOLD, depois SELL, depois ERROR
    signal_order = {"BUY": 0, "HOLD": 1, "SELL": 2, "ERROR": 3}
    df["signal_order"] = df["signal"].map(signal_order).fillna(9).astype(int)

    df = df.sort_values(["signal_order", "rsi_same_day"], na_position="last")
    df = df.drop(columns="signal_order").reset_index(drop=True)

    return df


# =========================
# Exemplo rápido
# =========================
if __name__ == "__main__":
    tickers = [
        "ABCB4.SA",
        "ITUB4.SA",
        "TAEE4.SA",
        "GARE11.SA",
        "BBAS3.SA",
        "LVBI11.SA",
        "CPFE3.SA",
        "BBSE3.SA",
        "BRCO11.SA",
        "BTLG11.SA",
        "CMIG4.SA",
        "CPLE3.SA",
        "EGIE3.SA",
        "PMLL11.SA",
        "RADL3.SA",
        "FIIB11.SA",
        "HGLG11.SA",
        "VISC11.SA",
        "SAPR11.SA",
    ]


    df = rsi_same_day_dataframe(
        tickers=tickers,
        buy_below=40,
        sell_above=70,
        rsi_period=14,
        start="2024-01-01",
        auto_adjust=True,
        include_error_reason=True,
    )

    print(df)
