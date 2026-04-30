import time
import streamlit as st

from raspagem_prod import rsi_same_day_signal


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

rows = []

progress = st.progress(0)
status = st.empty()

for i, ticker in enumerate(tickers, start=1):
    status.write(f"Buscando {ticker}...")

    try:
        result = rsi_same_day_signal(
            ticker=ticker,
            buy_below=40,
            sell_above=70,
            rsi_period=14,
            start="2026-01-01",
            auto_adjust=True,
        )

        rows.append(
            {
                "ticker": result["ticker"],
                "date": result["date"],
                "price_same_day": round(result["price_same_day"], 2),
                "rsi_same_day": round(result["rsi_same_day"], 2),
                "signal": result["signal"],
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

    # delay maior para evitar bloqueio
    time.sleep(1)

df = (
    __import__("pandas")
    .DataFrame(rows)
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
