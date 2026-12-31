"""Unit tests for exact scoring, without model calls."""
import importlib.util
import unittest
from pathlib import Path

spec=importlib.util.spec_from_file_location("runner",Path(__file__).with_name("run.py"))
runner=importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)

class ExactScoringTests(unittest.TestCase):
    def test_json_order_and_numbers(self):
        x=runner.score(7,'{"b":null,"a":1.0}','{"a":1,"b":null}')
        self.assertTrue(x["strict"])
    def test_no_extra_keys_or_duplicate_keys(self):
        for output in ['{"x":1,"x":1}','{"x":1,"y":2}']:
            self.assertFalse(runner.score(7,output,'{"x":1}')["strict"])
    def test_no_type_coercion(self):
        for output in ['{"x":true}','{"x":"1"}','{"x":null}']:
            self.assertFalse(runner.score(7,output,'{"x":1}')["strict"])
    def test_fence_separate(self):
        x=runner.score(7,'```json\n{"x":1}\n```','{"x":1}')
        self.assertFalse(x["strict"])
        self.assertTrue(x["fence_tolerant"])
        self.assertFalse(runner.score(7,'extra text\n{"x":1}','{"x":1}')["fence_tolerant"])
    def test_date_exact(self):
        self.assertTrue(runner.score(8,'2024-03-04','2024-03-04')["strict"])
        self.assertFalse(runner.score(8,'2024-04-03','2024-03-04')["strict"])
    def test_no_fake_reference_judgments(self):
        self.assertIsNone(runner.score(1,'answer','reference')["strict"])

if __name__ == "__main__":
    unittest.main()
