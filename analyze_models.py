# --- File: analyze_models.py ---
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os
import warnings
import statsmodels.api as sm
from statsmodels.tsa.stattools import adfuller
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf

print("==================================================================")
print("   CHƯƠNG TRÌNH PHÂN TÍCH MÔ HÌNH ")
print("==================================================================")
warnings.filterwarnings('ignore')

# ====================== CẤU HÌNH ======================
ticker_to_forecast = 'SHS'
market_index = 'HNX-INDEX'
returns_file = 'monthly_returns_5years.csv'
bond_file = '10ybondyield_filled.xlsx'

try:
    # ====================== BƯỚC 1: ĐỌC DỮ LIỆU ======================
    print("\n[1/6] ĐỌC DỮ LIỆU RETURNS & BOND...")

    # 1.1 Đọc Returns
    if not os.path.exists(returns_file):
        raise FileNotFoundError(f"Thiếu file '{returns_file}'")
    monthly_returns = pd.read_csv(returns_file, sep=';', index_col='Date', parse_dates=True)

    # Kiểm tra đơn vị dữ liệu
    avg_check = monthly_returns.abs().mean().mean()
    if avg_check > 0.5:
        print(f"   -> Returns đang ở dạng % (TB ~ {avg_check:.2f}). Chia 100 về Decimal.")
        monthly_returns = monthly_returns / 100
    else:
        print(f"   -> Returns đã ở dạng Decimal (TB ~ {avg_check:.4f}). Giữ nguyên.")

    # ====================== LỌC DỮ LIỆU RÁC (GPM1) ======================
    print("\n   ---  ĐANG QUÉT & LÀM SẠCH DỮ LIỆU ---")
    mask_outliers = (monthly_returns < -0.95) | (monthly_returns > 3.0)
    n_outliers = mask_outliers.sum().sum()

    if n_outliers > 0:
        print(f"    Phát hiện {n_outliers} ô giá trị bất thường -> Đang xử lý (Mask -> Ffill -> Bfill)...")
        monthly_returns = monthly_returns.mask(mask_outliers)
        monthly_returns = monthly_returns.ffill().bfill()
        print("      Đã làm sạch dữ liệu.")
    else:
        print("    Dữ liệu sạch, không có giá trị ảo.")

    # 1.2 Đọc Bond Yield (Rf)
    rf_monthly = None
    if os.path.exists(bond_file):
        try:
            bond_df = pd.read_excel(bond_file)
            if 'Date' not in bond_df.columns and 'NgaySerial' in bond_df.columns:
                bond_df['Date'] = pd.to_datetime('1899-12-30') + pd.to_timedelta(bond_df['NgaySerial'], unit='D')

            if 'Date' in bond_df.columns:
                bond_df = bond_df.set_index('Date').sort_index()
                monthly_bond = bond_df.iloc[:, 0].resample('ME').last() / 100
                rf_monthly = (1 + monthly_bond) ** (1 / 12) - 1
                print("    Đã đọc Rf từ file Bond Yield.")
        except Exception as e:
            print(f"    Lỗi đọc file Bond: {e}. Dùng mặc định 4%.")

    if rf_monthly is None:
        rf_monthly = pd.Series((1 + 0.04) ** (1 / 12) - 1, index=monthly_returns.index)
        print("    Dùng Rf mặc định (4%/năm).")

    rf_aligned = rf_monthly.reindex(monthly_returns.index).ffill().fillna(method='bfill')
    R_m = monthly_returns[market_index]
    R_i = monthly_returns.drop(columns=[market_index])

    # ====================== BƯỚC 2: ARIMA (SHS) ======================
    print(f"\n[2/6] DỰ BÁO ARIMA ('{ticker_to_forecast}')...")

    if ticker_to_forecast not in R_i.columns:
        print(f" Không tìm thấy mã {ticker_to_forecast}")
        pred_val, ci, best_order, best_aic = 0, [0, 0], "N/A", 0
        model_summary = "N/A"
    else:
        ts = R_i[ticker_to_forecast].dropna()

        # Vẽ ACF/PACF
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))
        plot_acf(ts, lags=min(20, len(ts) // 2 - 1), ax=ax1, title=f'Autocorrelation (ACF) - {ticker_to_forecast}')
        plot_pacf(ts, lags=min(20, len(ts) // 2 - 1), ax=ax2,
                  title=f'Partial Autocorrelation (PACF) - {ticker_to_forecast}')
        plt.tight_layout()
        plt.savefig(f'ACF_PACF_{ticker_to_forecast}.png', dpi=300)
        plt.close()
        print(f"    Đã lưu biểu đồ: ACF_PACF_{ticker_to_forecast}.png")

        # ARIMA Loop (Trend 'c')
        d_param = 0 if adfuller(ts)[1] < 0.05 else 1
        best_aic = np.inf
        best_order = (0, d_param, 0)
        best_model = None
        forced_trend = 'c'

        for p in range(5):
            for q in range(5):
                try:
                    model = ARIMA(ts, order=(p, d_param, q), trend=forced_trend).fit()
                    if model.aic < best_aic:
                        best_aic = model.aic
                        best_order = (p, d_param, q)
                        best_model = model
                except:
                    continue

        model_summary = best_model.summary().as_text()
        print(f"    TỐT NHẤT: ARIMA{best_order} | Trend: '{forced_trend}' | AIC: {best_aic:.2f}")

        # Dự báo
        fc = best_model.get_forecast(steps=1)
        pred_val = fc.predicted_mean.iloc[0]
        ci = fc.conf_int().iloc[0]

        print(f"\n   🔮 DỰ BÁO THÁNG TỚI:")
        print(f"   -> {pred_val:.4f} (hay {pred_val * 100:+.3f}%)")
        print(f"   -> 95% CI: [{ci[0] * 100:.2f}%, {ci[1] * 100:.2f}%]")

    # ====================== BƯỚC 3: CAPM (BETA) ======================
    print("\n[3/6] ƯỚC LƯỢNG BETA...")

    Rm_excess = R_m - rf_aligned
    beta_results = []

    for stock in R_i.columns:
        stock_ret = R_i[stock]
        df_reg = pd.DataFrame({'y': stock_ret - rf_aligned, 'x': Rm_excess}).dropna()

        if len(df_reg) < 12:
            beta_results.append({'Mã': stock, 'Beta': np.nan, 'Ghi chú': 'Thiếu dữ liệu'})
        else:
            try:
                X = sm.add_constant(df_reg['x'])
                model = sm.OLS(df_reg['y'], X).fit()
                beta_results.append({
                    'Mã': stock,
                    'Alpha': model.params.iloc[0],
                    'Beta': model.params.iloc[1],
                    'R2': model.rsquared,
                    'Ghi chú': 'OK'
                })
            except:
                beta_results.append({'Mã': stock, 'Beta': np.nan, 'Ghi chú': 'Lỗi hồi quy'})

    beta_df = pd.DataFrame(beta_results).set_index('Mã').sort_values('Beta', ascending=False)
    # ====================== BƯỚC 4: DANH MỤC ======================
    print("\n[4/6] TÍNH TOÁN HIỆU SUẤT DANH MỤC...")
    valid_beta = beta_df.dropna(subset=['Beta'])
    perf_df = pd.DataFrame()

    if len(valid_beta) >= 6:
        n_select = 5 if len(valid_beta) >= 10 else 3
        adv_list = valid_beta.head(n_select).index.tolist()
        stb_list = valid_beta.tail(n_select).index.tolist()

        portfolios = pd.DataFrame({
            'OnDinh': R_i[stb_list].mean(axis=1),
            'MaoHiem': R_i[adv_list].mean(axis=1),
            'ThiTruong': R_m
        })

        metrics = []
        for col in portfolios.columns:
            p_ret = portfolios[col]
            excess = p_ret - rf_aligned.reindex(p_ret.index).ffill()
            sharpe = (excess.mean() / excess.std()) * np.sqrt(12) if excess.std() != 0 else 0
            if col == 'OnDinh':
                comps = ", ".join(stb_list)
            elif col == 'MaoHiem':
                comps = ", ".join(adv_list)
            else:
                comps = market_index

            metrics.append({
                'Danh mục': col,
                'Thành phần': comps,
                'Lợi suất TB Năm (%)': ((1 + p_ret.mean()) ** 12 - 1) * 100,
                'Rủi ro Năm (%)': p_ret.std() * np.sqrt(12) * 100,
                'Sharpe Ratio': sharpe
            })
        perf_df = pd.DataFrame(metrics)
        print(perf_df.to_string(index=False))

        # Portfolio Growth Chart
        plt.figure(figsize=(12, 6))
        cumulative_returns = (1 + portfolios).cumprod() * 100
        plt.plot(cumulative_returns.index, cumulative_returns['MaoHiem'], label='Mạo hiểm', linewidth=2, color='red')
        plt.plot(cumulative_returns.index, cumulative_returns['ThiTruong'], label='Thị trường', linewidth=2,
                 color='black', linestyle='--')
        plt.plot(cumulative_returns.index, cumulative_returns['OnDinh'], label='Ổn định', linewidth=2, color='green')
        plt.title('Tăng trưởng Tài sản (Growth Chart)', fontsize=14)
        plt.ylabel('Giá trị (Khởi điểm 100)')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.savefig('Portfolio_Growth_Chart.png', dpi=300)
        plt.close()
        print("    Đã lưu: Portfolio_Growth_Chart.png")
    else:
        print(" Không đủ mã để tạo danh mục.")

    # ====================== BƯỚC 5: EXTRA CHART ======================
    print("\n[5/6] VẼ BIỂU ĐỒ EXTRA (Rolling Volatility)...")

    # Rolling Volatility
    if ticker_to_forecast in R_i.columns:
        plt.figure(figsize=(12, 6))
        roll_window = 12
        vol_shs = R_i[ticker_to_forecast].rolling(window=roll_window).std() * np.sqrt(12) * 100
        vol_mkt = R_m.rolling(window=roll_window).std() * np.sqrt(12) * 100

        plt.plot(vol_shs.index, vol_shs, label=f'{ticker_to_forecast} Volatility', color='orange', linewidth=2)
        plt.plot(vol_mkt.index, vol_mkt, label=f'{market_index} Volatility', color='blue', linewidth=2, linestyle='--')
        plt.title(f'Biến động rủi ro (Rolling Volatility {roll_window} tháng)', fontsize=14)
        plt.ylabel('Độ lệch chuẩn năm (%)')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.savefig('Volatility_Rolling_Chart.png', dpi=300)
        plt.close()
        print("    Đã lưu: Volatility_Rolling_Chart.png")

    # ====================== BƯỚC 6: XUẤT FILE & REPORT CHI TIẾT ======================
    print("\n[6/6]  XUẤT BÁO CÁO CHI TIẾT...")

    output_file = 'Ket_qua_phan_tich_dau_tu.xlsx'
    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        beta_df.to_excel(writer, sheet_name='Beta_CAPM')
        if not perf_df.empty:
            perf_df.to_excel(writer, sheet_name='HieuSuat_DanhMuc', index=False)

        pd.DataFrame({
            'Mã': [ticker_to_forecast],
            'Mô hình': [str(best_order)],
            'Trend': [forced_trend],
            'Dự báo (%)': [pred_val * 100],
            'CI Lower (%)': [ci[0] * 100],
            'CI Upper (%)': [ci[1] * 100]
        }).to_excel(writer, sheet_name='DuBao_ARIMA', index=False)

    # --- XỬ LÝ NỘI DUNG REPORT ---

    # 1. Tìm danh mục tốt nhất
    if not perf_df.empty:
        best_sharpe = perf_df.loc[perf_df['Sharpe Ratio'].idxmax()]
        best_name = best_sharpe['Danh mục']
        best_val = best_sharpe['Sharpe Ratio']

        # Logic nhận xét Sharpe
        if best_val < 0:
            sharpe_comment = "(Lưu ý: Sharpe âm cho thấy lợi suất danh mục thấp hơn lãi suất phi rủi ro/tiết kiệm trong giai đoạn này)"
        else:
            sharpe_comment = "(Hiệu suất vượt trội so với rủi ro)"
    else:
        best_name, best_val, sharpe_comment = "N/A", 0, ""

    # 2. Top Beta
    top_beta_text = beta_df.head(5)[['Beta']].to_string() if not beta_df.empty else "N/A"
    bottom_beta_text = beta_df.tail(5)[['Beta']].to_string() if not beta_df.empty else "N/A"

    report_text = f"""{'=' * 70}
BÁO CÁO PHÂN TÍCH ĐẦU TƯ CHI TIẾT & KHUYẾN NGHỊ
Ngày tạo: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}
{'=' * 70}

PHẦN 1: DỰ BÁO ARIMA ({ticker_to_forecast})
--------------------------------------------------
1. Thông số mô hình:
   - Số lượng quan sát: {len(ts)} tháng
   - Kết quả kiểm định ADF (Tính dừng): {'Đã dừng' if d_param == 0 else 'Chưa dừng (d=1)'}
   - Mô hình tối ưu: ARIMA{best_order} | Trend='{forced_trend}'
   - AIC Score: {best_aic:.2f} (Càng thấp càng tốt)

2. Kết quả dự báo tháng tới:
   >>> Lợi suất dự kiến: {pred_val * 100:+.3f}%
   >>> Khoảng tin cậy 95%: [{ci[0] * 100:.2f}%, {ci[1] * 100:.2f}%]
   (Nhận định: Khoảng tin cậy càng rộng thể hiện độ biến động/rủi ro của dự báo càng cao)


PHẦN 2: PHÂN TÍCH RỦI RO (CAPM BETA)
--------------------------------------------------
1. Top 5 Cổ phiếu "Mạo hiểm" nhất (Beta cao > 1):
{top_beta_text}

2. Top 5 Cổ phiếu "Ổn định" nhất (Beta thấp):
{bottom_beta_text}

(Ghi chú: Beta > 1 nghĩa là biến động mạnh hơn thị trường chung)


PHẦN 3: HIỆU SUẤT DANH MỤC ĐẦU TƯ
--------------------------------------------------
{perf_df.to_string(index=False) if not perf_df.empty else "Không đủ dữ liệu tạo danh mục"}

>>> ĐÁNH GIÁ:
- Danh mục có hiệu suất điều chỉnh rủi ro tốt nhất: {best_name}
- Sharpe Ratio: {best_val:.4f}
  {sharpe_comment}


PHẦN 4: DANH SÁCH FILE KẾT QUẢ
--------------------------------------------------
[Excel]  {output_file} (Chứa số liệu chi tiết)
[Charts] 
  1. ACF_PACF_{ticker_to_forecast}.png (Kiểm định tự tương quan)
  2. Portfolio_Growth_Chart.png (So sánh tăng trưởng tài sản)
  3. Volatility_Rolling_Chart.png (Biến động rủi ro theo thời gian)

{'=' * 70}
"""
    with open("Analysis_Report_Full.txt", "w", encoding="utf-8") as f:
        f.write(report_text)

    print(f"    Đã lưu Report chi tiết: Analysis_Report_Full.txt")
    print(f"    Đã lưu Excel: {output_file}")
    print("\n HOÀN TẤT! BÁO CÁO ĐÃ ĐƯỢC NÂNG CẤP.")

except Exception as e:
    print(f"\n LỖI: {e}")