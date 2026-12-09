import logging
import minimalmodbus
from typing import Optional


class DeviceAccessException(Exception):
	pass


class Modbus_Temp_Sensor:
	MAX_RETRY = 3  # 最大重试次数
	counter_error = 0  # 错误计数器

	@staticmethod
	def _retry_call(func, *args, **kwargs):
		"""内部重试机制，连续失败MAX_RETRY次才抛出异常"""
		last_exc = None
		for _ in range(Modbus_Temp_Sensor.MAX_RETRY):
			try:
				return func(*args, **kwargs)
			except Exception as e:
				# print(f'Error {_} calling {func.__name__} with args={args}, kwargs={kwargs}: {e}. Retrying...')
				Modbus_Temp_Sensor.counter_error += 1
				last_exc = e
		if last_exc is not None:
			raise last_exc
		else:
			raise RuntimeError('Unknown error in retry_call')

	"""
	MODBUS RTU 温度传感器类，支持全部寄存器参数的读写。
	"""
	BAUDRATE = {0: 9600, 1: 1200, 2: 2400, 3: 4800, 4: 19200, 5: 38400, 6: 57600, 7: 115200}

	def __init__(
		self,
		port: str,
		slaveaddress: int = 1,
		baudrate: int = 9600,
		parity: str = 'N',
		timeout: float = 1.0,
		logger: Optional[logging.Logger] = None,
	):
		self.logger = logger.getChild(self.__class__.__name__) if logger else logging.getLogger(self.__class__.__name__)
		try:
			self.instrument = minimalmodbus.Instrument(port, slaveaddress)
			self.instrument.serial.baudrate = baudrate
			self.instrument.serial.timeout = timeout
			self.instrument.serial.parity = {'N': minimalmodbus.serial.PARITY_NONE, 'E': minimalmodbus.serial.PARITY_EVEN, 'O': minimalmodbus.serial.PARITY_ODD}[parity.upper()]
			self.instrument.mode = minimalmodbus.MODE_RTU
		except Exception as e:
			self.logger.error(f'Error initializing temperature sensor on {port=}: {e}')
			raise DeviceAccessException(f'Temperature sensor initialization failed for {port=}') from e

	def temp(self) -> float:
		"""读取当前温度值，返回°C"""
		return self.read_signed_temp()

	# ------------- 主要寄存器操作方法 -------------
	def read_unsigned_temp(self) -> float:
		"""读取无符号温度值 (0x00)，返回°C"""
		val = self._retry_call(self.instrument.read_register, registeraddress=0x00, number_of_decimals=1, signed=False)
		return val - 200

	def read_signed_temp(self) -> float:
		"""读取有符号温度值 (0x01)，返回°C"""
		val = self._retry_call(self.instrument.read_register, registeraddress=0x01, number_of_decimals=1, signed=True)
		return val

	def read_high_temp(self) -> int:
		"""读取高16位有符号温度 (0x02)"""
		return int(self._retry_call(self.instrument.read_register, registeraddress=0x02, number_of_decimals=2, signed=True))

	def read_low_temp(self) -> float:
		"""读取低16位有符号温度 (0x03)，返回°C"""
		val = self._retry_call(self.instrument.read_register, registeraddress=0x03, number_of_decimals=2, signed=True)
		return val

	def read_resistance(self) -> float:
		"""读取PT100电阻值 (0x04)，返回Ω"""
		val = self._retry_call(self.instrument.read_register, registeraddress=0x04, number_of_decimals=2, signed=False)
		return val

	def read_version(self) -> int:
		"""读取版本号 (0x05)"""
		return int(self._retry_call(self.instrument.read_register, registeraddress=0x05, signed=False))

	def read_address(self) -> int:
		"""读取地址码 (0x32)"""
		# 地址码: 1-255, 0 为万能地址
		return int(self._retry_call(self.instrument.read_register, registeraddress=0x32, signed=False))

	def write_address(self, addr: int):
		"""写地址码 (0x32)"""
		self._retry_call(self.instrument.write_register, registeraddress=0x32, value=addr, functioncode=6, signed=False)

	def read_baudrate(self) -> Optional[int]:
		"""读取波特率 (0x33)"""
		code = int(self._retry_call(self.instrument.read_register, registeraddress=0x33, signed=False))
		return self.BAUDRATE.get(code, None)  # 返回波特率值，或None表示未知代码

	def write_baudrate(self, baud: int):
		"""写波特率 (0x33)"""
		# 支持直接传入波特率值或代码
		if baud in self.BAUDRATE.values():
			# 通过value查找key
			code = next((k for k, v in self.BAUDRATE.items() if v == baud), None)
			if code is None:
				raise ValueError(f"Unsupported baud rate: {baud}. Supported rates: {list(self.BAUDRATE.values())}")
		elif baud in self.BAUDRATE:
			code = baud
		else:
			raise ValueError(f"Unsupported baud rate: {baud}. Supported rates: {list(self.BAUDRATE.values())}")
		self._retry_call(self.instrument.write_register, registeraddress=0x33, value=code, functioncode=6, signed=False)

	def read_parity(self) -> int:
		"""读取奇偶校验 (0x34)"""
		# bit <1:0> 00: None, 01: Odd, 10: Even
		return int(self._retry_call(self.instrument.read_register, registeraddress=0x34, signed=False))

	def write_parity(self, parity: int):
		"""写奇偶校验 (0x34)"""
		self._retry_call(self.instrument.write_register, registeraddress=0x34, value=parity, functioncode=6, signed=False)

	def read_calibration_flag1(self) -> int:
		"""读取校准使能1 (0x35)"""
		return int(self._retry_call(self.instrument.read_register, registeraddress=0x35, signed=False))

	def read_calibration_flag2(self) -> int:
		"""读取校准使能2 (0x36)"""
		return int(self._retry_call(self.instrument.read_register, registeraddress=0x36, signed=False))

	def read_temp_comp(self) -> float:
		"""读取温度补偿 (0x37)，返回°C"""
		val = self._retry_call(self.instrument.read_register, registeraddress=0x37, number_of_decimals=2, signed=True)
		return val

	def write_temp_comp(self, comp: float):
		"""写温度补偿 (0x37)，单位0.01°C"""
		self._retry_call(self.instrument.write_register, registeraddress=0x37, value=int(comp * 100), number_of_decimals=2, functioncode=6, signed=True)

	def read_resistance_comp(self) -> float:
		"""读取电阻补偿 (0x39)，返回Ω"""
		val = self._retry_call(self.instrument.read_register, registeraddress=0x39, number_of_decimals=2, signed=True)
		return val

	def write_resistance_comp(self, comp: float):
		"""写电阻补偿 (0x39)，单位0.01Ω"""
		self._retry_call(self.instrument.write_register, registeraddress=0x39, value=int(comp * 100), number_of_decimals=2, functioncode=6, signed=True)

	def close(self):
		if self.instrument.serial and self.instrument.serial.is_open:
			self.instrument.serial.close()


