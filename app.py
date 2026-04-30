import streamlit as st
from raspagem_prod import rsi_same_day_dataframe  # :contentReference[oaicite:0]{index=0}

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

# loading simples (opcional, mas melhora UX)
with st.spinner("Buscando dados..."):
    df = rsi_same_day_dataframe(
        tickers=tickers,
        buy_below=40,
        sell_above=70,
    )

st.dataframe(df, use_container_width=True)
