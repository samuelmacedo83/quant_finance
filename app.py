import time
import pandas as pd
import streamlit as st
import yfinance as yf

from raspagem_prod import download_close_history, append_today_price, compute_rsi


st.set_page_config(page_title="RSI", layout="wide")

st.title("📊 Tabela RSI")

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


def get_current_price_yahoo(ticker: str) -> float:
    stock = yf.Ticker(ticker)
    info = stock.fast_info

    price = info.get("last_price") or info.get("lastPrice")

    if price is None:
        hist = stock.history(period="1d")
        if hist.empty:
            raise ValueError(f"Não consegui obter preço atual para {ticker}")
        price = hist["Close"].iloc[-1]

    return float(price)


rows = []

progress = st.progress(0)
status = st.empty()

for i, ticker in enumerate(tickers, start=1):
    status.write(f"Buscando {ticker}...")

    try:
        df_price = download_close_history(
            ticker=ticker,
            start="2026-01-01",
            auto_adjust=True,
        )

        current_price = get_current_price_yahoo(ticker)

        df_price = append_today_price(
            df=df_price,
            today_price=current_price,
        )

        df_price["RSI"] = compute_rsi(df_price["Close"], period=14)

        last_idx = df_price.index[-1]
        last_price = float(df_price.loc[last_idx, "Close"])
        last_rsi = float(df_price.loc[last_idx, "RSI"])

        if last_rsi < 40:
            signal = "BUY"
        elif last_rsi > 70:
            signal = "SELL"
        else:
            signal = "HOLD"

        rows.append(
            {
                "ticker": ticker,
                "date": str(last_idx.date()),
                "price_same_day": round(last_price, 2),
                "rsi_same_day": round(last_rsi, 2),
                "signal": signal,
                "error_reason": None,
            }
        )

    except Exception as e:
        rows.append(
            {
                "ticker": ticker,
                "date": None,
                "price_same_day": None,
                "rsi_same_day": None,
                "signal": "ERROR",
                "error_reason": str(e),
            }
        )

    progress.progress(i / len(tickers))

    time.sleep(3)


df = (
    pd.DataFrame(rows)
    .assign(
        signal_order=lambda x: x["signal"]
        .map({"BUY": 0, "HOLD": 1, "SELL": 2, "ERROR": 3})
        .fillna(9)
        .astype(int)
    )
    .sort_values(["signal_order", "rsi_same_day"], na_position="last")
    .drop(columns="signal_order")
    .reset_index(drop=True)
)

status.write("Concluído ✅")

st.dataframe(df, width="stretch")
