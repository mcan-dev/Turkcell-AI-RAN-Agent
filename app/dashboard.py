import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from airan_agent.decision_engine import EVENTS, decide  # noqa: E402
from airan_agent.llm_agent import create_gemini_model, run_agent  # noqa: E402
from airan_agent.lstm_input import load_forecast  # noqa: E402

SAMPLE_FORECAST = ROOT / "data" / "sample_lstm_output.json"

st.set_page_config(page_title="AI-RAN Karar Ajanı", layout="wide")
st.title("⚡ AI-RAN Enerji Yönetim Ajanı")
st.caption("LSTM trafik tahmini + şebeke olayı → baz istasyonu çalışma modu")

forecast = load_forecast(SAMPLE_FORECAST)

with st.sidebar:
    st.header("📡 Girdiler")
    st.metric("LSTM trafik tahmini", f"%{forecast.load_percent}")
    st.write("Derin uyku önerisi:", "Evet" if forecast.recommend_deep_sleep else "Hayır")
    event = st.selectbox("Şebeke olayı", EVENTS)
    hour = st.text_input("Saat", "03:30")
    source = st.radio("Karar kaynağı", ["Kural tabanlı motor", "Gemini (API anahtarı gerekir)"])
    run = st.button("Kararı hesapla", type="primary")

if run:
    if source.startswith("Gemini"):
        try:
            decision = run_agent(create_gemini_model(), forecast, event, hour)
        except RuntimeError as exc:
            st.error(str(exc))
            st.stop()
    else:
        decision = decide(forecast.load_percent, forecast.recommend_deep_sleep, event)

    col1, col2 = st.columns(2)
    with col1:
        st.subheader(f"Karar: {decision.mode.value}")
        st.write(decision.reason)
        st.metric("Güven skoru", decision.confidence)
        st.caption(f"Kaynak: {decision.source}")
    with col2:
        st.subheader("Aksiyon (JSON)")
        st.json(decision.to_dict())
else:
    st.info("👈 Girdileri seçip kararı hesapla.")
