import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from hamza_don_real_estate.pipelines.training.synthetic_training import (
    _load_task_data,
    _shared_validation_property_ids,
    _split,
)


class SharedTrainingSplitTests(unittest.TestCase):
    def setUp(self):
        self.loaded = {
            name: _load_task_data(name)
            for name in ("risk", "valuation", "profit")
        }
        self.frames = {name: value[0] for name, value in self.loaded.items()}

    def test_all_specialists_receive_the_same_property_holdout(self):
        validation_ids = _shared_validation_property_ids(self.frames)
        self.assertEqual(len(validation_ids), 600)
        splits = {
            name: _split(frame, validation_ids)
            for name, frame in self.frames.items()
        }
        for train_frame, validation_frame in splits.values():
            self.assertEqual(len(train_frame), 2400)
            self.assertEqual(len(validation_frame), 600)
            self.assertFalse(set(train_frame.property_id) & set(validation_frame.property_id))
            self.assertEqual(set(validation_frame.property_id), validation_ids)
        self.assertEqual(
            splits["risk"][1].risk_level.value_counts().to_dict(),
            {"low": 300, "high": 300},
        )

    def test_mismatched_property_populations_are_rejected(self):
        mismatched = {name: frame.copy() for name, frame in self.frames.items()}
        mismatched["profit"] = mismatched["profit"].iloc[:-1].copy()
        with self.assertRaisesRegex(ValueError, "property IDs do not match"):
            _shared_validation_property_ids(mismatched)


if __name__ == "__main__":
    unittest.main()
