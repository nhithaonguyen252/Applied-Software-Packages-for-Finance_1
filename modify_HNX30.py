import pandas as pd
import ast
import re
from pathlib import Path
import warnings
warnings.filterwarnings("ignore")

# ==================== CẤU HÌNH ====================
INPUT_FILE  = Path(r"C:/Users/HP/OneDrive/Tài liệu/GPM1/HNX30_Lichsu.xlsx")
OUTPUT_FILE = Path(r"C:/Users/HP/OneDrive/Tài liệu/GPM1/HNX30_Lichsu_Clean.xlsx")
#Lưu ý: đổi input_file và output_file cho phù hợp với thư mục trong máy

COLUMNS_TO_EXTRACT = [
    "Ngay", "GiaMoCua", "GiaCaoNhat", "GiaThapNhat", "GiaDongCua",
    "GiaDieuChinh", "ThayDoi", "PhanTramThayDoi", "KhoiLuongKhopLenh",
    "GiaTriKhopLenh", "KLThoaThuan", "GtThoaThuan"
]

COLUMN_MAPPING = {
    "Ngay": "Date",
    "GiaMoCua": "Open",
    "GiaCaoNhat": "High",
    "GiaThapNhat": "Low",
    "GiaDongCua": "Close",
    "GiaDieuChinh": "Close_Adj",
    "ThayDoi": "Change",
    "PhanTramThayDoi": "Change_Pct",
    "KhoiLuongKhopLenh": "Volume",
    "GiaTriKhopLenh": "Value",
    "KLThoaThuan": "Vol_Agree",
    "GtThoaThuan": "Val_Agree",
}

HNX30 = [
     "BVS", "CAP", "CEO", "DHT", "DP3", "DTD", "DVM", "DXP", "HGM", "HUT", "IDC", "IDV", "L14", "L18", "LAS", "LHC",
    "MBS", "NTP", "PLC", "PSD",
    "PVB", "PVC", "PVI", "PVS", "SHS", "SLS", "TMB", "TNG", "VC3", "VCS"
]

# ================================================

def clean_change(value: str):
    if not isinstance(value, str):
        return None, None
    m1 = re.search(r"([-+]?\d*\.?\d+)", value)
    m2 = re.search(r"\(([-+]?\d*\.?\d+)", value)
    change = float(m1.group(0)) if m1 else None
    pct    = float(m2.group(1)) if m2 else None
    return change, pct

def parse_dict_string(text: str):
    if not isinstance(text, str) or "{" not in text:
        return None
    start = text.find("{")
    dict_str = text[start:]
    try:
        return ast.literal_eval(dict_str)
    except (ValueError, SyntaxError):
        return None

def process_sheet(sheet_name: str, df: pd.DataFrame) -> pd.DataFrame:
    print(f"  → Xử lý sheet: {sheet_name} ({len(df)} dòng)")

    # Tìm cột chứa dict
    dict_col = None
    for col in df.columns:
        sample = df[col].dropna().astype(str)
        if len(sample) > 0 and sample.iloc[0].count("{") >= 1 and sample.iloc[0].count("}") >= 1:
            dict_col = col
            break
    if not dict_col:
        print("  → Không tìm thấy cột dict.")
        return pd.DataFrame()

    print(f"  → Cột dict: '{dict_col}'")

    # Parse
    df["parsed"] = df[dict_col].apply(parse_dict_string)
    valid_df = df[df["parsed"].notna()].copy()
    if valid_df.empty:
        print("  → Không có dict hợp lệ.")
        return pd.DataFrame()

    # Mở rộng dict
    json_df = pd.json_normalize(valid_df["parsed"])

    # SỬA LỖI: Dùng danh sách [df1, df2]
    left = valid_df.drop(columns=[dict_col, "parsed"], errors="ignore")
    result = pd.concat([left, json_df], axis=1)

    # Giữ cột cần thiết
    avail = [c for c in COLUMNS_TO_EXTRACT if c in result.columns]
    result = result[avail].copy()

    # Xử lý ThayDoi
    if "ThayDoi" in result.columns:
        changes = result["ThayDoi"].apply(clean_change)
        result["Change"] = changes.apply(lambda x: x[0])
        result["Change_Pct"] = changes.apply(lambda x: x[1])
        result = result.drop(columns=["ThayDoi"], errors="ignore")

    # Đổi tên
    result = result.rename(columns=COLUMN_MAPPING)

    # Chuyển Date
    if "Date" in result.columns:
        result["Date"] = pd.to_datetime(result["Date"], format="%d/%m/%Y", errors="coerce")
        result = result.sort_values("Date").reset_index(drop=True)

    print(f"  → Hoàn tất: {len(result)} dòng")
    return result

# ================================================
def main():
    if not INPUT_FILE.exists():
        print(f"Không tìm thấy file: {INPUT_FILE}")
        return

    print("="*70)
    print("TÁCH & CLEAN DATA – 30 MÃ CỔ PHIẾU HNX30")
    print("="*70)

    xls = pd.ExcelFile(INPUT_FILE, engine="openpyxl")
    valid_sheets = [s for s in xls.sheet_names if s in HNX30]
    print(f"Tìm thấy {len(valid_sheets)}/ 30 MÃ CỔ PHIẾU HNX30\n")

    # Danh sách lưu sheet đã ghi
    written_sheets = []

    with pd.ExcelWriter(OUTPUT_FILE, engine="openpyxl") as writer:
        for sheet in valid_sheets:
            df = pd.read_excel(xls, sheet_name=sheet)
            cleaned = process_sheet(sheet, df)

            if not cleaned.empty:
                cleaned.to_excel(writer, sheet_name=sheet, index=False)
                written_sheets.append(sheet)
            else:
                # Vẫn tạo sheet thông báo
                pd.DataFrame({"Thông báo": ["Không có dữ liệu hợp lệ"]}).to_excel(
                    writer, sheet_name=sheet, index=False)
                written_sheets.append(sheet)

        # ĐẢM BẢO CÓ ÍT NHẤT 1 SHEET (nếu tất cả thất bại)
        if not written_sheets:
            pd.DataFrame({"Thông báo": ["Không có dữ liệu từ file đầu vào"]}).to_excel(
                writer, sheet_name="Error", index=False)

    print(f"\nHOÀN TẤT! Đã xử lý {len(written_sheets)} sheet.")
    print(f"File: {OUTPUT_FILE.resolve()}")

if __name__ == "__main__":
    main()