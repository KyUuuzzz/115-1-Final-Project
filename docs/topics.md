Topic規劃:
| `D1546657/aita/esp32/dht11` | ESP32 -> Broker -> Node-RED / Python | `{"sid": "D1546657", "temp": 26, "hum": 65}` | 0 | 否 | 正常每 5 秒上報一次溫濕度（告警閃燈與鳴叫時約 9 秒一輪） |
| `D1546657/aita/esp32/cmd` | Node-RED / Python -> Broker -> ESP32 | `mute`、`buzzer_off`、`unmute`、`buzzer_on` | 發布端 1 / 訂閱端 0（註） | 否 | 遠端靜音或解除靜音蜂鳴器 |

設計理由:
為什麼選這個 QoS?
`dht11`（QoS 0）：溫濕度為週期性回報，偶爾漏掉一筆在數秒後就會被新讀數覆蓋，且QoS 0不需往返確認、最省電與頻寬。
`cmd`（QoS 1）：遠端靜音指令漏掉會導致蜂鳴器無法即時關閉，而重複執行 `mute` 或 `unmute` 不會產生副作用，因此發布端採 QoS 1 最合適；ESP32 端若受限於 `umqtt.simple` 預設仍維持 QoS 0 接收。

為什麼不開啟Retain?
`dht11`：即時環境數值若設為 Retain，重連或新開 Dashboard 時會先收到離線前的舊讀數，容易誤判目前溫濕度狀態。
`cmd`：若將 `mute` 設為 Retain，ESP32 重開機後會立刻被舊指令強制靜音，反而遮蔽真正的異常告警。
斷線時會發生什麼事?
兩端未設定遺囑訊息（LWT）且未開啟 Retain 狀態，因此 ESP32 斷電或斷線後，Node-RED 與電腦端只會「停止收到新封包」，不會自動跳出離線標籤。
QoS 0 訊息在斷線期間直接丟棄、不會由 Broker 暫存補送。

失效處理策略:
Wi-Fi 斷線:`wifi_connect()` 最多重試 20 次（每次間隔 0.5 秒，最長約 10 秒）；連不上會回傳 `False` 不卡死迴圈，並持續執行本地 DHT11 讀值與 LED／蜂鳴器告警。若本來已連線則直接沿用，不重複拆線。 |
Broker 連不上或中途斷線:`mqtt_connect()`、`publish()` 與 `check_msg()` 皆包在 `try/except` 內；發生例外時安全 `disconnect()` 並將 `client` 設為 `None`，待下一輪迴圈自動重連，本地告警照常運作、輸出改印 `Offline data`。 |
DHT11 讀到 `None` 或拋出 `OSError`: 立即將蜂鳴器 `duty` 歸 `0`、關閉 RGB LED（避免警報卡在發聲狀態），印出錯誤訊息後等待 2 秒再跳入下一輪重試，不讓程式崩潰。 |
手動停止程式（`Ctrl+C`） :透過 `finally` 區塊統一關閉蜂鳴器、熄滅三色 LED 並中斷 MQTT 連線。 |
