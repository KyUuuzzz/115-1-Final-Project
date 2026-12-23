import getpass
import json
import os
import random
import time

import paho.mqtt.client as mqtt

import storage

STUDENT_ID = "D1546657"
MQTT_BROKER = "mqtt.clearsky.idv.tw"
MQTT_PORT = 8883
TOPIC_DHT = f"{STUDENT_ID}/aita/esp32/dht11"


def get_number(prompt, min_val, max_val, is_int=False):
    """讀取並驗證指定範圍內的數字。"""
    while True:
        try:
            value = int(input(prompt)) if is_int else float(input(prompt))
            if min_val <= value <= max_val:
                return value
            print(f"請輸入 {min_val} 到 {max_val} 之間的數值。")
        except ValueError:
            print("請輸入有效數字。")


def save_and_print(record, state):
    """判斷告警狀態、寫入 CSV／JSON 並印出紀錄。"""
    status = storage.evaluate_status(
        record["temp"], record["hum"], state["temp_limit"], state["hum_limit"]
    )
    record["status"] = status
    state["records"].append(record)
    storage.append_record_csv(record, storage.DEFAULT_CSV_PATH)
    storage.save_records_json(state["records"], storage.DEFAULT_JSON_PATH)

    print(
        f"[{record['timestamp']}] {record['sid']} | "
        f"溫度 {record['temp']:.1f}°C | 濕度 {record['hum']:.1f}% | {status}"
    )


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.subscribe(TOPIC_DHT, qos=1)
        print(f"[MQTT] 已連線並訂閱：{TOPIC_DHT}")
    else:
        print(f"[MQTT] 連線失敗，reason_code={reason_code}")


def on_message(client, userdata, msg):
    record = storage.parse_payload(msg.payload, default_sid=STUDENT_ID)
    if record is None:
        print(f"[警告] 略過無效 JSON：{msg.payload!r}")
        return
    save_and_print(record, userdata)


def run_mqtt_monitor(state):
    """連線 MQTT 持續接收 DHT11 資料，按 Ctrl+C 返回。"""
    username = os.getenv("MQTT_USER", "").strip() or input("MQTT 帳號：").strip()
    if not username:
        print("[警告] 未輸入帳號，已取消連線。")
        return
    password = os.getenv("MQTT_PASS", "") or getpass.getpass("MQTT 密碼（不顯示）：")

    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=f"py_{STUDENT_ID}",
        userdata=state,
    )
    client.on_connect = on_connect
    client.on_message = on_message
    client.username_pw_set(username, password)

    try:
        client.tls_set()
        client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    except Exception as err:
        print(f"[錯誤] 連線失敗：{err}")
        return

    client.loop_start()
    print("即時監測中，按 Ctrl+C 返回主選單...")
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n已停止監測。")
    finally:
        client.loop_stop()
        client.disconnect()


def run_simulation(state):
    """離線模擬模式（隨機／手動／無效 JSON 測試）。"""
    choice = input("\n模擬模式：1. 隨機多筆 | 2. 手動單筆 | 3. 無效 JSON 測試：").strip()

    if choice == "1":
        count = get_number("產生幾筆？(1–20)：", 1, 20, is_int=True)
        payloads = [
            json.dumps({
                "sid": STUDENT_ID,
                "temp": round(random.uniform(21.0, 30.0), 1),
                "hum": round(random.uniform(45.0, 78.0), 1),
            })
            for _ in range(count)
        ]
    elif choice == "2":
        temp = get_number("溫度（-10.0–60.0°C）：", -10.0, 60.0)
        hum = get_number("濕度（0.0–100.0%）：", 0.0, 100.0)
        payloads = [json.dumps({"sid": STUDENT_ID, "temp": temp, "hum": hum})]
    elif choice == "3":
        bad = '{"sid": "D1546657", "temp": "oops"'
        if storage.parse_payload(bad, default_sid=STUDENT_ID) is None:
            print(f"[驗證成功] 已攔截無效資料：{bad}")
        return
    else:
        print("無效選項。")
        return

    for payload in payloads:
        record = storage.parse_payload(payload, default_sid=STUDENT_ID)
        if record is not None:
            save_and_print(record, state)


def show_history(state):
    """列出紀錄檔並顯示統計結果。"""
    files = storage.scan_data_files(storage.DATA_DIR)
    print("\n--- data/ 紀錄檔 ---")
    if not files:
        print("尚無紀錄檔。")
    else:
        for path in files:
            print(f" - {path}（{path.stat().st_size} bytes）")

    stats = storage.calculate_stats(
        state["records"], state["temp_limit"], state["hum_limit"]
    )
    print("\n--- 歷史統計 ---")
    if stats is None:
        print("尚無紀錄。")
        return

    print(f"總筆數：{stats['count']} 筆")
    print(f"溫度：平均 {stats['avg_temp']:.2f}°C（{stats['min_temp']:.1f}–{stats['max_temp']:.1f}）")
    print(f"濕度：平均 {stats['avg_hum']:.2f}%（{stats['min_hum']:.1f}–{stats['max_hum']:.1f}）")
    print(f"超標：{stats['alert_count']} 次（{stats['alert_rate']:.1f}%）")


def update_thresholds(state):
    """修改告警門檻。"""
    state["temp_limit"] = get_number("新溫度門檻（0.0–50.0°C）：", 0.0, 50.0)
    state["hum_limit"] = get_number("新濕度門檻（0.0–100.0%）：", 0.0, 100.0)
    print(f"門檻已更新：{state['temp_limit']:.1f}°C / {state['hum_limit']:.1f}%")


def main():
    state = {
        "temp_limit": 25.0,
        "hum_limit": 60.0,
        "records": storage.load_records_csv(storage.DEFAULT_CSV_PATH),
    }

    while True:
        print(f"\n=== {STUDENT_ID} 溫濕度監測 ===")
        print(
            f"門檻：>={state['temp_limit']:.1f}°C / >={state['hum_limit']:.1f}%"
            f"｜已載入 {len(state['records'])} 筆"
        )
        print("1. MQTT 即時監測")
        print("2. 模擬測試")
        print("3. 歷史統計與檔案清單")
        print("4. 修改告警門檻")
        print("0. 離開")

        try:
            choice = input("請選擇：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已離開程式。")
            break

        if choice == "1":
            run_mqtt_monitor(state)
        elif choice == "2":
            run_simulation(state)
        elif choice == "3":
            show_history(state)
        elif choice == "4":
            update_thresholds(state)
        elif choice == "0":
            print("已離開程式。")
            break
        else:
            print("請輸入 0 到 4。")


if __name__ == "__main__":
    main()