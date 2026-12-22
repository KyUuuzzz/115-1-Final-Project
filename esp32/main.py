import network, time, json, dht
from machine import Pin, PWM
from umqtt.simple import MQTTClient
import wifi_config

STUDENT_ID = wifi_config.STUDENT_ID
WIFI_SSID = wifi_config.WIFI_SSID
WIFI_PASS = wifi_config.WIFI_PASS
MQTT_BROKER = wifi_config.MQTT_BROKER
MQTT_PORT = wifi_config.MQTT_PORT
MQTT_USER = wifi_config.MQTT_USER
MQTT_PASS = wifi_config.MQTT_PASS

CLIENT_ID = f'esp32_{STUDENT_ID}'.encode()
TOPIC = f'{STUDENT_ID}/aita/esp32/dht11'.encode()
TOPIC_CMD = f'{STUDENT_ID}/aita/esp32/cmd'.encode()

DHT_PIN = 4
INTERVAL = 5

sensor = dht.DHT11(Pin(DHT_PIN))
is_muted = False


def wifi_connect():
    station = network.WLAN(network.STA_IF)
    if station.isconnected():
        return True

    wifi_status = False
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
        print('Wi-Fi connected:', station.ifconfig()[0])
    else:
        print('Wi-Fi connect failed')
    return wifi_status


def on_message(topic, msg):
    global is_muted
    try:
        topic_text = topic.decode()
        cmd = msg.decode().strip().lower()
    except Exception as e:
        print('MQTT decode error:', e)
        return

    print('Command received:', topic_text, cmd)
    if cmd in ('mute', 'buzzer_off'):
        is_muted = True
        buzzer.duty(0)
    elif cmd in ('unmute', 'buzzer_on'):
        is_muted = False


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
    c.set_callback(on_message)
    c.connect()
    c.subscribe(TOPIC_CMD)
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
    elif t >= 25:
        for _ in range(5):
            r.value(1)
            g.value(1)
            time.sleep(0.2)
            r.value(0)
            g.value(0)
            time.sleep(0.2)
        r.value(1)
        g.value(1)
    elif h >= 60:
        for _ in range(5):
            b.value(1)
            time.sleep(0.2)
            b.value(0)
            time.sleep(0.2)
        b.value(1)
    else:
        g.value(1)


buzzer = PWM(Pin(25), freq=1000, duty=0)


def Buzzer(t, h):
    if is_muted:
        buzzer.duty(0)
        return

    if t >= 25 and h >= 60:
        buzzer.freq(493)
        for _ in range(5):
            buzzer.duty(512)
            time.sleep(0.2)
            buzzer.duty(0)
            time.sleep(0.2)
    elif t >= 25:
        buzzer.freq(349)
        for _ in range(5):
            buzzer.duty(512)
            time.sleep(0.2)
            buzzer.duty(0)
            time.sleep(0.2)
    elif h >= 60:
        buzzer.freq(261)
        for _ in range(5):
            buzzer.duty(512)
            time.sleep(0.2)
            buzzer.duty(0)
            time.sleep(0.2)
    else:
        buzzer.duty(0)


def main():
    client = None

    try:
        while True:
            if client is None and wifi_connect():
                try:
                    client = mqtt_connect()
                except Exception as e:
                    print('MQTT connect failed:', e)
                    client = None

            try:
                sensor.measure()
                t = sensor.temperature()
                h = sensor.humidity()
            except OSError as e:
                print('Sensor read error:', e)
                buzzer.duty(0)
                r.value(0)
                g.value(0)
                b.value(0)
                time.sleep(2)
                continue

            if t is None or h is None:
                print('Sensor returned None')
                buzzer.duty(0)
                r.value(0)
                g.value(0)
                b.value(0)
                time.sleep(2)
                continue

            led(t, h)
            Buzzer(t, h)

            payload = json.dumps(
                {'sid': STUDENT_ID, 'temp': t, 'hum': h}
            )
            if client is not None:
                try:
                    client.publish(TOPIC, payload)
                    print('Published:', payload)
                except OSError as e:
                    print('MQTT error, reconnecting:', e)
                    try:
                        client.disconnect()
                    except Exception:
                        pass
                    client = None
            else:
                print('Offline data:', payload)

            for _ in range(INTERVAL * 2):
                if client is not None:
                    try:
                        client.check_msg()
                    except OSError as e:
                        print('MQTT check_msg error:', e)
                        try:
                            client.disconnect()
                        except Exception:
                            pass
                        client = None
                time.sleep(0.5)
    except KeyboardInterrupt:
        print('Program stopped')
    finally:
        buzzer.duty(0)
        r.value(0)
        g.value(0)
        b.value(0)
        if client is not None:
            try:
                client.disconnect()
            except Exception:
                pass


if __name__ == '__main__':
    main()