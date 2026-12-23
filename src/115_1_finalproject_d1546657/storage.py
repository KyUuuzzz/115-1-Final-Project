import csv
import json
from datetime import datetime
from pathlib import Path

DATA_DIR = Path("data")
DEFAULT_CSV_PATH = DATA_DIR / "records.csv"
DEFAULT_JSON_PATH = DATA_DIR / "records.json"
CSV_FIELDS = ["timestamp", "sid", "temp", "hum", "status"]


def parse_payload(raw_payload: str | bytes, default_sid: str = "D1546657") -> dict | None:
    """解析 MQTT 收到的 JSON 字串或 bytes，回傳單筆感測 dict；格式錯誤時回傳 None。"""
    try:
        text = raw_payload.decode("utf-8") if isinstance(raw_payload, bytes) else str(raw_payload)
        data = json.loads(text)
        if not isinstance(data, dict):
            return None

        raw_temp = data.get("temp")
        raw_hum = data.get("hum")
        if raw_temp is None or raw_hum is None:
            return None
        if isinstance(raw_temp, bool) or isinstance(raw_hum, bool):
            return None

        temperature = float(raw_temp)
        humidity = float(raw_hum)
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
        return None

    return {
        "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sid": str(data.get("sid", default_sid)),
        "temp": temperature,
        "hum": humidity,
    }


def evaluate_status(
    temperature: float,
    humidity: float,
    temp_threshold: float = 25.0,
    hum_threshold: float = 60.0,
) -> str:
    """依溫濕度門檻判斷告警狀態（規則與 ESP32 一致），回傳狀態字串。"""
    temp_high = temperature >= temp_threshold
    hum_high = humidity >= hum_threshold

    if temp_high and hum_high:
        return "溫濕度皆超標（紅燈）"
    if temp_high:
        return "僅溫度超標（黃燈）"
    if hum_high:
        return "僅濕度超標（藍燈）"
    return "正常（綠燈）"


def append_record_csv(record: dict, csv_path: Path = DEFAULT_CSV_PATH) -> bool:
    """將單筆感測紀錄附加寫入 CSV 檔，成功回傳 True、失敗回傳 False。"""
    try:
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        write_header = not csv_path.exists() or csv_path.stat().st_size == 0
        with open(csv_path, mode="a", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=CSV_FIELDS, extrasaction="ignore")
            if write_header:
                writer.writeheader()
            writer.writerow(record)
        return True
    except OSError as error:
        print(f"[錯誤] 寫入 CSV 失敗：{error}")
        return False


def save_records_json(records: list[dict], json_path: Path = DEFAULT_JSON_PATH) -> bool:
    """將歷史感測紀錄清單寫入 JSON 檔，成功回傳 True、失敗回傳 False。"""
    try:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        with open(json_path, mode="w", encoding="utf-8") as file:
            json.dump(records, file, ensure_ascii=False, indent=2)
        return True
    except OSError as error:
        print(f"[錯誤] 寫入 JSON 失敗：{error}")
        return False


def load_records_csv(csv_path: Path = DEFAULT_CSV_PATH) -> list[dict]:
    """從 CSV 檔讀取歷史紀錄並轉為 list[dict]；檔案不存在或內容異常時安全回傳。"""
    records: list[dict] = []
    if not csv_path.exists():
        return records

    try:
        with open(csv_path, mode="r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            for row in reader:
                try:
                    records.append(
                        {
                            "timestamp": row["timestamp"],
                            "sid": row["sid"],
                            "temp": float(row["temp"]),
                            "hum": float(row["hum"]),
                            "status": row.get("status", "未分類"),
                        }
                    )
                except (KeyError, TypeError, ValueError):
                    continue
    except OSError as error:
        print(f"[錯誤] 讀取 CSV 失敗：{error}")
    return records


def calculate_stats(
    records: list[dict],
    temp_threshold: float = 25.0,
    hum_threshold: float = 60.0,
) -> dict | None:
    """使用迴圈統計歷史紀錄的筆數、平均／極值與超標比例；無資料時回傳 None。"""
    if not records:
        return None

    total_temp = 0.0
    total_hum = 0.0
    max_temp = records[0]["temp"]
    min_temp = records[0]["temp"]
    max_hum = records[0]["hum"]
    min_hum = records[0]["hum"]
    alert_count = 0

    for item in records:
        temperature = item["temp"]
        humidity = item["hum"]
        total_temp += temperature
        total_hum += humidity
        max_temp = max(max_temp, temperature)
        min_temp = min(min_temp, temperature)
        max_hum = max(max_hum, humidity)
        min_hum = min(min_hum, humidity)
        if temperature >= temp_threshold or humidity >= hum_threshold:
            alert_count += 1

    count = len(records)
    return {
        "count": count,
        "avg_temp": total_temp / count,
        "min_temp": min_temp,
        "max_temp": max_temp,
        "avg_hum": total_hum / count,
        "min_hum": min_hum,
        "max_hum": max_hum,
        "alert_count": alert_count,
        "alert_rate": (alert_count / count) * 100.0,
    }


def scan_data_files(
    directory: Path = DATA_DIR,
    extensions: tuple[str, ...] = (".csv", ".json"),
) -> list[Path]:
    """遞迴掃描資料夾及其子資料夾，回傳所有符合副檔名的紀錄檔路徑。"""
    # 終止條件 1：資料夾不存在或不是目錄
    if not directory.exists() or not directory.is_dir():
        return []

    matched_files: list[Path] = []
    try:
        entries = sorted(directory.iterdir())
    except OSError as error:
        print(f"[警告] 無法讀取目錄 {directory}：{error}")
        return matched_files

    for entry in entries:
        # 終止條件 2：遇到檔案就檢查副檔名，不再往下遞迴
        if entry.is_file() and entry.suffix.lower() in extensions:
            matched_files.append(entry)
        elif entry.is_dir():
            matched_files.extend(scan_data_files(entry, extensions))

    # 終止條件 3：目錄內項目全部走訪完畢
    return matched_files


if __name__ == "__main__":
    sample = parse_payload('{"sid":"D1546657","temp":27.5,"hum":68}')
    assert sample is not None
    assert evaluate_status(sample["temp"], sample["hum"]) == "溫濕度皆超標（紅燈）"
    print("storage 模組基本檢查通過：", sample)