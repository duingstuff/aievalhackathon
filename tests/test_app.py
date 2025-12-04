
import os
import sys

# Add src to python path for tests
sys.path.append(os.path.join(os.path.dirname(__file__), '..', 'src'))

import unittest
from app import load_data, get_options
import json

class TestApp(unittest.TestCase):
    def setUp(self):
        self.test_file = "test_data.jsonl"
        with open(self.test_file, "w") as f:
            f.write(json.dumps({"input": "Q1", "output": "A1"}) + "\n")
            f.write(json.dumps({"input": "Q2", "output": "A2"}) + "\n")

    def tearDown(self):
        if os.path.exists(self.test_file):
            os.remove(self.test_file)

    def test_load_data(self):
        data = load_data(self.test_file)
        self.assertEqual(len(data), 2)
        self.assertEqual(data[0]["input"], "Q1")

    def test_load_data_missing(self):
        data = load_data("non_existent.jsonl")
        self.assertEqual(len(data), 0)

    def test_get_options(self):
        data = [{"input": "Q1", "output": "A1"}, {"input": "Q2", "output": "A2"}]
        options = get_options(data[0], data, 0, include_alternative=True)
        self.assertEqual(len(options), 2)
        self.assertEqual(options[0]["label"], "A")
        self.assertEqual(options[0]["response"], "A1")
        self.assertEqual(options[1]["label"], "B")
        self.assertEqual(options[1]["response"], "A2")

if __name__ == '__main__':
    unittest.main()
