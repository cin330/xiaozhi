/* spark_proto.h 的主机端测试：gcc -std=c11 -Wall -Wextra -o /tmp/t shared/test_spark_proto.c && /tmp/t */
#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "spark_proto.h"

static int feed_all(spark_parser_t* p, const uint8_t* bytes, size_t n, uint32_t now) {
    int last = 0;
    for (size_t i = 0; i < n; i++) {
        int r = spark_parser_feed(p, bytes[i], now);
        if (r != 0) {
            last = r;
        }
    }
    return last;
}

int main(void) {
    /* CRC-8/SMBUS 的标准校验值 */
    assert(spark_crc8((const uint8_t*)"123456789", 9, 0) == 0xF4);

    /* 编码后再解析，得到同样的传感器数据 */
    spark_sensor_t s = {235, 410, 320, 12, -15, 30};
    uint8_t frame[SPARK_MAX_FRAME];
    size_t n = spark_encode(SPARK_CMD_SENSOR, &s, sizeof(s), frame);
    assert(n == sizeof(s) + 5);
    assert(frame[0] == 0xAA && frame[1] == 0x55 && frame[2] == 12 && frame[3] == SPARK_CMD_SENSOR);
    /* 小端：温度 235 = 0x00EB */
    assert(frame[4] == 0xEB && frame[5] == 0x00);

    spark_parser_t p;
    spark_parser_reset(&p);
    /* 前面带一点垃圾和一个假帧头，也能找到真帧 */
    uint8_t noise[] = {0x00, 0xAA, 0x13, 0xAA};
    assert(feed_all(&p, noise, sizeof(noise), 0) == 0);
    assert(feed_all(&p, frame + 1, n - 1, 1) == 1);
    spark_sensor_t got;
    memcpy(&got, p.data, sizeof(got));
    assert(p.cmd == SPARK_CMD_SENSOR && p.len == sizeof(got) && memcmp(&got, &s, sizeof(s)) == 0);

    /* 心跳：LEN=0 */
    n = spark_encode(SPARK_CMD_HEARTBEAT, NULL, 0, frame);
    assert(n == 5 && feed_all(&p, frame, n, 2) == 1 && p.cmd == SPARK_CMD_HEARTBEAT && p.len == 0);

    /* CRC 错的帧被丢弃 */
    spark_ir_t ir = {SPARK_IR_NEC, 0x00FF30CF};
    n = spark_encode(SPARK_CMD_IR_SEND, &ir, sizeof(ir), frame);
    frame[n - 1] ^= 0xFF;
    assert(feed_all(&p, frame, n, 3) == -1);

    /* LEN 超限的帧被丢弃 */
    uint8_t too_long[] = {0xAA, 0x55, SPARK_MAX_DATA + 1};
    assert(feed_all(&p, too_long, sizeof(too_long), 4) == -1);
    assert(spark_encode(SPARK_CMD_SENSOR, frame, SPARK_MAX_DATA + 1, frame) == 0);

    /* 一帧中间停顿超过字节超时，前半帧作废，后面的完整帧照常解析 */
    n = spark_encode(SPARK_CMD_IR_SEND, &ir, sizeof(ir), frame);
    assert(feed_all(&p, frame, 4, 10) == 0);
    assert(feed_all(&p, frame, n, 10 + SPARK_BYTE_TIMEOUT_MS + 1) == 1);
    spark_ir_t got_ir;
    memcpy(&got_ir, p.data, sizeof(got_ir));
    assert(got_ir.protocol == SPARK_IR_NEC && got_ir.code == 0x00FF30CF);

    puts("spark_proto: all tests passed");
    return 0;
}
