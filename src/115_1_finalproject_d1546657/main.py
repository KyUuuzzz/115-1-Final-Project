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
CLIENT_ID = f"py_{STUDENT_ID}"
TOPIC_DHT = f"{STUDENT_ID}/aita/esp32/dht11"



def get_int_input(prompt: str, min_value: int, max_value: int) -> int:
    """讀取並驗證指定範圍內的整數輸入。"""
    while True:
        raw_text = input(prompt).strip()
        try:
            value = int(raw_text)
        except ValueError:
            print("[提示] 請輸入有效整數。")
            continue
        if min_value <= value <= max_value:
            return value
        print(f"[提示] 請輸入 {min_value} 到 {max_value} 之間的整數。")


def get_float_input(prompt: str, min_value: float, max_value: float) -> float:
    """讀取並驗證指定範圍內的浮點數輸入。"""
    while True:
        raw_text = input(prompt).strip()
        try:
            value = float(raw_text)
        except ValueError:
            print("[提示] 請輸入有效數字。")
            continue
        if min_value <= value <= max_value:
            return value
        print(f"[提示] 請輸入 {min_value:.1f} 到 {max_value:.1f} 之間的數值。")


def get_mqtt_credentials() -> tuple[str, str] | None:
    """優先從環境變數讀取 MQTT 帳密，未設定時改用終端機輸入（避免密碼寫死）。"""
    username = os.getenv("MQTT_USER", "").strip()
    password = os.getenv("MQTT_PASS", "")
    if not username:
        username = input("請輸入 MQTT 帳號：").strip()
    if not password:
        password = getpass.getpass("請輸入 MQTT 密碼（輸入時不顯示）：")

    if not username:
        print("[警告] 未輸入 MQTT 帳號，已取消連線。")
        return None
    return username, password


def handle_new_record(record: dict, state: dict) -> None:
    """判斷告警狀態、寫入 CSV／JSON 並格式化印出單筆紀錄。"""
    status = storage.evaluate_status(
        record["temp"],
        record["hum"],
        state["temp_threshold"],
        state["hum_threshold"],
    )
    record["status"] = status
    state["records"].append(record)
    storage.append_record_csv(record, state["csv_path"])
    storage.save_records_json(state["records"], state["json_path"])

    print(
        f"[{record['timestamp']}] 學號: {record['sid']} | "
        f"溫度: {record['temp']:.1f}°C | 濕度: {record['hum']:.1f}% | 狀態: {status}"
    )


def on_connect(client, userdata, flags, reason_code, properties) -> None:
    """paho-mqtt 2.x 連線回呼：紀錄連線結果並依模式訂閱感測 Topic。"""
    if reason_code == 0:
        userdata["connect_result"] = True
        print(f"[MQTT] 已連線至 {MQTT_BROKER}:{MQTT_PORT}")
        if userdata.get("auto_subscribe"):
            client.subscribe(TOPIC_DHT, qos=1)
            print(f"[MQTT] 已訂閱：{TOPIC_DHT}")
    else:
        userdata["connect_result"] = False
        print(f"[MQTT] 連線失敗，reason_code={reason_code}")


def on_message(client, userdata, msg) -> None:
    """paho-mqtt 2.x 收到訊息回呼：解析 JSON 後存檔並印出。"""
    record = storage.parse_payload(msg.payload, default_sid=STUDENT_ID)
    if record is None:
        print(f"[警告] 收到無效 JSON，已安全略過：{msg.payload!r}")
        return
    handle_new_record(record, userdata)


def create_mqtt_client(state: dict, auto_subscribe: bool) -> mqtt.Client | None:
    """建立 TLS 加密的 paho-mqtt 2.x Client 並嘗試連線；失敗回傳 None。"""
    credentials = get_mqtt_credentials()
    if credentials is None:
        return None
    username, password = credentials

    state["auto_subscribe"] = auto_subscribe
    state["connect_result"] = None
    client = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
        client_id=CLIENT_ID,
        userdata=state,
    )
    client.on_connect = on_connect
    client.on_message = on_message
    client.username_pw_set(username, password)

    try:
        client.tls_set()
        client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
        return client
    except Exception as error:
        print(f"[錯誤] 無法連線至 MQTT Broker（請檢查網路或帳密）：{error}")
        return None


def run_mqtt_monitor(state: dict) -> None:
    """連線至 Broker 持續監測 DHT11 資料，按 Ctrl+C 返回選單。"""
    client = create_mqtt_client(state, auto_subscribe=True)
    if client is None:
        return

    client.loop_start()
    print("即時監測中，按 Ctrl+C 返回主選單...")
    try:
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        print("\n[提示] 已停止監測並返回主選單。")
    finally:
        client.loop_stop()
        client.disconnect()


def run_simulation(state: dict) -> None:
    """離線模擬模式：不需 ESP32 硬體即可驗證解析、告警、存檔與例外處理。"""
    print("\n模擬模式：1. 隨機產生多筆 | 2. 手動輸入單筆 | 3. 測試無效 JSON 容錯")
    choice = input("請選擇 (1/2/3)：").strip()

    if choice == "1":
        count = get_int_input("要產生幾筆模擬資料？(1–20)：", 1, 20)
        for _ in range(count):
            fake_payload = json.dumps(
                {
                    "sid": STUDENT_ID,
                    "temp": round(random.uniform(21.0, 30.0), 1),
                    "hum": round(random.uniform(45.0, 78.0), 1),
                }
            )
            record = storage.parse_payload(fake_payload, default_sid=STUDENT_ID)
            if record is not None:
                handle_new_record(record, state)
    elif choice == "2":
        temperature = get_float_input("輸入模擬溫度（-10.0–60.0°C）：", -10.0, 60.0)
        humidity = get_float_input("輸入模擬濕度（0.0–100.0%）：", 0.0, 100.0)
        fake_payload = json.dumps(
            {"sid": STUDENT_ID, "temp": temperature, "hum": humidity}
        )
        record = storage.parse_payload(fake_payload, default_sid=STUDENT_ID)
        if record is not None:
            handle_new_record(record, state)
    elif choice == "3":
        bad_payload = '{"sid": "D1546657", "temp": "oops"'
        record = storage.parse_payload(bad_payload, default_sid=STUDENT_ID)
        if record is None:
            print(f"[驗證成功] 無效資料已攔截且程式未崩潰：{bad_payload}")
    else:
        print("[提示] 無效選項，已返回主選單。")


