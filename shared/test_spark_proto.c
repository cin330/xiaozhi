/* spark_proto.h 的主机端测试：gcc -std=c11 -Wall -Wextra -o /tmp/t shared/test_spark_proto.c && /tmp/t */
#include <assert.h>
#include <stdio.h>
#include <string.h>

#include "spark_proto.h"

int main(void) {
    char buf[128];

    /* 一位小数，负数也对 */
    spark_format_x10(buf, sizeof(buf), 235);
    assert(strcmp(buf, "23.5") == 0);
    spark_format_x10(buf, sizeof(buf), -5);
    assert(strcmp(buf, "-0.5") == 0);
    spark_format_x10(buf, sizeof(buf), -150);
    assert(strcmp(buf, "-15.0") == 0);

    /* 传感器 JSON */
    spark_sensor_t s = {235, 410, 320, 12, -15, 30};
    size_t n = spark_sensor_to_json(&s, buf, sizeof(buf));
    assert(n == strlen(buf));
    assert(strcmp(buf, "{\"temperature\":23.5,\"humidity\":41.0,\"light\":320,\"proximity\":12,\"pitch\":-1.5,\"roll\":3.0}") == 0);
    /* 空间不够返回 0 */
    assert(spark_sensor_to_json(&s, buf, 20) == 0);

    /* 红外码文本来回转换 */
    spark_ir_t ir;
    assert(spark_ir_parse("NEC:00FF30CF", &ir) && ir.protocol == SPARK_IR_NEC && ir.code == 0x00FF30CFu);
    assert(spark_ir_parse("nec:ff", &ir) && ir.code == 0xFFu);
    assert(spark_ir_format(&ir, buf, sizeof(buf)) == 12 && strcmp(buf, "NEC:000000FF") == 0);
    ir.code = 0x00FF30CFu;
    spark_ir_format(&ir, buf, sizeof(buf));
    assert(strcmp(buf, "NEC:00FF30CF") == 0);

    /* 格式不对的 */
    assert(!spark_ir_parse("", &ir));
    assert(!spark_ir_parse("NEC:", &ir));
    assert(!spark_ir_parse("NEC:123456789", &ir));
    assert(!spark_ir_parse("NEC:12G4", &ir));
    assert(!spark_ir_parse("SONY:1234", &ir));
    assert(!spark_ir_parse("NEC", &ir));
    ir.protocol = 9;
    assert(spark_ir_format(&ir, buf, sizeof(buf)) == 0);

    printf("spark_proto: all tests passed\n");
    return 0;
}
