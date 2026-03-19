import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import os
import requests
import io
from fredapi import Fred
from dotenv import load_dotenv
from pathlib import Path

pd.options.display.float_format = '{:,.0f}'.format
pd.set_option('display.max_columns', None)

def load_data():
    zhvi_url = "https://files.zillowstatic.com/research/public_csvs/zhvi/City_zhvi_uc_sfrcondo_tier_0.33_0.67_sm_sa_month.csv"
    zori_url = "https://files.zillowstatic.com/research/public_csvs/zori/City_zori_uc_sfrcondomfr_sm_sa_month.csv"

    home_data = pd.read_csv(io.StringIO(requests.get(zhvi_url).content.decode('utf-8')))
    rent_data = pd.read_csv(io.StringIO(requests.get(zori_url).content.decode('utf-8')))


    home_id_col = ["RegionID", "SizeRank", "RegionName", "RegionType", "StateName", "State", "Metro", "CountyName"]
    home_date = [col for col in home_data.columns if col not in home_id_col]
    home_values = home_data.melt(id_vars=home_id_col, value_vars=home_date, var_name='Date', value_name='HomeValue')

    rent_id_col = ["RegionID", "SizeRank", "RegionName", "RegionType", "StateName", "State", "Metro", "CountyName"]
    rent_date = [col for col in rent_data.columns if col not in rent_id_col]
    rent_values = rent_data.melt(id_vars=rent_id_col, value_vars=rent_date, var_name='Date', value_name='MonthlyRent')

    merged = home_values.merge(rent_values[['RegionID', 'Date', 'MonthlyRent']], on=['RegionID', 'Date'], how='inner')
    merged['Date'] = pd.to_datetime(merged['Date'])
    merged = merged.dropna(subset=['HomeValue', 'MonthlyRent'])

    return merged


def calc_cashflow(df):
    latest = df.sort_values('Date').groupby('RegionName').tail(1).copy()
    latest["AnnualRent"] = latest["MonthlyRent"] * 12
    latest['PriceToRent'] = latest['HomeValue'] / latest['AnnualRent']
    latest['RentToPriceRatio'] = latest['AnnualRent'] / latest['HomeValue'] * 100

    last_year_data = df[df['Date'] == df['Date'].max() - pd.DateOffset(years=1)]

    price_change = latest[['RegionName', 'HomeValue']].merge(
        last_year_data[['RegionName', 'HomeValue']], on='RegionName', suffixes=('_current', '_1yr_ago')
    )
    price_change['PriceAppreciation_1yr'] = (
        (price_change['HomeValue_current'] - price_change['HomeValue_1yr_ago']) / price_change['HomeValue_1yr_ago'] * 100
    )

    rent_change = latest[['RegionName', 'MonthlyRent']].merge(
        last_year_data[['RegionName', 'MonthlyRent']], on='RegionName', suffixes=('_current', '_1yr_ago')
    )
    rent_change['RentGrowth_1yr'] = (
        (rent_change['MonthlyRent_current'] - rent_change['MonthlyRent_1yr_ago']) / rent_change['MonthlyRent_1yr_ago'] * 100
    )

    metrics = latest[['RegionName', 'StateName', 'HomeValue', 'MonthlyRent',
                       'AnnualRent', 'PriceToRent', 'RentToPriceRatio']].copy()
    metrics = metrics.merge(price_change[['RegionName', 'PriceAppreciation_1yr']], on='RegionName')
    metrics = metrics.merge(rent_change[['RegionName', 'RentGrowth_1yr']], on='RegionName')
    metrics = metrics.sort_values('RentToPriceRatio', ascending=False)

    return metrics


def calc_net_yield(df, down_pct=0.20, rate= 0.07, loan_term=30, tax_rate=0.012, vacancy_rate=0.05, expense_rate=0.10):
    """
    Estimates net cash-on-cash return after mortgage, taxes, vacancy, and expenses.
    Default assumptions: 20% down, 7% rate, 30yr, 1.2% property tax, 5% vacancy, 10% expenses.
    """
    df = df.copy()
    loan = df['HomeValue'] * (1 - down_pct)
    monthly_rate = rate / 12
    n = loan_term * 12
    df['MortgagePayment'] = loan * (monthly_rate * (1 + monthly_rate)**n) / ((1 + monthly_rate)**n - 1)
    df['AnnualMortgage'] = df['MortgagePayment'] * 12
    df['PropertyTax'] = df['HomeValue'] * tax_rate
    df['VacancyLoss'] = df['AnnualRent'] * vacancy_rate
    df['OpExpenses'] = df['AnnualRent'] * expense_rate
    df['NOI'] = df['AnnualRent'] - df['VacancyLoss'] - df['OpExpenses'] - df['PropertyTax']
    df['NetCashFlow'] = df['NOI'] - df['AnnualMortgage']
    df['DownPayment'] = df['HomeValue'] * down_pct
    df['CashOnCashReturn'] = df['NetCashFlow'] / df['DownPayment'] * 100

    return df


