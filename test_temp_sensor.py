import csv
import json
import sqlite3
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from temp_sensor import RetainedSamples, SqliteSamples


class RetentionTest(unittest.TestCase):

	def test_resume_and_expire_sqlite(self):
		older = {'timestamp': '2026-01-01T08:00:00+08:00', 'temperature_c': 25.5}
		newer = {'timestamp': '2026-01-01T00:00:01+00:00', 'temperature_c': 26.0}
		with TemporaryDirectory() as directory, patch('temp_sensor.time') as now:
			path = Path(directory) / 'temperature.sqlite'
			now.return_value = 1767225601
			with closing(sqlite3.connect(path)) as database:
				retained = SqliteSamples(database, 60)
				retained.update(older)
				retained.update(newer)

			with closing(sqlite3.connect(path)) as database:
				retained = SqliteSamples(database, 60)
				self.assertEqual(retained.seconds_until_expiry(), 59)
				now.return_value += 59
				retained.update()
				rows = database.execute('SELECT timestamp, temperature_c FROM temperature_samples').fetchall()
				self.assertEqual(rows, [(newer['timestamp'], newer['temperature_c'])])
				self.assertEqual(retained.seconds_until_expiry(), 1)

	def test_resume_and_expire_csv_and_json(self):
		sample = {'timestamp': '2026-01-01T08:00:00+08:00', 'temperature_c': 25.5}
		recorded_at = 1767225600
		for output_format in ('csv', 'json'):
			with self.subTest(format=output_format), TemporaryDirectory() as directory, patch('temp_sensor.time') as now:
				path = Path(directory) / f'temperature.{output_format}'
				now.return_value = recorded_at
				RetainedSamples(path, output_format, 60).update(sample)

				retained = RetainedSamples(path, output_format, 60)
				now.return_value = recorded_at + 59
				retained.update()
				self.assertEqual(retained.seconds_until_expiry(), 1)
				self.assertIn(sample['timestamp'], path.read_text())

				now.return_value = recorded_at + 60
				retained.update()
				with path.open() as file:
					rows = list(csv.DictReader(file)) if output_format == 'csv' else json.load(file)
				self.assertEqual(rows, [])
