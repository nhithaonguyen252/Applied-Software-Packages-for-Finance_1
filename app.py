# --- File: app.py  ---

import streamlit as st
import pandas as pd
import os
import warnings

# Tắt cảnh báo
warnings.filterwarnings('ignore')

# --- 1. CẤU HÌNH TRANG ---
st.set_page_config(
    page_title="Dashboard Phân tích HNX30",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- 2. KHAI BÁO TÊN FILE (PHẢI KHỚP VỚI OUTPUT CỦA 2 FILE KIA) ---
TICKER = 'SHS'

# Output từ analyze_eda.py
FILE_EDA_EXCEL = "ThongKeMoTa_HNX30_FULL_REPORT.xlsx"
IMG_SCATTER = "1_Risk_Return_Scatter.png"
IMG_HEATMAP = "2_Correlation_Heatmap.png"
IMG_VOLATILITY = "3_Rolling_Volatility.png"

# Output từ analyze_models.py
FILE_MODEL_EXCEL = "Ket_qua_phan_tich_dau_tu.xlsx"
FILE_REPORT_TXT = "Analysis_Report_Full.txt"
IMG_ACF_PACF = f"ACF_PACF_{TICKER}.png"
IMG_GROWTH = "Portfolio_Growth_Chart.png"

# --- 3. SIDEBAR & TIÊU ĐỀ ---
with st.sidebar:
    st.header("⚙️ Control Panel")
    st.info("Dashboard này hiển thị kết quả từ các script phân tích Python.")
    st.markdown("---")
    st.caption("Author: GPM1 Team")

st.title("🚀 DASHBOARD PHÂN TÍCH ĐẦU TƯ (HNX30)")
st.markdown(f"**Mã cổ phiếu trọng tâm:** `{TICKER}` | **Giai đoạn:** 2020 - 2025")
st.caption(f"Cập nhật lần cuối: {pd.Timestamp.now().strftime('%d-%m-%Y %H:%M')}")

# Kiểm tra file tồn tại
if not os.path.exists(FILE_EDA_EXCEL) or not os.path.exists(FILE_MODEL_EXCEL):
    st.error("⚠️ CẢNH BÁO: Không tìm thấy file kết quả! Vui lòng chạy `analyze_eda.py` và `analyze_models.py` trước.")
    st.stop()

# --- 4. PHẦN 1: KHÁM PHÁ DỮ LIỆU (EDA) ---
st.markdown("---")
st.header("1. Khám Phá Dữ Liệu (EDA)")

# Cảnh báo về DVM
st.warning(
    "⚠️ **Lưu ý Xử lý Dữ liệu:** Hệ thống phát hiện mã **'DVM'** thiếu hụt dữ liệu nghiêm trọng (>40%). "
    "Mã này đã bị **LOẠI BỎ** khỏi tập dữ liệu để đảm bảo tính chính xác cho các mô hình phía sau."
)

# Tab chia giao diện
tab1, tab2, tab3 = st.tabs(["📊 Biểu đồ Trực quan", "📋 Thống kê Mô tả", "📉 Biến động (Volatility)"])

with tab1:
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Tương quan Biến động (Heatmap)")
        if os.path.exists(IMG_HEATMAP):
            st.image(IMG_HEATMAP, use_container_width=True)
        else:
            st.warning("Chưa có file Heatmap.")

    with col2:
        st.subheader("Rủi ro & Lợi suất (Risk-Return)")
        if os.path.exists(IMG_SCATTER):
            st.image(IMG_SCATTER, use_container_width=True)
        else:
            st.warning("Chưa có file Scatter Plot.")

with tab2:
    st.subheader("Bảng Thống kê Chi tiết (Từ Excel)")
    try:
        df_stats = pd.read_excel(FILE_EDA_EXCEL, sheet_name='ChiSo_Nam_Hoa_Va_Sharpe', index_col=0)
        st.dataframe(df_stats.style.format("{:,.2f}").background_gradient(cmap="Blues"))
    except Exception as e:
        st.error(f"Không đọc được dữ liệu thống kê: {e}")

with tab3:
    st.subheader("Biến động rủi ro theo thời gian (Rolling Volatility)")
    if os.path.exists(IMG_VOLATILITY):
        st.image(IMG_VOLATILITY, use_container_width=True)
    else:
        st.warning("Chưa có file Volatility.")

# --- 5. PHẦN 2: DỰ BÁO ARIMA ---
st.markdown("---")
st.header(f"2. Dự báo ARIMA ({TICKER})")

col_arima_1, col_arima_2 = st.columns([1, 2])

with col_arima_1:
    st.subheader("Kết quả Dự báo")
    try:
        df_arima = pd.read_excel(FILE_MODEL_EXCEL, sheet_name='DuBao_ARIMA')

        forecast_val = df_arima['Dự báo (%)'].iloc[0]
        trend_val = df_arima['Trend'].iloc[0]
        model_val = df_arima['Mô hình'].iloc[0]

        st.metric(label="Lợi suất Tháng tới", value=f"{forecast_val:.2f}%")
        st.write(f"**Mô hình:** ARIMA{model_val}")
        st.write(f"**Trend:** {trend_val} (Constant)")

        st.dataframe(df_arima.style.format({
            'Dự báo (%)': '{:,.2f}%',
            'CI Lower (%)': '{:,.2f}%',
            'CI Upper (%)': '{:,.2f}%'
        }), use_container_width=True)

    except Exception as e:
        st.error(f"Chưa có dữ liệu dự báo: {e}")

with col_arima_2:
    st.subheader("Kiểm định Tự tương quan (ACF/PACF)")
    if os.path.exists(IMG_ACF_PACF):
        st.image(IMG_ACF_PACF, caption=f"Dữ liệu chuỗi thời gian của {TICKER}", use_container_width=True)
    else:
        st.info("Biểu đồ ACF/PACF chưa được tạo.")

# --- 6. PHẦN 3: HIỆU SUẤT DANH MỤC (CAPM) - [LAYOUT MỚI] ---
st.markdown("---")
st.header("3. Hiệu suất Danh mục & CAPM")

# HÀNG TRÊN: Biểu đồ Growth (Trái - To) + Top Beta (Phải - Nhỏ)
col_capm_top_1, col_capm_top_2 = st.columns([2, 1])

with col_capm_top_1:
    st.subheader("📈 Tăng trưởng Tài sản (Growth Chart)")
    if os.path.exists(IMG_GROWTH):
        st.image(IMG_GROWTH, use_container_width=True)
    else:
        st.warning("Chưa có biểu đồ Growth.")

with col_capm_top_2:
    st.subheader("🔥 Top 5 Beta (Rủi ro cao)")
    try:
        df_beta = pd.read_excel(FILE_MODEL_EXCEL, sheet_name='Beta_CAPM', index_col=0)
        # Lấy Top 5 mã có Beta cao nhất
        top_beta = df_beta[['Beta']].head(5)
        st.dataframe(top_beta.style.background_gradient(cmap='Reds').format("{:,.2f}"), use_container_width=True)

        st.caption("Beta > 1: Biến động mạnh hơn thị trường.")
    except:
        st.info("Chưa có dữ liệu Beta.")

# HÀNG DƯỚI: Bảng so sánh hiệu suất (Full Width - To rõ)
st.markdown("<br>", unsafe_allow_html=True)  # Khoảng cách
st.subheader("📊 Bảng So sánh Hiệu suất Danh mục (Chi tiết)")

try:
    # Đọc Sheet 'HieuSuat_DanhMuc'
    df_perf = pd.read_excel(FILE_MODEL_EXCEL, sheet_name='HieuSuat_DanhMuc')

    # Hiển thị Full Width bằng use_container_width=True
    st.dataframe(df_perf.style.format({
        'Lợi suất TB Năm (%)': '{:,.2f}%',
        'Rủi ro Năm (%)': '{:,.2f}%',
        'Sharpe Ratio': '{:,.4f}'
    }).background_gradient(cmap='RdYlGn', subset=['Sharpe Ratio']), use_container_width=True)

    st.caption(
        "*Ghi chú: Danh mục có Sharpe Ratio cao nhất được coi là hiệu quả nhất (lợi nhuận tốt trên một đơn vị rủi ro).*")

except:
    st.info("Chưa có dữ liệu danh mục.")

# --- 7. PHẦN 4: BÁO CÁO TỔNG HỢP ---
st.markdown("---")
st.header("4. Báo cáo Tổng hợp (Full Report)")

if os.path.exists(FILE_REPORT_TXT):
    with st.expander("📄 Xem nội dung file Analysis_Report_Full.txt", expanded=True):
        with open(FILE_REPORT_TXT, 'r', encoding='utf-8') as f:
            report_content = f.read()
        st.text(report_content)

        # Nút tải xuống
        st.download_button(
            label="📥 Tải Báo cáo (.txt)",
            data=report_content,
            file_name="Bao_Cao_Phan_Tich_GPM1.txt",
            mime="text/plain"
        )
else:
    st.error("Chưa tìm thấy file báo cáo text.")

# Footer
st.markdown("---")
st.markdown("<center>🚀 <b>ĐỒ ÁN GÓI PHẦN MỀM ỨNG DỤNG (GPM1)</b> - Powered by Streamlit</center>",
            unsafe_allow_html=True)