def run_diagnostics(sensor: Modbus_Temp_Sensor) -> None:
	from time import monotonic

	print(f'Unsigned Temp: {sensor.read_unsigned_temp():.2f} °C Signed Temp: {sensor.read_signed_temp():.2f} °C')
	print(f'High Temp: {sensor.read_high_temp():.2f} °C Low Temp: {sensor.read_low_temp():.2f} °C')
	print(f'Resistance: {sensor.read_resistance():.2f} Ω')
	print(f'Version: {sensor.read_version()}')
	print(f'Address: {sensor.read_address()}')
	print(f'Baudrate: {sensor.read_baudrate()}')
	print(f'Parity: {sensor.read_parity()}')
	print(f'Calibration Flag 1: {sensor.read_calibration_flag1()}')
	print(f'Calibration Flag 2: {sensor.read_calibration_flag2()}')
	print(f'Temperature Compensation: {sensor.read_temp_comp():.2f} °C')
	print(f'Resistance Compensation: {sensor.read_resistance_comp():.2f} Ω')

	print('-' * 80)
	print(f'{"error count":>12}\t{"total count":>12}\t{"error rate":>12}\t{"run time(s)":>12}\t{"temp(°C)":>12}')
	counter = 1
	start_time = monotonic()
	while True:
		run_time = monotonic() - start_time
		errors = sensor.counter_error
		print(f'{errors:>12}\t{counter:>12}\t{errors/counter:>12.2%}\t{run_time:12.2f}\t{sensor.temp():12.2f}', end='\r', flush=True)
		counter += 1