def findbest(df):
    RentPrice_thresh = df['RentToPriceRatio'].quantile(0.75)
    PriceAppreciation_thresh = df['PriceAppreciation_1yr'].quantile(0.75)
    sweet_spot = df[(df['RentToPriceRatio'] >= RentPrice_thresh) & (df['PriceAppreciation_1yr'] >= PriceAppreciation_thresh)]
    return sweet_spot


def visualize_top20(metrics, sweet_spot):
    fig, axes = plt.subplots(1, 1, figsize=(14, 8))
    fig.suptitle('U.S. Real Estate Investment Market Analysis', fontsize=16, fontweight='bold', y=1.01)

    # --- Chart 1: Top 20 Markets by Gross Rent Yield ---
    top20 = metrics.head(20).sort_values('RentToPriceRatio')
    axes.barh(top20['RegionName'], top20['RentToPriceRatio'], color='steelblue')
    axes.set_title('Top 20 Markets by Gross Rent Yield', fontweight='bold')
    axes.set_xlabel('Rent-to-Price Ratio (%)')
    axes.xaxis.set_major_formatter(mtick.PercentFormatter())
    axes.tick_params(axis='y', labelsize=8)

    return fig


def visualize_sweet_spot(metrics, sweet_spot):
    fig, axes = plt.subplots(1, 1, figsize=(14, 8))
    fig.suptitle('U.S. Real Estate Investment Market Analysis', fontsize=16, fontweight='bold', y=1.01)

    # --- Chart 2: Sweet Spot — Cash Flow vs. Appreciation ---
    axes.scatter(
        sweet_spot['PriceAppreciation_1yr'],
        sweet_spot['RentToPriceRatio'],
        c=sweet_spot['HomeValue'],
        cmap='RdYlGn_r',
        alpha=0.8,
        edgecolors='grey',
        linewidths=0.5,
        s=80
    )
    for _, row in sweet_spot.head(10).iterrows():
        axes.annotate(row['RegionName'], (row['PriceAppreciation_1yr'], row['RentToPriceRatio']),
                         fontsize=6, ha='left', va='bottom')
    axes.set_title('Sweet Spot Markets\n(Top 25% Cash Flow & Appreciation)', fontweight='bold')
    axes.set_xlabel('1-Year Price Appreciation (%)')
    axes.set_ylabel('Rent-to-Price Ratio (%)')
    axes.xaxis.set_major_formatter(mtick.PercentFormatter())
    axes.yaxis.set_major_formatter(mtick.PercentFormatter())

    return fig

def visualize_cash_on_cash(metrics, sweet_spot):
    fig, axes = plt.subplots(1, 1, figsize=(14, 8))
    fig.suptitle('U.S. Real Estate Investment Market Analysis', fontsize=16, fontweight='bold', y=1.01)

    # --- Chart 3: Top 15 Markets by Cash-on-Cash Return ---
    top_coc = sweet_spot.sort_values('CashOnCashReturn', ascending=False).head(15).sort_values('CashOnCashReturn')
    colors = ['#d73027' if x < 0 else '#1a9850' for x in top_coc['CashOnCashReturn']]
    axes.barh(top_coc['RegionName'], top_coc['CashOnCashReturn'], color=colors)
    axes.axvline(0, color='black', linewidth=0.8, linestyle='--')
    axes.set_title('Top Sweet Spot Markets\nby Cash-on-Cash Return', fontweight='bold')
    axes.set_xlabel('Cash-on-Cash Return (%)')
    axes.xaxis.set_major_formatter(mtick.PercentFormatter())
    axes.tick_params(axis='y', labelsize=8)

    return fig



def get_mortgage_rates():
    load_dotenv(dotenv_path=Path(__file__).resolve().parent.parent / '.env')
    fred_api_key = os.getenv('FRED_API_KEY')
    fred = Fred(api_key=fred_api_key)
    mortgage_rates = fred.get_series('MORTGAGE30US')
    most_recent_rate = mortgage_rates.dropna().iloc[-1]
    print(f"Current 30-Year Mortgage Rate: {most_recent_rate:.2f}%")
    return most_recent_rate / 100



if __name__ == "__main__":
    data = load_data()
    mortgage_rate = get_mortgage_rates()
    metrics = calc_cashflow(data)
    metrics = calc_net_yield(metrics, rate=mortgage_rate)

    sweet_spot = findbest(metrics)
    sweet_spot = findbest(metrics).drop_duplicates(subset='RegionName')
    #print("\n=== TOP 10 MARKETS BY GROSS RENT YIELD ===")
    #print(metrics[['RegionName', 'StateName', 'HomeValue', 'MonthlyRent', 'RentToPriceRatio', 'PriceAppreciation_1yr']].head(10).to_string(index=False))

    #print("\n=== SWEET SPOT MARKETS (Top 25% Cash Flow + Appreciation) ===")
    #print(sweet_spot[['RegionName', 'StateName', 'HomeValue', 'MonthlyRent', 'RentToPriceRatio',
    #                   'PriceAppreciation_1yr', 'CashOnCashReturn']].to_string(index=False))

    visualize(metrics, sweet_spot)