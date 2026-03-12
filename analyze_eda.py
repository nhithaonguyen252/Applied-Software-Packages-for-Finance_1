# --- File: analyze_eda.py  ---
import pandas as pd
import numpy as np
import seaborn as sns
import matplotlib.pyplot as plt
from adjustText import adjust_text
import os
import warnings
import traceback
import gc

print("==================================================================")
print("   CHƯƠNG TRÌNH PHÂN TÍCH EDA HNX30 - V6 (FINAL REPORT)")
print("==================================================================")
warnings.filterwarnings('ignore')

# ====================== CẤU HÌNH ======================
HNX30_list = [
    "BVS", "CAP", "CEO", "DHT", "DP3", "DTD", "DVM", "DXP", "HGM", "HUT",
    "IDC", "IDV", "L14", "L18", "LAS", "LHC", "MBS", "NTP", "PLC", "PSD",
    "PVB", "PVC", "PVI", "PVS", "SHS", "SLS", "TMB", "TNG", "VC3", "VCS"
]
market_index = 'HNX-INDEX'
start_date_filter = '2020-01-01'
hnx30_filename = 'HNX30_Lichsu_Clean.xlsx'
hnxindex_filename = 'HNXINDEX_Lichsu_Clean.xlsx'
bond_filename = '10ybondyield_filled.xlsx'

