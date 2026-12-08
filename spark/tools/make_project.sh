#!/usr/bin/env bash
# 用官方 BSP（sdk-bsp-stm32f407-spark）的例程拼出机器狗的星火工程，再用 scons 编译。
#
# 用法：spark/tools/make_project.sh [BSP 目录]      默认 ~/rtt/sdk-bsp-stm32f407-spark
# 先照 spark/applications/secrets.example.h 建一份 secrets.h（Wi-Fi 和 MQTT broker），
# 或者用环境变量 SECRETS 指定别的文件。
# 工具链：环境变量 RTT_EXEC_PATH 指向 arm-none-eabi-gcc 所在的 bin 目录，
#        默认 ~/rtt/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin；scons 默认用 ~/rtt/venv/bin/scons。
# 产物：<BSP>/projects/robot_spark/rtthread.bin，拖进星火 USB 口出现的 RT-SPARK 盘就烧好了。
#
# 拼法：以 05_iot_mqtt 为底（星火的板级配置，已带 RW007 Wi-Fi 和 Paho MQTT），
# 拷进 03_driver_axis 的 icm20608、03_driver_temp_humi 的 aht10、03_driver_als_ps 的 ap3216c、
# 02_basic_ir 的 infrared 软件包，把 spark/project/rtconfig_robot.h 插到 rtconfig.h 末尾，
# applications 换成 spark/applications。
set -euo pipefail

SPARK_DIR=$(cd "$(dirname "$0")/.." && pwd)
BSP=$(cd "${1:-$HOME/rtt/sdk-bsp-stm32f407-spark}" && pwd)
P=$BSP/projects
OUT=$P/robot_spark
SECRETS=${SECRETS:-$SPARK_DIR/applications/secrets.h}
export RTT_EXEC_PATH=${RTT_EXEC_PATH:-$HOME/rtt/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin}
SCONS=${SCONS:-$HOME/rtt/venv/bin/scons}

if [ ! -f "$SECRETS" ]; then
    echo "没有 $SECRETS：照 spark/applications/secrets.example.h 复制一份，填上 Wi-Fi 和 MQTT broker" >&2
    exit 1
fi

rm -rf "$OUT"
cp -r "$P/05_iot_mqtt" "$OUT"
cp -r "$P/03_driver_axis/packages/icm20608-v1.0.0" "$OUT/packages/"
cp -r "$P/03_driver_temp_humi/packages/aht10-v2.1.0" "$OUT/packages/"
cp -r "$P/03_driver_als_ps/packages/ap3216c-v2.0.0" "$OUT/packages/"
cp -r "$P/02_basic_ir/packages/infrared-v0.1.1" "$OUT/packages/"

find "$OUT/applications" -maxdepth 1 -type f ! -name SConscript -delete
cp "$SPARK_DIR"/applications/*.[ch] "$OUT/applications/"
rm -f "$OUT/applications/secrets.example.h"
cp "$SECRETS" "$OUT/applications/secrets.h"

python3 - "$OUT/rtconfig.h" "$SPARK_DIR/project/rtconfig_robot.h" <<'EOF'
import sys
path, extra = sys.argv[1], open(sys.argv[2], encoding="utf-8").read()
text = open(path, encoding="utf-8").read()
cut = text.rindex("#endif")
open(path, "w", encoding="utf-8").write(text[:cut] + "/* ---- robot ---- */\n" + extra + "\n" + text[cut:])
EOF

cd "$OUT"
"$SCONS" -j"$(nproc)"
echo "产物：$OUT/rtthread.bin"
