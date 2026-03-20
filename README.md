Project Overview: A Real Estate Investment Tool that visualizes properties in over 50 US Markets. 

Tech Stack: Python, Streamlit, Zillow API, FRED API, pandas, numpy, matplotlib

How it works: Uses webscraping to download Zillow House value data all over the U.S. Additionally utilizes the Federal Reserve API to get up to date mortage rates in the U.S.
Then uses data manipulation and calculates cash flows as well as net yields to visually display using a Streamlit framework.

Features: The user can see different yields for properties based on different mortgage rates and down payments.


Project Structure:
property-analyzer/
├── app.py
├── data/
├── utils/
├── requirements.txt
└── .env.example