try:
    # ====================== BƯỚC 1: RF ĐỘNG ======================
    print("\n[1/7]  TÍNH TOÁN RF (RISK FREE RATE)...")
    rf_monthly = None
    rf_avg_annual = 0.04

    bond_path = bond_filename if os.path.exists(bond_filename) else (
        '10ybondyield_filled.csv' if os.path.exists('10ybondyield_filled.csv') else None)

    if bond_path:
        print(f"   - Đang đọc file Bond: '{bond_path}'")

        try:
            bond_df = pd.read_excel(bond_path, sheet_name="Sheet1")
        except:
            bond_df = pd.read_excel(bond_path) if bond_path.endswith('.xlsx') else pd.read_csv(bond_path)


        def excel_to_date(serial):
            if pd.isnull(serial): return np.nan
            try:
                return pd.to_datetime('1899-12-30') + pd.Timedelta(days=float(serial))
            except:
                return pd.to_datetime(serial, errors='coerce')


        if 'NgaySerial' in bond_df.columns:
            bond_df['Date'] = bond_df['NgaySerial'].apply(excel_to_date)
            y_col = 'LaiSuat' if 'LaiSuat' in bond_df.columns else bond_df.columns[1]
        elif 'Date' in bond_df.columns:
            bond_df['Date'] = pd.to_datetime(bond_df['Date'], errors='coerce')
            y_col = 'LaiSuat' if 'LaiSuat' in bond_df.columns else bond_df.columns[1]
        else:
            bond_df.iloc[:, 0] = bond_df.iloc[:, 0].apply(excel_to_date)
            bond_df.rename(columns={bond_df.columns[0]: 'Date', bond_df.columns[1]: 'LaiSuat'}, inplace=True)
            y_col = 'LaiSuat'

        bond_df = bond_df.dropna(subset=['Date']).set_index('Date').sort_index()
        bond_df[y_col] = pd.to_numeric(bond_df[y_col], errors='coerce')
        bond_df = bond_df.dropna(subset=[y_col]).loc[start_date_filter:]

        if not bond_df.empty:
            monthly_bond_annual = bond_df[y_col].resample('ME').last() / 100
            rf_monthly = (1 + monthly_bond_annual) ** (1 / 12) - 1
            rf_avg_annual = monthly_bond_annual.mean()
            print(f"   Rf động thành công! (TB = {rf_avg_annual * 100:.4f}%)")
        else:
            print("   ️ File Bond rỗng sau lọc ngày. Dùng 4%.")
    else:
        print("    Không thấy file Bond. Dùng 4%.")

    if rf_monthly is None:
        dates = pd.date_range('2020-01-31', '2025-12-31', freq='ME')
        rf_monthly = pd.Series((1 + 0.04) ** (1 / 12) - 1, index=dates)

    # ====================== BƯỚC 2: ĐỌC DỮ LIỆU ======================
    print("\n[2/7]  ĐỌC DỮ LIỆU...")
    xls = pd.ExcelFile(hnx30_filename)
    all_prices_list = []

    for ticker in HNX30_list:
        if ticker in xls.sheet_names:
            df = pd.read_excel(xls, sheet_name=ticker)
            d_col = next((c for c in df.columns if 'date' in str(c).lower()), 'Date')
            c_col = next((c for c in df.columns if 'close' in str(c).lower()), 'Close')
            if d_col in df.columns and c_col in df.columns:
                df = df[[d_col, c_col]].copy()
                df.columns = ['Date', ticker]
                df['Date'] = pd.to_datetime(df['Date'])
                df = df.set_index('Date')
                all_prices_list.append(df)

    df_idx = pd.read_excel(hnxindex_filename) if hnxindex_filename.endswith('.xlsx') else pd.read_csv(hnxindex_filename)
    idx_col_map = {c: ('Date' if 'date' in str(c).lower() else (market_index if 'close' in str(c).lower() else c)) for c
                   in df_idx.columns}
    df_idx = df_idx.rename(columns=idx_col_map)
    df_idx = df_idx[['Date', market_index]].copy()
    df_idx['Date'] = pd.to_datetime(df_idx['Date'])
    df_idx = df_idx.set_index('Date')
    all_prices_list.append(df_idx)

    # ====================== BƯỚC 3: XỬ LÝ DUPLICATE & MISSING ======================
    print("\n[3/7]  LÀM SẠCH DỮ LIỆU...")

    prices_all = pd.concat(all_prices_list, axis=1).sort_index()

    # FIX LỖI TRÙNG CỘT (HNX-INDEX)
    if prices_all.columns.duplicated().any():
        prices_all = prices_all.loc[:, ~prices_all.columns.duplicated()]
        print("    Đã loại bỏ các cột trùng lặp (nếu có).")

    # Xử lý trùng index (dòng)
    prices_all = prices_all[~prices_all.index.duplicated(keep='last')]

    # Lọc ngày & Missing
    prices_5y = prices_all.loc[start_date_filter:]
    miss_pct = prices_5y.isnull().mean() * 100
    print(f"   Top 3 mã thiếu dữ liệu:\n{miss_pct.sort_values(ascending=False).head(3).to_string()}")

    bad_tickers = miss_pct[miss_pct > 40.0].index.tolist()
    if bad_tickers:
        print(f"    LOẠI BỎ MÃ: {bad_tickers}")
        prices_clean = prices_5y.drop(columns=bad_tickers)
    else:
        prices_clean = prices_5y.copy()

    prices_clean = prices_clean.ffill().bfill().dropna(axis=0, how='any')

    # Tính lợi suất
    daily_returns_raw = prices_clean.pct_change().dropna()
    monthly_returns_raw = daily_returns_raw.resample('ME').apply(lambda x: (1 + x).prod() - 1)

    # --- LƯU FILE CSV TRUNG GIAN (ĐÃ BỔ SUNG LẠI) ---
    print(f"   Đang lưu file CSV trung gian:")
    daily_returns_raw.to_csv('daily_returns_5years.csv', sep=';', encoding='utf-8-sig')
    print(f"      -> 'daily_returns_5years.csv'")
    monthly_returns_raw.to_csv('monthly_returns_5years.csv', sep=';', encoding='utf-8-sig')
    print(f"      -> 'monthly_returns_5years.csv'")

    # ====================== BƯỚC 4: TẠO BÁO CÁO EXCEL ======================
    print("\n[4/7]  TẠO BÁO CÁO EXCEL ĐẦY ĐỦ...")

    # 4.1. Overview
    summary_data = {
        'Chỉ tiêu': ['Giai đoạn', 'Số lượng mã', 'Số ngày GD', 'Số tháng', 'Lãi suất Rf TB', 'Mã bị loại bỏ'],
        'Giá trị': [
            '2020 - 2025', len(monthly_returns_raw.columns), len(daily_returns_raw), len(monthly_returns_raw),
            f"{rf_avg_annual * 100:.4f}%", str(bad_tickers) if bad_tickers else "Không có"
        ]
    }
    overview_df = pd.DataFrame(summary_data)

    # 4.2. Thống kê NGÀY & THÁNG (Gốc)
    stats_daily = daily_returns_raw.describe().T
    stats_daily['skew'] = daily_returns_raw.skew()
    stats_daily['kurt'] = daily_returns_raw.kurtosis()

    stats_monthly_raw = monthly_returns_raw.describe().T
    stats_monthly_raw['skew'] = monthly_returns_raw.skew()
    stats_monthly_raw['kurt'] = monthly_returns_raw.kurtosis()

    # 4.3. Thống kê NĂM HÓA (Annualized)
    rf_aligned = rf_monthly.reindex(monthly_returns_raw.index).ffill().fillna(rf_monthly.iloc[0])
    sharpe_dict = {}
    for col in monthly_returns_raw.columns:
        excess = monthly_returns_raw[col] - rf_aligned
        if excess.std() > 0:
            sharpe_dict[col] = np.sqrt(12) * excess.mean() / excess.std()
        else:
            sharpe_dict[col] = np.nan

    stats_annualized = pd.DataFrame()
    stats_annualized['Return_Annual (%)'] = ((1 + monthly_returns_raw.mean()) ** 12 - 1) * 100
    stats_annualized['Risk_Annual (%)'] = monthly_returns_raw.std() * np.sqrt(12) * 100
    stats_annualized['Sharpe_Ratio'] = pd.Series(sharpe_dict)
    stats_annualized = stats_annualized.round(4)

    # Lưu Excel
    excel_name = 'ThongKeMoTa_HNX30_FULL_REPORT.xlsx'
    with pd.ExcelWriter(excel_name, engine='openpyxl') as writer:
        overview_df.to_excel(writer, sheet_name='TomTat_Chung', index=False)
        stats_daily.to_excel(writer, sheet_name='ThongKe_LoiSuat_Ngay')
        stats_monthly_raw.to_excel(writer, sheet_name='ThongKe_LoiSuat_Thang')
        stats_annualized.to_excel(writer, sheet_name='ChiSo_Nam_Hoa_Va_Sharpe')
        monthly_returns_raw.to_excel(writer, sheet_name='DuLieu_LoiSuat_Thang')
        if rf_monthly is not None:
            rf_monthly.to_frame('Rf_Monthly').to_excel(writer, sheet_name='Rf_Data')
    print(f"   Đã xuất file Excel 5 Sheets: '{excel_name}'")

    # ====================== BƯỚC 5: BIỂU ĐỒ SCATTER ======================
    print("\n[5/7]  VẼ BIỂU ĐỒ RISK-RETURN (ADJUST TEXT)...")
    plt.figure(figsize=(16, 10))
    plot_data = stats_annualized.copy()

    try:
        sharpe_vals = plot_data.drop(index=[market_index], errors='ignore')['Sharpe_Ratio'].dropna()
        plot_data['Nhom'] = pd.qcut(sharpe_vals, 4, labels=['Q1 (Kém)', 'Q2', 'Q3', 'Q4 (Tốt)'], duplicates='drop')
    except:
        plot_data['Nhom'] = 'Default'

    plot_data['Nhom'] = plot_data['Nhom'].astype('category').cat.add_categories(['Thị trường'])
    plot_data.loc[market_index, 'Nhom'] = 'Thị trường'

    colors = {'Q1 (Kém)': 'red', 'Q2': '#E69F00', 'Q3': '#0072B2', 'Q4 (Tốt)': 'green', 'Thị trường': 'black',
              'Default': 'gray'}
    sns.scatterplot(data=plot_data, x='Risk_Annual (%)', y='Return_Annual (%)', hue='Nhom', palette=colors, s=120)

    texts = [plt.text(row['Risk_Annual (%)'], row['Return_Annual (%)'], idx, fontsize=9) for idx, row in
             plot_data.iterrows()]
    adjust_text(texts, arrowprops=dict(arrowstyle="-", color='grey', lw=0.5))

    plt.axhline(rf_avg_annual * 100, color='blue', linestyle='--', label=f'Rf (TB = {rf_avg_annual * 100:.2f}%)')
    plt.title('Risk-Return Profile (HNX30) - 2020-2025', fontsize=18)
    plt.xlabel('Rủi ro Năm (%)')
    plt.ylabel('Lợi suất Năm (%)')
    plt.grid(alpha=0.3)
    plt.legend(title='Phân nhóm Hiệu quả')
    plt.savefig('1_Risk_Return_Scatter.png', dpi=300, bbox_inches='tight')
    plt.close()
    print(f"    Đã lưu: '1_Risk_Return_Scatter.png'")

    # ====================== BƯỚC 6: HEATMAP (RD-BU) ======================
    print("\n[6/7]  VẼ HEATMAP TƯƠNG QUAN (XANH/ĐỎ)...")
    stocks_only = [c for c in monthly_returns_raw.columns if c != market_index]
    corr_matrix = monthly_returns_raw[stocks_only].corr()

    plt.figure(figsize=(18, 15))
    sns.heatmap(corr_matrix, annot=True, fmt=".2f", cmap='RdBu_r', center=0, vmin=-1, vmax=1, linewidths=0.5,
                annot_kws={"size": 8}, cbar_kws={"shrink": 0.8})

    plt.title('Ma trận Tương quan', fontsize=20)
    plt.xticks(rotation=90)
    plt.yticks(rotation=0)

    plt.savefig('2_Correlation_Heatmap.png', dpi=300, bbox_inches='tight')
    plt.close()
    gc.collect()
    print(f"    Đã lưu: '2_Correlation_Heatmap.png'")

    # ====================== BƯỚC 7: VOLATILITY ======================
    print("\n[7/7] VẼ BIỂU ĐỒ BIẾN ĐỘNG TRƯỢT...")
    vol_market = daily_returns_raw[market_index].rolling(30).std() * np.sqrt(252) * 100
    vol_stocks = daily_returns_raw[stocks_only].rolling(30).std().mean(axis=1) * np.sqrt(252) * 100

    plt.figure(figsize=(15, 6))
    plt.plot(vol_market, label=f'{market_index}', color='#333333', lw=2)
    plt.plot(vol_stocks, label='Trung bình HNX30', color='#FF8C00', lw=1.5, alpha=0.8)
    plt.title('Rolling Volatility (30 Days Annualized)', fontsize=16)
    plt.ylabel('Volatility (%)')
    plt.legend()
    plt.grid(alpha=0.3)
    plt.savefig('3_Rolling_Volatility.png', dpi=300, bbox_inches='tight')
    plt.close()
    print(f"    Đã lưu: '3_Rolling_Volatility.png'")

    print("\n" + "=" * 60)
    print("🎉 HOÀN TẤT 100%! CHÚC BẠN THÀNH CÔNG.")
    print("============================================================")

except Exception as e:
    print(f"\n LỖI: {e}")
    traceback.print_exc()