def show_history_and_files(state: dict) -> None:
    """呼叫遞迴函式列出紀錄檔，並印出歷史溫濕度統計。"""
    files = storage.scan_data_files(storage.DATA_DIR)
    print("\n--- data/ 紀錄檔清單（遞迴掃描）---")
    if not files:
        print("目前尚無 .csv 或 .json 紀錄檔。")
    else:
        for file_path in files:
            print(f" - {file_path}（{file_path.stat().st_size} bytes）")

    stats = storage.calculate_stats(
        state["records"],
        state["temp_threshold"],
        state["hum_threshold"],
    )
    print("\n--- 歷史數據統計 ---")
    if stats is None:
        print("目前尚無可統計的紀錄，請先連線監測或執行模擬模式。")
        return

    print(f"總筆數：{stats['count']} 筆")
    print(
        f"溫度：平均 {stats['avg_temp']:.2f}°C｜"
        f"最低 {stats['min_temp']:.1f}°C｜最高 {stats['max_temp']:.1f}°C"
    )
    print(
        f"濕度：平均 {stats['avg_hum']:.2f}%｜"
        f"最低 {stats['min_hum']:.1f}%｜最高 {stats['max_hum']:.1f}%"
    )
    print(
        f"門檻（{state['temp_threshold']:.1f}°C / {state['hum_threshold']:.1f}%）"
        f"超標次數：{stats['alert_count']} 次（比例 {stats['alert_rate']:.1f}%）"
    )


def send_remote_command(state: dict) -> None:
    """發布控制指令至 ESP32 的 cmd Topic（QoS 1）。"""
    print("\n遠端指令：1. mute（靜音） | 2. unmute（解除靜音）")
    choice = input("請選擇 (1/2)：").strip()
    command_map = {"1": "mute", "2": "unmute"}
    command = command_map.get(choice)
    if command is None:
        print("[提示] 無效選項，已取消發送。")
        return

    client = create_mqtt_client(state, auto_subscribe=False)
    if client is None:
        return

    client.loop_start()
    try:
        for _ in range(30):
            if state["connect_result"] is not None:
                break
            time.sleep(0.1)
        if state["connect_result"] is not True:
            print("[錯誤] 連線驗證失敗或逾時，已取消發布。")
            return

        info = client.publish(TOPIC_CMD, payload=command, qos=1)
        info.wait_for_publish(timeout=5)
        if info.is_published():
            print(f"[MQTT] 已發布指令 '{command}' 至 {TOPIC_CMD}")
        else:
            print("[警告] 指令發布逾時，請確認網路狀態。")
    except Exception as error:
        print(f"[錯誤] 發布指令失敗：{error}")
    finally:
        client.loop_stop()
        client.disconnect()


def update_thresholds(state: dict) -> None:
    """透過互動輸入更新本機判定的溫濕度告警門檻。"""
    state["temp_threshold"] = get_float_input("新的溫度門檻（0.0–50.0°C）：", 0.0, 50.0)
    state["hum_threshold"] = get_float_input("新的濕度門檻（0.0–100.0%）：", 0.0, 100.0)
    print(
        f"[完成] 門檻已更新：溫度 {state['temp_threshold']:.1f}°C / "
        f"濕度 {state['hum_threshold']:.1f}%"
    )


def main() -> None:
    """主程式入口：載入歷史紀錄並顯示 CLI 功能選單。"""
    state = {
        "temp_threshold": 25.0,
        "hum_threshold": 60.0,
        "csv_path": storage.DEFAULT_CSV_PATH,
        "json_path": storage.DEFAULT_JSON_PATH,
        "records": storage.load_records_csv(storage.DEFAULT_CSV_PATH),
        "auto_subscribe": False,
        "connect_result": None,
    }

    menu_actions = {
        "1": run_mqtt_monitor,
        "2": run_simulation,
        "3": show_history_and_files,
        "4": send_remote_command,
        "5": update_thresholds,
    }

    while True:
        print("\n=== D1546657 溫濕度監測系統（電腦端）===")
        print(
            f"目前門檻：溫度 >= {state['temp_threshold']:.1f}°C / "
            f"濕度 >= {state['hum_threshold']:.1f}%｜已載入 {len(state['records'])} 筆紀錄"
        )
        print("1. 連線 MQTT 即時監測與存檔")
        print("2. 模擬測試模式（無硬體可測）")
        print("3. 查詢歷史統計與掃描紀錄檔")
        print("4. 遠端控制 ESP32 蜂鳴器（mute / unmute）")
        print("5. 修改告警門檻")
        print("0. 離開")

        try:
            choice = input("請選擇功能：").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n已離開程式。")
            break

        if choice == "0":
            print("已離開程式。")
            break

        action = menu_actions.get(choice)
        if action is None:
            print("[提示] 請輸入 0 到 5 之間的選項。")
            continue
        action(state)


if __name__ == "__main__":
    main()