# PT100 Modbus 温度采集

这个仓库用于读取淘宝商品 ID 为 `672182841495` 的 PT100 温度采集设备。脚本通过 USB 转 RS-485 适配器与设备进行 Modbus RTU 通信，支持持续记录温度和查看设备诊断信息。[淘宝商品页](https://item.taobao.com/item.htm?id=672182841495)

## 使用前准备

1. 按设备标识接好 PT100 探头、电源和 RS-485 总线，再将适配器插入电脑。
2. 如果直接运行 Python 脚本，在仓库根目录运行 `poetry install` 安装运行依赖。使用打包后的可执行文件时可以跳过这一步。
3. 在 Linux 上用 `ls /dev/serial/by-id/` 查找适配器，并把下方示例中的 `/dev/ttyUSB0` 换成实际串口路径。脚本默认使用原开发环境的 FTDI 串口路径、从站地址 `1`、波特率 `9600` 和无奇偶校验。设备地址不同时传入 `--slave-address`。设备的波特率或奇偶校验不同时，可在 Python 中实例化 `Modbus_Temp_Sensor` 并传入 `baudrate` 和 `parity`。

## 记录温度

```bash
poetry run python temp_sensor.py --port /dev/ttyUSB0 --record-interval 5s
poetry run python temp_sensor.py --port /dev/ttyUSB0 --record-interval 1m --format json --output temperature.json
poetry run python temp_sensor.py --port /dev/ttyUSB0 --format sqlite
```

文件默认每分钟记录一次。`--record-interval`（也可写成 `--interval`）接受秒数及 `s`（秒）、`m`（分钟）、`h`（小时）和 `d`（天）后缀。

手动运行时，默认在当前目录创建 `temperature.csv`。`--format json` 和 `--format sqlite` 分别写入 `temperature.json` 和 `temperature.sqlite`。可用 `--output` 指定文件路径，启动日志会显示绝对路径。

程序默认保留最近 30 天的数据，在启动时和运行期间自动清理当前输出文件中的到期记录。重启时会继续使用已有的同格式输出文件。可以用 `--retention 7d` 改为保留 7 天，时长单位与 `--record-interval` 相同。

每条记录包含带时区偏移的本地时间 `timestamp` 和摄氏温度 `temperature_c`。

SQLite 将数据保存在 `temperature_samples` 表。新增和清理分别插入和删除对应的行，可以复用已删除记录占用的空间。用 SQLite 命令行查看最近 10 条记录：

```bash
sqlite3 -readonly temperature.sqlite 'SELECT timestamp, temperature_c FROM temperature_samples ORDER BY recorded_at DESC LIMIT 10;'
```

## 编译和安装

构建需要 Poetry 2 和 Python 3.10–3.14。在仓库根目录运行：

```bash
./build.sh
./install.sh
~/.local/bin/pt100-temp-sensor --port /dev/ttyUSB0
```

`build.sh` 使用 `poetry.lock` 安装依赖并生成单文件程序 `dist/pt100-temp-sensor`，首次下载依赖需要联网。`install.sh` 把该程序安装到 `~/.local/bin/pt100-temp-sensor`，无需管理员授权。

## 将实时温度发布到 Linux hwmon

Ubuntu / Kubuntu 上，编译内核模块需要 `build-essential` 和 `linux-headers-$(uname -r)`，可用 `lm-sensors` 查看读数。从 KDE 应用菜单单独打开 Konsole，在仓库根目录运行：

```bash
./build.sh --hwmon
./install.sh --hwmon
```

带 `--hwmon` 的构建会额外生成 `hwmon/pt100_hwmon.ko`。安装通过 `pkexec` 请求一次管理员授权，安装内核模块和 udev 规则并配置开机加载模块。`install.sh --hwmon` 也会安装并启动 [systemd 用户服务](pt100-temp-sensor.service)，之后随用户登录自动启动。

启用 `--hwmon` 后，程序默认每秒向 `/dev/pt100` 写入一次毫摄氏度，文件仍默认每分钟记录一次。`--hwmon-interval` 单独控制设备更新间隔，使用和 `--record-interval` 相同的单位。两项同时到期时共用一次 Modbus 读取。C 内核模块注册只读的 `temp1_input`，`sensors` 和 KDE 的 Thermal Monitor 都可以读取。

1. udev 规则把设备访问权限授予 `dialout` 组，与 Ubuntu 默认的串口权限一致。如果安装时终端提示 `NoNewPrivs`，请从 KDE 应用菜单单独打开 Konsole 再试。

   更换内核后需要重新运行 `./build.sh --hwmon` 和 `./install.sh --hwmon`。已加载的旧模块会继续运行到卸载或重启。启用 Secure Boot 的系统可能要求给模块签名。

2. 用户服务使用脚本的默认 FTDI 串口，CSV 保存在 `~/.local/state/pt100-temp-sensor/`。如果用户会话设置了 `XDG_STATE_HOME`，则写入 `$XDG_STATE_HOME/pt100-temp-sensor/`。可以用以下命令查看状态和日志：

   ```bash
   systemctl --user status pt100-temp-sensor.service
   journalctl --user -u pt100-temp-sensor.service -f
   ```

   手动采集前先运行 `systemctl --user stop pt100-temp-sensor.service`。可在服务的 `ExecStart` 中用 `--port` 更换串口、用 `--retention` 调整保留时长，或用 `--format sqlite` 切换为 SQLite。运行中拔插适配器后，可用 `systemctl --user restart pt100-temp-sensor.service` 重新打开串口。

3. 采集产生首条读数后，运行 `sensors 'pt100-*'`。在 Thermal Monitor 的 **Sensors → Add Sensor → Hardware Sensors** 中，选择 `pt100-virtual-0: Temperature 1`。如果模块是在 KDE 传感器服务启动后加载的，先运行 `systemctl --user restart plasma-ksystemstats.service`，关闭整个小组件设置窗口后再打开。

模块同时接受一个采集进程。首次采样前、串口读取失败后或采集进程退出后，`hwmon` 会返回无数据。结束采集后可运行 `pkexec rmmod pt100_hwmon` 卸载模块。

## 设备诊断

```bash
poetry run python temp_sensor.py --port /dev/ttyUSB0 --test
```

诊断模式先显示温度、PT100 电阻、设备版本和通信配置等信息，再持续读取温度并显示通信错误计数。该模式不生成采样文件，按 `Ctrl+C` 退出。完整参数可通过 `poetry run python temp_sensor.py --help` 查看。

## 设备图片与通信资料

以下图片来自淘宝商品页，保留了商家的型号、接线和协议标注。

<details>
<summary>展开查看六张商品图</summary>

![PT100 选购指南：Type-C、M6 和 M8 接口](docs/images/selection-guide.png)

![PT100-RS485 分体式变送器与接口特写](docs/images/transmitter-overview.png)

![OLED 显示标识和变送器产品参数](docs/images/oled-and-specifications.png)

![PT100 探头接线、RS-485 通信线序和串口参数](docs/images/wiring-and-serial-settings.png)

![Modbus RTU 数据帧格式与寄存器地址表](docs/images/modbus-registers.png)

![Modbus RTU 通信示例、错误码和故障排查](docs/images/modbus-examples.png)

</details>
