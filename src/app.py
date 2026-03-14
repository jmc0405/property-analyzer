import streamlit as st
from data_loader import load_data, findbest, calc_cashflow, get_mortgage_rates, calc_net_yield, visualize


st.title("U.S. Real Estate Investment Analyzer")

data = load_data()
mortgage_rate = get_mortgage_rates()
metrics = calc_cashflow(data)
metrics = calc_net_yield(metrics, rate=mortgage_rate)

sweet_spot = findbest(metrics)
sweet_spot = findbest(metrics).drop_duplicates(subset='RegionName')

st.dataframe(metrics.head(10))