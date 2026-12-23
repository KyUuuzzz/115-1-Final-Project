import network, time, json, dht
from machine import Pin
from umqtt.simple import MQTTClient
import wifi_config

STUDENT_ID = wifi_config.STUDENT_ID
WIFI_SSID = wifi_config.WIFI_SSID
WIFI_PASS = wifi_config.WIFI_PASS
MQTT_BROKER = wifi_config.MQTT_BROKER
MQTT_PORT = wifi_config.MQTT_PORT
MQTT_USER = wifi_config.MQTT_USER
MQTT_PASS = wifi_config.MQTT_PASS

CLIENT_ID = STUDENT_ID.encode()
TOPIC = f'{STUDENT_ID}/aita/esp32/dht11'.encode()

DHT_PIN = 4
INTERVAL = 5

sensor = dht.DHT11(Pin(DHT_PIN))

def wifi_connect():
    wifi_status = False
    station = network.WLAN(network.STA_IF)
    station.active(False)
    time.sleep(1)

    station.active(True)
    station.connect(WIFI_SSID, WIFI_PASS)

    for _ in range(20):
        if station.isconnected():
            wifi_status = True
            break
        time.sleep(0.5)
    if wifi_status:
        print('s')
    else:
        print('f')


def mqtt_connect():
    c = MQTTClient(
        CLIENT_ID,
        MQTT_BROKER,
        port=MQTT_PORT,
        user=MQTT_USER,
        password=MQTT_PASS,
        keepalive=100,
        ssl=True,
        ssl_params={'server_hostname': MQTT_BROKER},
    )
    c.connect()
    print('MQTT connected:', MQTT_BROKER)
    return c


r = Pin(23, Pin.OUT)
g = Pin(22, Pin.OUT)
b = Pin(21, Pin.OUT)

def led(t, h):
    r.value(0)
    g.value(0)
    b.value(0)
    if t >= 25 and h >= 60:
        for _ in range(5):
            r.value(1)
            time.sleep(0.2)
            r.value(0)
            time.sleep(0.2)
        r.value(1)
    elif t > 25:
        for _ in range(5):
            r.value(1)
            g.value(1)
            time.sleep(0.2)
            r.value(0)
            g.value(0)
            time.sleep(0.2)
        r.value(1)
        g.value(1)
    elif h > 60:
        for _ in range(5):
            b.value(1)
            time.sleep(0.2)
            b.value(0)
            time.sleep(0.2)
        b.value(1)


def main():
    wifi_connect()
    client = mqtt_connect()

    while True:
        # 1. Read sensors
        try:
            sensor.measure()
            t = sensor.temperature()
            h = sensor.humidity()
            led(t, h)
        except OSError as e:
            print('Sensor read error:', e)
            time.sleep(2)
            continue

        # 2. Publish
        payload = json.dumps(
            {'temp': t, 'hum': h}
        )
        try:
            client.publish(TOPIC, payload)
            print('Published:', payload)
        except OSError as e:
            print('MQTT error, reconnecting:', e)
            try:
                client.disconnect()
            except Exception:
                pass
            time.sleep(5)
            try:
                wifi_connect()
                client = mqtt_connect()
            except Exception as e2:
                print('Reconnect failed:', e2)

        time.sleep(INTERVAL)


if __name__ == '__main__':
    main()