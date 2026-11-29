/*
 * 星火一号 ⇄ ESP32 串口帧定义（方案第六节）
 *
 * 主副本在仓库的 shared/spark_proto.h；固件板型目录和星火工程各放一份拷贝，改动时三处一起改。
 *
 * 帧格式：AA 55 | LEN | CMD | DATA（LEN 字节）| CRC8
 * - CRC8：多项式 0x07，初值 0x00，不反转（CRC-8/SMBUS），校验范围是 LEN、CMD、DATA
 * - 多字节字段一律小端；STM32 和 ESP32 都是小端，下面的结构体可以直接按字节拷贝
 * - LEN 超过 SPARK_MAX_DATA 的帧丢弃；一帧内两个字节间隔超过 SPARK_BYTE_TIMEOUT_MS 也丢弃
 * - 两边各自每 SPARK_HEARTBEAT_MS 发一次心跳；超过 SPARK_OFFLINE_MS 没收到合法帧就当对方离线
 */
#ifndef SPARK_PROTO_H
#define SPARK_PROTO_H

#include <stddef.h>
#include <stdint.h>

#ifdef __cplusplus
extern "C" {
#endif

#define SPARK_BAUDRATE 115200
#define SPARK_HEAD0 0xAA
#define SPARK_HEAD1 0x55
#define SPARK_MAX_DATA 32
#define SPARK_MAX_FRAME (SPARK_MAX_DATA + 5)
#define SPARK_BYTE_TIMEOUT_MS 20
#define SPARK_HEARTBEAT_MS 1000
#define SPARK_OFFLINE_MS 3000

enum {
    SPARK_CMD_SENSOR = 0x01,      /* 星火 → ESP32：传感器上报，DATA = spark_sensor_t */
    SPARK_CMD_EVENT = 0x02,       /* 星火 → ESP32：事件，DATA[0] = 事件号，后面按事件不同 */
    SPARK_CMD_IR_SEND = 0x10,     /* ESP32 → 星火：发射红外，DATA = spark_ir_t */
    SPARK_CMD_SENSOR_REQ = 0x11,  /* ESP32 → 星火：立即上报一次传感器，无 DATA */
    SPARK_CMD_HEARTBEAT = 0x7F,   /* 双向：LEN=0 是心跳；LEN=2 是应答，DATA = spark_ack_t */
};

enum {
    SPARK_EVT_APPROACH = 1,   /* 有人靠近，无附加数据 */
    SPARK_EVT_PICKED_UP = 2,  /* 被拿起（暂不用） */
    SPARK_EVT_IR_RECV = 3,    /* 收到红外码，后面跟 spark_ir_t */
};

enum {
    SPARK_IR_NEC = 1,  /* 先只支持 NEC */
};

#if defined(__GNUC__) || defined(__clang__)
#define SPARK_PACKED __attribute__((packed))
#else
#define SPARK_PACKED
#endif

typedef struct SPARK_PACKED {
    int16_t temperature; /* ×0.1℃ */
    uint16_t humidity;   /* ×0.1% */
    uint16_t light;
    uint16_t proximity;
    int16_t pitch; /* ×0.1° */
    int16_t roll;  /* ×0.1° */
} spark_sensor_t;

typedef struct SPARK_PACKED {
    uint8_t protocol; /* SPARK_IR_* */
    uint32_t code;
} spark_ir_t;

typedef struct SPARK_PACKED {
    uint8_t cmd;    /* 被应答的 CMD */
    uint8_t status; /* 0 成功，非 0 失败 */
} spark_ack_t;

#ifdef __cplusplus
static_assert(sizeof(spark_sensor_t) == 12, "spark_sensor_t must be 12 bytes");
static_assert(sizeof(spark_ir_t) == 5, "spark_ir_t must be 5 bytes");
static_assert(sizeof(spark_ack_t) == 2, "spark_ack_t must be 2 bytes");
#else
_Static_assert(sizeof(spark_sensor_t) == 12, "spark_sensor_t must be 12 bytes");
_Static_assert(sizeof(spark_ir_t) == 5, "spark_ir_t must be 5 bytes");
_Static_assert(sizeof(spark_ack_t) == 2, "spark_ack_t must be 2 bytes");
#endif

static inline uint8_t spark_crc8(const uint8_t* data, size_t len, uint8_t crc) {
    for (size_t i = 0; i < len; i++) {
        crc ^= data[i];
        for (int b = 0; b < 8; b++) {
            crc = (crc & 0x80) ? (uint8_t)((crc << 1) ^ 0x07) : (uint8_t)(crc << 1);
        }
    }
    return crc;
}

/* 把一帧编码到 out（至少 len + 5 字节），返回帧长；len 超限返回 0 */
static inline size_t spark_encode(uint8_t cmd, const void* data, uint8_t len, uint8_t* out) {
    if (len > SPARK_MAX_DATA) {
        return 0;
    }
    out[0] = SPARK_HEAD0;
    out[1] = SPARK_HEAD1;
    out[2] = len;
    out[3] = cmd;
    for (uint8_t i = 0; i < len; i++) {
        out[4 + i] = ((const uint8_t*)data)[i];
    }
    out[4 + len] = spark_crc8(out + 2, (size_t)len + 2, 0);
    return (size_t)len + 5;
}

typedef struct {
    uint8_t state; /* 0 找 AA，1 找 55，2 读 LEN，3 读 CMD，4 读 DATA，5 读 CRC */
    uint8_t len;
    uint8_t cmd;
    uint8_t pos;
    uint8_t data[SPARK_MAX_DATA];
    uint32_t last_ms;
} spark_parser_t;

static inline void spark_parser_reset(spark_parser_t* p) {
    p->state = 0;
    p->len = 0;
    p->cmd = 0;
    p->pos = 0;
}

/*
 * 逐字节喂给解析器。now_ms 是毫秒时间戳（允许回绕）。
 * 返回 1：收到一帧完整且校验通过的数据，p->cmd、p->len、p->data 有效，直到下一次调用；
 * 返回 0：还没收完；返回 -1：丢弃了一帧（CRC 错或 LEN 超限）。
 */
static inline int spark_parser_feed(spark_parser_t* p, uint8_t byte, uint32_t now_ms) {
    if (p->state != 0 && (uint32_t)(now_ms - p->last_ms) > SPARK_BYTE_TIMEOUT_MS) {
        spark_parser_reset(p);
    }
    p->last_ms = now_ms;

    switch (p->state) {
        case 0:
            if (byte == SPARK_HEAD0) {
                p->state = 1;
            }
            return 0;
        case 1:
            if (byte == SPARK_HEAD1) {
                p->state = 2;
            } else if (byte != SPARK_HEAD0) {
                p->state = 0;
            }
            return 0;
        case 2:
            if (byte > SPARK_MAX_DATA) {
                spark_parser_reset(p);
                return -1;
            }
            p->len = byte;
            p->state = 3;
            return 0;
        case 3:
            p->cmd = byte;
            p->pos = 0;
            p->state = (p->len == 0) ? 5 : 4;
            return 0;
        case 4:
            p->data[p->pos++] = byte;
            if (p->pos >= p->len) {
                p->state = 5;
            }
            return 0;
        default: {
            uint8_t head[2] = {p->len, p->cmd};
            uint8_t crc = spark_crc8(head, 2, 0);
            crc = spark_crc8(p->data, p->len, crc);
            p->state = 0;
            return (crc == byte) ? 1 : -1;
        }
    }
}

#ifdef __cplusplus
}
#endif

#endif /* SPARK_PROTO_H */
