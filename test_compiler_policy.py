from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from build_fullstack import compile_service
from aicode import Rejected

ROOT = Path(__file__).parent
LEGACY = ROOT / "examples" / "service.aic"
DECLARED = ROOT / "examples" / "contract" / "service-policy.aic"

class CompilerPolicyTests(unittest.TestCase):
    def test_declared_policy_emits_fixed_loopback_runtime(self):
        code = compile_service(DECLARED.read_text(), require_policy=True)
        self.assertEqual(code, compile_service(LEGACY.read_text()))
        self.assertIn('HTTPServer(("127.0.0.1",port),Handler)',code)

    def test_direct_compiler_cli_refuses_missing_or_weakened_policy(self):
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d)
            unsupported = directory / "unsupported.aic"
            unsupported.write_text(DECLARED.read_text().replace("loopback-only","allow-public"))
            for source, flags, errors in (
                (LEGACY, ["--require-policy"], "E_SERVICE_POLICY_REQUIRED"),
                (unsupported, [], "E_SERVICE_POLICY_UNSUPPORTED"),
                (unsupported, ["--require-policy"], "E_SERVICE_POLICY_UNSUPPORTED"),
            ):
                out = directory / "not-created.py"
                p = subprocess.run([sys.executable,str(ROOT/"build_fullstack.py"),str(source),str(out),*flags], capture_output=True,text=True)
                self.assertEqual(2,p.returncode)
                self.assertIn(errors,p.stderr)
                self.assertFalse(out.exists())
