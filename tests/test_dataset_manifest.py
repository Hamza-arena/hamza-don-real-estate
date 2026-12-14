import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from scripts.prepare_real_data import _read_manifest
from hamza_don_real_estate.pipelines.data_quality.refinement import validate_source_attestation


class SourceManifestTests(unittest.TestCase):
    def write_inputs(self, directory: Path, manifest: dict) -> tuple[Path, Path]:
        csv_path = directory / "records.csv"
        csv_path.write_text("property_id,risk_level\nP-1,low\n", encoding="utf-8")
        manifest_path = directory / "source_manifest.json"
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        return csv_path, directory

    def valid_manifest(self) -> dict:
        return {
            "source_reference": "licensed sample export",
            "provenance": "verified_real",
            "acquisition_date": "2026-01-15",
            "permitted_use_status": "licensed",
            "permitted_use_reference": "license terms URL",
            "column_map": {},
        }

    def test_manifest_requires_permission_and_acquisition_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            manifest = self.valid_manifest()
            manifest.pop("permitted_use_reference")
            csv_path, incoming = self.write_inputs(directory, manifest)
            with self.assertRaisesRegex(ValueError, "permission or terms reference"):
                _read_manifest(csv_path, incoming)

    def test_valid_manifest_records_explicit_use_basis(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            csv_path, incoming = self.write_inputs(directory, self.valid_manifest())
            manifest, path = _read_manifest(csv_path, incoming)
            self.assertEqual(manifest["permitted_use_status"], "licensed")
            self.assertEqual(path.name, "source_manifest.json")

    def test_future_acquisition_date_is_rejected(self):
        future = (date.today() + timedelta(days=1)).isoformat()
        with self.assertRaisesRegex(ValueError, "cannot be in the future"):
            validate_source_attestation(
                source_reference="documented source",
                provenance="verified_real",
                acquisition_date=future,
                permitted_use_status="public_open_data",
                permitted_use_reference="official reuse policy",
            )


if __name__ == "__main__":
    unittest.main()
