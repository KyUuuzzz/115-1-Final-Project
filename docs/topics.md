Topic規劃:
| `D1546657/aita/esp32/dht11` | ESP32 -> Broker -> Node-RED / Python | `{ "temp": 26, "hum": 65}` | 0 | 否 | 正常每 5 秒上報一次溫濕度|

設計理由:
為什麼選這個 QoS?
`dht11`（QoS 0）：溫濕度為週期性回報，偶爾漏掉一筆在數秒後就會被新讀數覆蓋，且QoS 0不需往返確認、最省電與頻寬。

為什麼不開啟Retain?
`dht11`：即時環境數值若設為 Retain，重連或新開 Dashboard 時會先收到離線前的舊讀數，容易誤判目前溫濕度狀態。

斷線時會發生什麼事?
兩端未設定遺囑訊息（LWT）且未開啟 Retain 狀態，因此 ESP32 斷電或斷線後，Node-RED 與電腦端只會「停止收到新封包」，不會自動跳出離線標籤。
QoS 0 訊息在斷線期間直接丟棄、不會由 Broker 暫存補送。

失效處理策略:
Wi-Fi 斷線:`wifi_connect()` 最多重試 20 次（每次間隔 0.5 秒，最長約 10 秒）；連不上會回傳 `False` 不卡死迴圈，並持續執行本地 DHT11 讀值與LED警告。若本來已連線則直接沿用，不重複拆線。 |
Broker 連不上或中途斷線:`mqtt_connect()`、`publish()` 與 `check_msg()` 皆包在 `try/except` 內；發生例外時安全 `disconnect()` 並將 `client` 設為 `None`，待下一輪迴圈自動重連，本地告警照常運作、輸出改印 `Offline data`。 |
DHT11 讀到 `None` 或拋出 `OSError`: 印出錯誤訊息後等待 2 秒再跳入下一輪重試，不讓程式崩潰。 |
手動停止程式（`Ctrl+C`） :透過 `finally` 區塊統一關閉、熄滅三色 LED 並中斷 MQTT 連線。 |