def main() -> None:
	import argparse
	import csv
	import json
	from contextlib import nullcontext
	from datetime import datetime
	from math import inf, isfinite
	from pathlib import Path
	from time import monotonic, sleep

	def interval_seconds(value: str) -> float:
		units = {'s': 1, 'm': 60, 'h': 3600, 'd': 86400}
		suffix = value[-1:].lower()
		try:
			seconds = float(value[:-1]) * units[suffix] if suffix in units else float(value)
		except ValueError:
			raise argparse.ArgumentTypeError('use seconds or a value with s, m, h, or d (e.g. 30, 5m, 1.5h, 2d)') from None
		if not isfinite(seconds) or seconds <= 0:
			raise argparse.ArgumentTypeError('interval must be a finite number greater than zero')
		return seconds

	parser = argparse.ArgumentParser(description='Record ambient temperature or run Modbus sensor diagnostics')
	parser.add_argument('--port', default='/dev/serial/by-id/usb-FTDI_USB-RS485_Cable_FT404YFC-if00-port0', help='Serial port for the sensor')
	parser.add_argument('--slave-address', type=int, default=1, help='Modbus slave address (default: 1)')
	parser.add_argument('--test', action='store_true', help='Print sensor diagnostics and continuously read temperatures without recording')
	parser.add_argument('--record-interval', '--interval', type=interval_seconds, default='1m', help='File recording interval, with optional s/m/h/d suffix (default: %(default)s)')
	parser.add_argument('--format', choices=('csv', 'json'), default='csv', help='Output format (default: csv)')
	parser.add_argument('--output', type=Path, help='Output file (default: temperature_<timestamp>.<format>)')
	parser.add_argument('--hwmon', action='store_true', help='Publish the latest temperature to Linux hwmon via /dev/pt100')
	parser.add_argument('--hwmon-interval', type=interval_seconds, default='1s', help='Update interval when --hwmon is enabled (default: %(default)s)')
	args = parser.parse_args()
	if args.test and args.hwmon:
		parser.error('--hwmon cannot be used with --test')

	try:
		sensor = Modbus_Temp_Sensor(port=args.port, slaveaddress=args.slave_address)
		try:
			if args.test:
				run_diagnostics(sensor)
				return

			output = args.output or Path(f'temperature_{datetime.now():%Y%m%d_%H%M%S_%f}.{args.format}')
			# r+b opens the existing device without creating or truncating a file.
			hwmon_device = open('/dev/pt100', 'r+b', buffering=0) if args.hwmon else nullcontext()
			with hwmon_device as hwmon, output.open('x', encoding='utf-8', newline='') as file:
				writer = None
				if args.format == 'csv':
					writer = csv.DictWriter(file, fieldnames=('timestamp', 'temperature_c'))
					writer.writeheader()
				else:
					file.write('[')
				file.flush()
				separator = '\n'
				try:
					print(f'Recording to {output.absolute()} every {args.record_interval:g} s. Press Ctrl+C to stop.', flush=True)
					next_record = monotonic()
					next_hwmon = inf
					if hwmon is not None:
						print(f'Updating /dev/pt100 every {args.hwmon_interval:g} s.', flush=True)
						next_hwmon = next_record

					while True:
						delay = min(next_record, next_hwmon) - monotonic()
						if delay > 0:
							sleep(delay)
						start = monotonic()
						record_due = start >= next_record
						hwmon_due = hwmon is not None and start >= next_hwmon
						if record_due:
							next_record = max(next_record + args.record_interval, start)
						if hwmon_due:
							next_hwmon = max(next_hwmon + args.hwmon_interval, start)
						if not (record_due or hwmon_due):
							continue

						try:
							temperature = sensor.temp()
						except (minimalmodbus.ModbusException, OSError) as error:
							logging.warning(f'Temperature read failed: {error}')
							if hwmon_due:
								hwmon.write(b'offline\n')
						else:
							if record_due:
								timestamp = datetime.now().astimezone().isoformat(timespec='milliseconds')
								sample = {'timestamp': timestamp, 'temperature_c': temperature}
								if writer is None:
									file.write(f'{separator}  {json.dumps(sample)}')
									separator = ',\n'
								else:
									writer.writerow(sample)
								file.flush()
								print(f'{timestamp}  {temperature:.1f} °C', flush=True)
							if hwmon_due:
								hwmon.write(f'{round(temperature * 1000)}\n'.encode('ascii'))
				finally:
					if writer is None:
						file.write('\n]\n')
		finally:
			sensor.close()
	except KeyboardInterrupt:
		print('\nDiagnostics stopped.' if args.test else '\nRecording stopped.')
	except (DeviceAccessException, OSError) as error:
		parser.exit(1, f'{error}\n')


if __name__ == '__main__':
	main()
