import csv
import json
from datetime import datetime
from pathlib import Path

DATA_DIR = Path("data")
DEFAULT_CSV_PATH = DATA_DIR / "records.csv"
DEFAULT_JSON_PATH = DATA_DIR / "records.json"
CSV_FIELDS = ["timestamp", "sid", "temp", "hum", "status"]


def parse_payload(raw_payload, default_sid="D1546657"):
    """解析 MQTT JSON 字串或 bytes；格式錯誤回傳 None。"""
    try:
        data = json.loads(raw_payload)
        if not isinstance(data, dict):
            return None
        raw_t, raw_h = data.get("temp"), data.get("hum")
        if any(v is None or isinstance(v, bool) for v in (raw_t, raw_h)):
            return None
        return {
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "sid": str(data.get("sid", default_sid)),
            "temp": float(raw_t),
            "hum": float(raw_h),
        }
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError, ValueError):
        return None


def evaluate_status(temperature, humidity, temp_threshold=25.0, hum_threshold=60.0):
    """依溫濕度門檻判斷告警狀態（規則與 ESP32 一致）。"""
    temp_high = temperature >= temp_threshold
    hum_high = humidity >= hum_threshold
    if temp_high and hum_high:
        return "溫濕度皆超標（紅燈）"
    if temp_high:
        return "僅溫度超標（黃燈）"
    if hum_high:
        return "僅濕度超標（藍燈）"
    return "正常（綠燈）"


def append_record_csv(record, csv_path=DEFAULT_CSV_PATH):
    """將單筆紀錄附加寫入 CSV 檔。"""
    try:
        csv_path.parent.mkdir(parents=True, exist_ok=True)
        is_empty = not csv_path.exists() or csv_path.stat().st_size == 0
        with open(csv_path, "a", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
            if is_empty:
                writer.writeheader()
            writer.writerow(record)
        return True
    except OSError as err:
        print(f"[錯誤] 寫入 CSV 失敗：{err}")
        return False


def save_records_json(records, json_path=DEFAULT_JSON_PATH):
    """將所有紀錄寫入 JSON 檔。"""
    try:
        json_path.parent.mkdir(parents=True, exist_ok=True)
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(records, f, ensure_ascii=False, indent=2)
        return True
    except OSError as err:
        print(f"[錯誤] 寫入 JSON 失敗：{err}")
        return False


def load_records_csv(csv_path=DEFAULT_CSV_PATH):
    """讀取歷史 CSV 紀錄，異常列自動略過。"""
    if not csv_path.exists():
        return []
    records = []
    try:
        with open(csv_path, "r", encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                try:
                    records.append({
                        "timestamp": row["timestamp"],
                        "sid": row["sid"],
                        "temp": float(row["temp"]),
                        "hum": float(row["hum"]),
                        "status": row.get("status", "未分類"),
                    })
                except (KeyError, TypeError, ValueError):
                    continue
    except OSError as err:
        print(f"[錯誤] 讀取 CSV 失敗：{err}")
    return records


def calculate_stats(records, temp_threshold=25.0, hum_threshold=60.0):
    """統計筆數、平均／極值與超標比例；無資料回傳 None。"""
    if not records:
        return None
    temps = [r["temp"] for r in records]
    hums = [r["hum"] for r in records]
    alerts = sum(
        t >= temp_threshold or h >= hum_threshold
        for t, h in zip(temps, hums)
    )
    count = len(records)
    return {
        "count": count,
        "avg_temp": sum(temps) / count,
        "min_temp": min(temps),
        "max_temp": max(temps),
        "avg_hum": sum(hums) / count,
        "min_hum": min(hums),
        "max_hum": max(hums),
        "alert_count": alerts,
        "alert_rate": (alerts / count) * 100.0,
    }


def scan_data_files(directory=DATA_DIR, extensions=(".csv", ".json")):
    """遞迴掃描資料夾內符合副檔名的紀錄檔。"""
    if not directory.is_dir():
        return []
    files = []
    try:
        for entry in sorted(directory.iterdir()):
            if entry.is_dir():
                files.extend(scan_data_files(entry, extensions))
            elif entry.is_file() and entry.suffix.lower() in extensions:
                files.append(entry)
    except OSError as err:
        print(f"[警告] 無法讀取目錄 {directory}：{err}")
    return files


if __name__ == "__main__":
    sample = parse_payload('{"sid":"D1546657","temp":27.5,"hum":68}')
    assert sample and evaluate_status(sample["temp"], sample["hum"]) == "溫濕度皆超標（紅燈）"
    print("storage 模組基本檢查通過：", sample)