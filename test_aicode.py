import subprocess
import sys
import unittest
from pathlib import Path
from aicode import Rejected, compile_program, run

ROOT = Path(__file__).resolve().parent
class AICodeTests(unittest.TestCase):
    def rejected(self, code, source):
        with self.assertRaises(Rejected) as err:
            run(source)
        self.assertEqual(code, err.exception.code)
        self.assertNotIn("FAKE_PRIVATE_VALUE", str(err.exception))

    def test_1_hello(self):
        self.assertEqual(["Hello from AI Code", "26"], run((ROOT/"examples/hello.aic").read_text()))

    def test_2_deny_direct(self):
        self.rejected("E_SECRET_OUTPUT", 'void main(){final secret x = "FAKE_PRIVATE_VALUE"; print(x);}')

    def test_3_deny_alias_and_concat(self):
        self.rejected("E_SECRET_OUTPUT", (ROOT/"examples/denied.aic").read_text())

    def test_4_deny_secret_return_as_public(self):
        self.rejected("E_RETURN_FLOW", 'text copy(secret text x){return x;} void main(){}')

    def test_5_deny_public_param_with_secret(self):
        self.rejected("E_ARGUMENT_FLOW", 'text copy(text x){return x;} void main(){final secret v="s"; print(copy(v));}')

    def test_6_propagate_through_secret_param_and_return(self):
        self.rejected("E_SECRET_OUTPUT", 'secret text copy(secret text x){return x;} void main(){print(copy("x"));}')

    def test_7_secret_arithmetic_can_run_internally(self):
        s = 'secret int f(secret int x){return x*2;} void main(){final secret a=3; final b = f(a); print(7);}'
        self.assertEqual(["7"], run(s))

    def test_8_host_actions_not_in_language(self):
        for name in ("open", "readFile", "network", "shell", "eval"):
            with self.subTest(name=name):
                self.rejected("E_CALL_DENIED", f'void main(){{print({name}("fictional"));}}')

    def test_9_recursion_rejected(self):
        self.rejected("E_CALL_DENIED", 'int f(int a){return f(a);} void main(){}')

    def test_10_missing_entrypoint(self):
        self.rejected("E_ENTRYPOINT", 'int f(){return 1;}')

    def test_11_type_mismatch(self):
        self.rejected("E_OPERATOR_TYPE", 'void main(){print(true+5);}')

    def test_12_unreachable_statement(self):
        self.rejected("E_UNREACHABLE", 'int f(){return 1; print(2);} void main(){}')

    def test_13_duplicate_binding(self):
        self.rejected("E_DUPLICATE", 'void main(){final x=1; final x=2;}')

    def test_14_precedence_and_arabic(self):
        self.assertEqual(["6", "14", "true", "أهلاً"], run('void main(){print((8-5)*2);print(2+3*4);print(true);print("أهلاً");}'))

    def test_15_budget(self):
        self.rejected("E_SOURCE_LIMIT", " " * 16_385)
        self.rejected("E_DEPTH", 'void main(){print(' + '(' * 80 + '1' + ')' * 80 + ');}')
        arms = ['int f0(int x){return x+1;}']
        arms.extend(f'int f{i}(int x){{return f{i-1}(x)+f{i-1}(x);}}' for i in range(1,18))
        self.rejected("E_RUNTIME_BUDGET", '\n'.join(arms) + 'void main(){ print(f17(1)); }')

    def test_16_exact_cli_rejection_no_partial_output(self):
        fixture = ROOT / "examples" / "no_partial.aic"
        result = subprocess.run([sys.executable, "-I", str(ROOT/"aicode.py"), "run", str(fixture)], capture_output=True, text=True, timeout=5)
        self.assertEqual((2, "", "E_SECRET_OUTPUT at line 4\n"), (result.returncode, result.stdout, result.stderr))

    def test_17_invalid_utf8_and_escapes(self):
        self.rejected("E_TEXT_LIMIT", r'void main(){print("\u001b");}')
        self.rejected("E_TEXT_LIMIT", r'void main(){print("\ud800");}')

    def test_18_runtime_limit(self):
        self.rejected("E_VALUE_LIMIT", "void main(){print(9223372036854775807+1);}")

    def test_19_diagnostic_check_success(self):
        self.assertIn("main", compile_program("void main(){}"))

if __name__ == "__main__":
    unittest.main()
