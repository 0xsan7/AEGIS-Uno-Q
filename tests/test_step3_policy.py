"""Compile and execute the actual MCU policy header on the host; no hardware."""

from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SharedCppPolicy(unittest.TestCase):
    def test_deterministic_policy_suite(self):
        compiler = shutil.which("clang++") or shutil.which("g++")
        self.assertIsNotNone(compiler, "host C++ compiler required; do not silently skip safety tests")
        with tempfile.TemporaryDirectory(prefix="aegis-step3-policy-") as directory:
            executable = str(Path(directory) / "policy-tests")
            subprocess.run([compiler, "-std=c++17", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", "-fno-sanitize-recover=all",
                            "-I", str(ROOT / "apps/step3/sketch"),
                            str(ROOT / "tests/step3_policy_test.cpp"), "-o", executable], check=True)
            subprocess.run([executable], check=True)


if __name__ == "__main__":
    unittest.main()
