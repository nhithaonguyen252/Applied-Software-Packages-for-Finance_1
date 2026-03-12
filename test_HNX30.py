import requests
import json
import time
import pandas as pd
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Dict, Optional
from pathlib import Path

# ==================== CẤU HÌNH ====================
HNX30 = [
    "BVS", "CAP", "CEO", "DHT", "DP3", "DTD", "DVM", "DXP", "HGM", "HUT", "IDC", "IDV", "L14", "L18", "LAS", "LHC",
    "MBS", "NTP", "PLC", "PSD",
    "PVB", "PVC", "PVI", "PVS", "SHS", "SLS", "TMB", "TNG", "VC3", "VCS"

]
API_URL = "https://cafef.vn/du-lieu/Ajax/PageNew/DataHistory/PriceHistory.ashx"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Referer": "https://cafef.vn/",
    "X-Requested-With": "XMLHttpRequest"
}

EXCEL_FILE = Path("HNX30_Lichsu.xlsx")

MAX_WORKERS = 8


# ================================================

def get_price_history(symbol: str, retries: int = 3) -> Optional[pd.DataFrame]:
    params = {
        "Symbol": symbol,
        "StartDate": "",
        "EndDate": "",
        "PageIndex": 1,
        "PageSize": 10000
    }

    for attempt in range(retries):
        try:
            response = requests.get(API_URL, params=params, headers=HEADERS, timeout=15)
            if response.status_code != 200:
                print(f"  → {symbol}: HTTP {response.status_code}")
                continue

            try:
                raw_data = response.json()
                data_list = raw_data.get("Data", [])
                if not data_list:
                    print(f"  → {symbol}: Không có dữ liệu")
                    return None
            except json.JSONDecodeError:
                print(f"  → {symbol}: Lỗi JSON")
                continue

            # Tạo DataFrame
            df = pd.DataFrame(data_list)
            if df.empty:
                print(f"  → {symbol}: DataFrame rỗng")
                return None

            # Thêm cột Symbol
            df["Symbol"] = symbol

            # Đổi tên cột (chỉ khi tồn tại)
            rename_map = {}
            if "Ngay" in df.columns:
                rename_map["Ngay"] = "Date"
            if "GiaDieuChinh" in df.columns:
                rename_map["GiaDieuChinh"] = "Close_Adj"
            if "GiaDongCua" in df.columns:
                rename_map["GiaDongCua"] = "Close"
            if "ThayDoi" in df.columns:
                rename_map["ThayDoi"] = "Change"
            if "PhanTramThayDoi" in df.columns:
                rename_map["PhanTramThayDoi"] = "Change_Pct"
            if "KLGD" in df.columns:
                rename_map["KLGD"] = "Volume"
            if "GiaMoCua" in df.columns:
                rename_map["GiaMoCua"] = "Open"
            if "GiaCaoNhat" in df.columns:
                rename_map["GiaCaoNhat"] = "High"
            if "GiaThapNhat" in df.columns:
                rename_map["GiaThapNhat"] = "Low"

            df = df.rename(columns=rename_map)

            # Chuyển Date sang datetime (nếu có)
            if "Date" in df.columns:
                df["Date"] = pd.to_datetime(df["Date"], format="%d/%m/%Y", errors="coerce")

            print(f"  → {symbol}: {len(df)} dòng")
            return df

        except requests.exceptions.RequestException as e:
            print(f"  → {symbol}: Lỗi kết nối ({attempt + 1}/{retries}): {e}")

        if attempt < retries - 1:
            time.sleep(2)

    print(f"  → {symbol}: Thất bại sau {retries} lần")
    return None


def save_to_excel(all_data: Dict[str, pd.DataFrame]):
    if not all_data:
        print("Không có dữ liệu để lưu! Tạo file Excel mẫu...")
        # Tạo file rỗng với 1 sheet thông báo
        empty_df = pd.DataFrame({"Thông báo": ["Không có dữ liệu từ API"]})
        with pd.ExcelWriter(EXCEL_FILE, engine="openpyxl") as writer:
            empty_df.to_excel(writer, sheet_name="Thông_báo", index=False)
        print(f"Đã tạo file: {EXCEL_FILE}")
        return

    print(f"\nĐang lưu {len(all_data)} mã vào Excel...")

    with pd.ExcelWriter(EXCEL_FILE, engine="openpyxl") as writer:
        for symbol, df in all_data.items():
            if df is None or df.empty:
                continue
            # Sort nếu có cột Date
            if "Date" in df.columns and not df["Date"].isna().all():
                df = df.sort_values("Date").reset_index(drop=True)
            else:
                df = df.reset_index(drop=True)
            # Tên sheet an toàn
            sheet_name = str(symbol)[:31].replace("/", "_")
            df.to_excel(writer, sheet_name=sheet_name, index=False)

    print(f"Đã lưu thành công: {EXCEL_FILE.resolve()}")


def main():
    print("=" * 70)
    print("LẤY DỮ LIỆU LỊCH SỬ GIÁ HNX30 → LƯU RA EXCEL")
    print("=" * 70)

    all_data = {}
    failed = []

    print(f"Đang lấy dữ liệu cho {len(HNX30)} mã (song song {MAX_WORKERS} luồng)...\n")

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
        futures = {executor.submit(get_price_history, s): s for s in HNX30}
        for future in as_completed(futures):
            symbol = futures[future]
            df = future.result()
            if df is not None:
                all_data[symbol] = df
            else:
                failed.append(symbol)

    print("\n" + "=" * 70)
    print(f"HOÀN TẤT: {len(all_data)}/{len(HNX30)} mã thành công")
    if failed:
        print(f"Thất bại: {', '.join(failed)}")
    print("=" * 70)

    save_to_excel(all_data)


# ================================================
if __name__ == "__main__":
    start = time.time()
    main()
    print(f"\nThời gian chạy: {time.time() - start:.2f} giây")