import streamlit as st
from data_loader import load_data, findbest, calc_cashflow, get_mortgage_rates, calc_net_yield, visualize_sweet_spot, visualize_cash_on_cash, visualize_top20


st.title("U.S. Real Estate Investment Analyzer")

@st.cache_data
def get_data():
    return load_data()

data = get_data()

@st.cache_data
def get_mortgage_rate():
    return get_mortgage_rates()

mortgage_rate = get_mortgage_rate()


down_pct = st.sidebar.slider("Down Payment %", 0.0, 100.0, 20.0)
down_pct = down_pct / 100

mort_rate = st.sidebar.slider("Mortgage Rate %", 0.0, 10.0, mortgage_rate * 100)
mort_rate = mort_rate / 100

@st.cache_data
def get_metrics(data):
    metrics = calc_cashflow(data)
    return metrics



metrics = get_metrics(data)
metrics = calc_net_yield(metrics, down_pct=down_pct, rate=mort_rate)

sweet_spot = findbest(metrics)
sweet_spot = findbest(metrics).drop_duplicates(subset='RegionName')

st.dataframe(metrics.head(10))

sweet_spot_fig = visualize_sweet_spot(metrics, sweet_spot)
cash_on_cash_fig = visualize_cash_on_cash(metrics, sweet_spot)
top20_fig = visualize_top20(metrics,sweet_spot)
st.subheader("Market Analysis Charts")
st.pyplot(top20_fig, width='stretch')
st.pyplot(sweet_spot_fig, width='stretch')
st.pyplot(cash_on_cash_fig, width='stretch')

#streamlit run src/app.py

#