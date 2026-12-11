"""Tests for the bench/ grading harness configuration."""

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bench"))
from gh import repo_for  # noqa: E402


class RepoForTests(unittest.TestCase):
    def test_provider_owner_overrides_default(self):
        config = {"owner": "1Kwadwo", "providers": {
            "proofline": {"repo": "bench-proofline", "owner": "Harrison-bench"},
            "greptile": {"repo": "bench-greptile"}}}
        self.assertEqual(repo_for(config, "proofline"), "Harrison-bench/bench-proofline")
        self.assertEqual(repo_for(config, "greptile"), "1Kwadwo/bench-greptile")

    def test_real_config_points_proofline_at_its_org(self):
        config = json.loads((ROOT / "bench/providers.json").read_text())
        self.assertEqual(repo_for(config, "proofline"), "Harrison-bench/bench-proofline")


if __name__ == "__main__":
    unittest.main()
