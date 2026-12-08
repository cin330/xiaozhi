/*
 * comm 线程：板载 RW007 连 Wi-Fi，再用 Paho MQTT 连局域网里的 broker（照官方例程 05_iot_mqtt），
 * 每秒发一次传感器数据，收 ESP32 发来的红外命令。主题和消息格式见 spark_proto.h。
 * Wi-Fi 和 broker 断了都会自己重连，不用管。
 */
#include <paho_mqtt.h>
#include <rtthread.h>
#include <string.h>
#include <wlan_mgnt.h>

#include "app.h"
#include "app_config.h"
#include "secrets.h"

#define DBG_TAG "comm"
#define DBG_LVL DBG_INFO
#include <rtdbg.h>

static MQTTClient client;
static char client_id[32];
static rt_uint8_t send_buf[MQTT_BUF_SIZE];
static rt_uint8_t read_buf[MQTT_BUF_SIZE];
static struct rt_mutex tx_lock;

static int publish(const char* topic, const char* text, rt_bool_t retained) {
    if (!client.isconnected) {
        return -RT_ERROR;
    }
    MQTTMessage message = {0};
    message.qos = QOS0;
    message.retained = retained;
    message.payload = (void*)text;
    message.payloadlen = strlen(text);
    rt_mutex_take(&tx_lock, RT_WAITING_FOREVER);
    int rc = MQTTPublish(&client, topic, &message);
    rt_mutex_release(&tx_lock);
    return rc == PAHO_SUCCESS ? RT_EOK : -RT_ERROR;
}

void comm_send_event(const char* event, const char* ir_code) {
    char json[64];
    if (ir_code != RT_NULL) {
        rt_snprintf(json, sizeof(json), "{\"event\":\"%s\",\"code\":\"%s\"}", event, ir_code);
    } else {
        rt_snprintf(json, sizeof(json), "{\"event\":\"%s\"}", event);
    }
    if (publish(SPARK_TOPIC_EVENT, json, RT_FALSE) != RT_EOK) {
        LOG_W("event %s not sent (broker offline)", event);
    }
}

/* ESP32 发来的红外码，格式和 MCP 工具 ir_send 的 code 一样：NEC:00FF30CF */
static void on_ir_send(MQTTClient* c, MessageData* data) {
    (void)c;
    char text[16];
    size_t len = data->message->payloadlen;
    if (len >= sizeof(text)) {
        LOG_W("ir_send payload too long: %d", (int)len);
        return;
    }
    rt_memcpy(text, data->message->payload, len);
    text[len] = '\0';
    spark_ir_t ir;
    if (!spark_ir_parse(text, &ir)) {
        LOG_W("bad ir code: %s", text);
        return;
    }
    if (ir_request_send(&ir) != RT_EOK) {
        LOG_W("ir send failed: %s", text);
    }
}

/* 每次连上 broker（包括重连）都发一次保留的 "online"，盖掉上次掉线留下的遗嘱 "offline" */
static void on_online(MQTTClient* c) {
    (void)c;
    LOG_I("MQTT online");
    publish(SPARK_TOPIC_STATUS, SPARK_STATUS_ONLINE, RT_TRUE);
}

static void on_offline(MQTTClient* c) {
    (void)c;
    LOG_W("MQTT offline, reconnecting");
}

static void wifi_connect(void) {
    rt_wlan_set_mode(RT_WLAN_DEVICE_STA_NAME, RT_WLAN_STATION);
    rt_wlan_config_autoreconnect(RT_TRUE);
    while (rt_wlan_connect(SPARK_WIFI_SSID, SPARK_WIFI_PASSWORD) != RT_EOK) {
        LOG_W("wifi %s connect failed, retry in 5s", SPARK_WIFI_SSID);
        rt_thread_mdelay(5000);
    }
    /* 连上以后还要等 DHCP 拿到地址 */
    while (!rt_wlan_is_ready()) {
        rt_thread_mdelay(100);
    }
    LOG_I("wifi %s ready", SPARK_WIFI_SSID);
}

static void mqtt_start(void) {
    MQTTPacket_connectData condata = MQTTPacket_connectData_initializer;
    rt_snprintf(client_id, sizeof(client_id), "robotdog-spark-%08x", (unsigned)rt_tick_get());

    client.isconnected = 0;
    client.uri = SPARK_MQTT_URI;
    rt_memcpy(&client.condata, &condata, sizeof(condata));
    client.condata.clientID.cstring = client_id;
    client.condata.keepAliveInterval = MQTT_KEEPALIVE_S;
    client.condata.cleansession = 1;
    client.condata.username.cstring = SPARK_MQTT_USERNAME;
    client.condata.password.cstring = SPARK_MQTT_PASSWORD;

    /* 遗嘱：星火掉线后 broker 替它发保留的 "offline"，ESP32 马上就知道 */
    client.condata.willFlag = 1;
    client.condata.will.qos = QOS1;
    client.condata.will.retained = 1;
    client.condata.will.topicName.cstring = SPARK_TOPIC_STATUS;
    client.condata.will.message.cstring = SPARK_STATUS_OFFLINE;

    client.buf_size = client.readbuf_size = MQTT_BUF_SIZE;
    client.buf = send_buf;
    client.readbuf = read_buf;

    client.online_callback = on_online;
    client.offline_callback = on_offline;
    client.messageHandlers[0].topicFilter = SPARK_TOPIC_IR_SEND;
    client.messageHandlers[0].callback = on_ir_send;
    client.messageHandlers[0].qos = QOS0;

    paho_mqtt_start(&client);
}

static void comm_thread(void* parameter) {
    (void)parameter;
    wifi_connect();
    mqtt_start();
    /* broker 没连上时 publish 直接返回失败，不阻塞 */
    while (1) {
        spark_sensor_t s;
        char json[160];
        sensor_get(&s);
        if (spark_sensor_to_json(&s, json, sizeof(json)) > 0) {
            publish(SPARK_TOPIC_SENSOR, json, RT_FALSE);
        }
        rt_thread_mdelay(SPARK_SENSOR_MS);
    }
}

int comm_init(void) {
    rt_mutex_init(&tx_lock, "comm_tx", RT_IPC_FLAG_PRIO);
    rt_thread_t thread = rt_thread_create("comm", comm_thread, RT_NULL, 3072, 10, 10);
    if (thread == RT_NULL) {
        return -RT_ENOMEM;
    }
    rt_thread_startup(thread);
    return RT_EOK;
}
