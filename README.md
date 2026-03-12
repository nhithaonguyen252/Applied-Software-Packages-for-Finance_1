# Applied-Software-Packages-for-Finance_1
# Financial Data Analysis & Portfolio Management System (HNX30)

![Python](https://img.shields.io/badge/Python-3.8%2B-blue)
![Streamlit](https://img.shields.io/badge/Streamlit-App-red)
![Data Analysis](https://img.shields.io/badge/Data-Financial_Analysis-green)

## 📌 Project Overview
This project simulates a quantitative financial analysis and portfolio management system focusing on the **HNX30 stock basket** in the Vietnamese stock market. By leveraging Python, the project automates the extraction and cleansing of 5-year historical stock data (2020-2025). It applies core financial models to estimate systematic risk, forecast returns, and construct optimal investment portfolios, culminating in an interactive web dashboard for real-time decision-making.

## 🚀 Key Features

### 1. Data Automation & Pipeline
* **API Integration:** Developed Python scripts to automatically extract historical price data for 30 stocks and the HNX-INDEX via the CafeF API.
* **Data Cleansing:** Implemented a robust data preprocessing pipeline to handle missing values and outliers, ensuring high data integrity (e.g., dropping stocks with >40% missing data and using forward/backward fill methods).

### 2. Financial Logic Implementation
* **Risk & Return Analysis:** Calculated daily and monthly returns, alongside rolling volatility, to assess the risk-return profile of individual assets.
* **CAPM Modeling:** Applied the Capital Asset Pricing Model (CAPM) using a dynamic Risk-Free rate (10-year government bond) to estimate the systematic risk (Beta) and expected alpha for each stock.
* **Time-Series Forecasting:** Utilized the ARIMA model to analyze and forecast short-term returns for representative high-performance stocks (e.g., SHS).
* **Portfolio Construction:** Built and evaluated two distinct investment portfolios based on Beta coefficients:
    * **Aggressive Portfolio:** High-beta stocks optimized for superior growth.
    * **Stable Portfolio:** Low-beta stocks designed to minimize drawdown during market downturns.

### 3. Reporting & Visualization (Web Dashboard)
Built an interactive graphical user interface (GUI) using **Streamlit** to simulate a modern financial reporting tool. The dashboard includes:
* **Risk-Return Scatter Plots:** Visualizing stock performance against the market benchmark.
* **Correlation Heatmaps:** Identifying asset relationships to optimize diversification.
* **Growth Charts:** Comparing the historical asset growth of the Aggressive Portfolio, Stable Portfolio, and the Market (HNX-INDEX).
* **Automated Full Report Generation:** One-click feature to download comprehensive text-based financial reports.

## 🛠️ Tech Stack
* **Language:** Python
* **Data Processing:** Pandas, NumPy
* **Financial Modeling & Statistics:** Statsmodels (ARIMA, OLS)
* **Data Visualization:** Matplotlib, Seaborn
* **Web Framework:** Streamlit

## 📂 Repository Structure
* `test_HNX30.py` / `test_HNXINDEX.py`: Scripts for automated raw data extraction via API.
* `modify_HNX30.py` / `modify_HNXINDEX.py`: Data cleaning and standardization scripts.
* `analyze_eda.py`: Generates Exploratory Data Analysis (EDA), calculates returns, and produces visualization charts.
* `analyze_models.py`: Executes CAPM regression, ARIMA forecasting, and portfolio construction.
* `app.py`: The main Streamlit application file to run the interactive dashboard.

## 💻 How to Run Locally

1. Ensure you have Python installed.
2. Clone the repository.
3. Install the required dependencies (Pandas, Statsmodels, Matplotlib, Streamlit).
4. Run the data extraction and cleansing scripts to generate the clean datasets.
5. Launch the Streamlit dashboard:
   ```bash
   streamlit run app.py
   
