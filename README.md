1.專題名稱:叫我開冷氣。　說明：溫溼度感測與LED反饋

2.解決情境:我的宿舍房間在背風側，所以房間常常在天氣變化時悶熱，但人體感受環境溫溼度變化大概需要數十分種到數小時不等，如果使用機器偵測，就可以更快發現變化，減少身體負擔(高溫或變天可能帶來疲勞、心血管與呼吸道壓力)

3.硬體清單:ESP32開發板 * 1、 DHT11 * 1 、 全彩LED * 1 、 220Ω電阻 *3 、 麵包板 * 1 、 杜邦線 * 9 、 USB 供電線5V * 1 

  接線表:| 元件 | 元件腳位 | ESP32 腳位 | 工作電壓 | 

        | DHT11 | VCC / GND | 3V3 / GND | 3.3V 
        | DHT11 | DATA | GPIO4 | 3.3V  
        | 全彩 RGB LED | R | GPIO23 | 3.3V | 串聯 220 Ω 電阻 |
        | 全彩 RGB LED | G | GPIO22 | 3.3V | 串聯 220 Ω 電阻 |
        | 全彩 RGB LED | B | GPIO21 | 3.3V | 串聯 220 Ω 電阻 |
        | 全彩 RGB LED | 共用腳 | GND（共陰極） | 3.3V |
        | 供電 | USB 埠 | USB 5V | 5V | 3.3V |

4.系統架構圖:![alt text](docs/architecture.png)裝置爆炸圖:![alt text](docs/exploded_view.png)

5.Topic規劃:| `D1546657/aita/esp32/dht11` | ESP32 -> Broker -> Node-RED / Python | `{ "temp": 26, "hum": 65}` | 0 | 否 | 正常每 5 秒上報一次溫濕度|

6.安裝與執行步驟:git clone <GitHubRepo網址> -> uv sync-> uv run src/main.py -> 將 esp32/wifi_config.example.py 複製一份並重新命名為 wifi_config.py，並填入自身資訊->開啟 Thonny，將 esp32/wifi_config.py 與 esp32/main.py 一併存到 ESP32 開發板-> 啟動 Node-RED 並開啟編輯頁面->匯入flow.json->部署確認 mqtt in 節點下方顯示綠燈->瀏覽器前往 http://localhost:1880/ui，即可查看即時溫濕度儀表

7.已知問題及未來工作:麵包板接點鬆動：插孔內金屬彈片彈性疲乏，線材輕微晃動易造成 `DHT11` 接觸不良並觸發 `[Errno 116] ETIMEDOUT` 讀取逾時。目前程式已透過 `try...except OSError` 略過異常讀值並等待2秒重試，避免主程式中斷 感測精度限制**：`DHT11` 僅輸出整數溫濕度值且反應速度有限，偵測細微環境變化時精細度較低

8.參考資料與AI使用聲明:韌體重構與除錯、文件與簡報草稿