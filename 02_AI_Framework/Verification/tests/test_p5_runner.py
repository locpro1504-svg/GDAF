"""Extra P5 tests: tool discovery, scrubbed environment, process execution limits, redaction, CLI."""
import io
import os
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import gdaf_p5  # noqa: E402,F401  (adds P4 to sys.path)
from gdaf_p5 import __main__ as cli  # noqa: E402
from gdaf_p5 import runner  # noqa: E402


class TmpCase(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.root = self.tmp / "GDAF"
        self.root.mkdir()
        self.home = self.tmp / "home"
        self.home.mkdir()

    def touch(self, rel, root=None):
        p = (root or self.root) / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text("x")
        return p


class FindTools(TmpCase):
    def test_env_override_wins_when_file_exists(self):
        exe = self.touch("custom/mylint")
        t = runner.find_tools(self.root, {"GDAF_GDLINT": str(exe), "PATH": ""})
        self.assertEqual(t["gdlint"], [str(exe)])

    def test_env_override_to_missing_file_means_not_found(self):
        t = runner.find_tools(self.root, {"GDAF_GDLINT": str(self.tmp / "nope"), "PATH": ""})
        self.assertIsNone(t["gdlint"])

    def test_venv_is_searched(self):
        exe = self.touch(".venv/Scripts/gdlint.exe")
        t = runner.find_tools(self.root, {"PATH": ""})
        self.assertEqual(t["gdlint"], [str(exe)])
        self.assertIsNone(t["gdformat"])
        self.assertIsNone(t["ruff"])

    def test_godot_in_tools_prefers_console_build(self):
        self.touch("tools/Godot_v4.3_win64.exe")
        console = self.touch("tools/Godot_v4.3_win64_console.exe")
        t = runner.find_tools(self.root, {"PATH": ""})
        self.assertEqual(t["godot"], [str(console)])

    def test_godot_env_override_beats_tools_folder(self):
        self.touch("tools/Godot_v4.3_win64_console.exe")
        mine = self.touch("elsewhere/godot")
        t = runner.find_tools(self.root, {"GDAF_GODOT": str(mine), "PATH": ""})
        self.assertEqual(t["godot"], [str(mine)])

    def test_unrelated_files_in_tools_are_ignored(self):
        self.touch("tools/readme.txt")
        self.touch("tools/godot_notes.md")
        self.assertIsNone(runner.find_tools(self.root, {"PATH": ""})["godot"])

    @unittest.skipIf(sys.platform == "win32", "needs an executable-bit file on PATH")
    def test_path_lookup(self):
        bindir = self.tmp / "bin"
        exe = self.touch("bin/ruff", self.tmp)
        exe.chmod(0o755)
        t = runner.find_tools(self.root, {"PATH": str(bindir)})
        self.assertEqual(t["ruff"], [str(exe)])


class CleanEnv(TmpCase):
    def test_no_inherited_credentials_and_home_is_redirected(self):
        leak = {"ANTHROPIC_API_KEY": "sk-test", "GITHUB_TOKEN": "x", "AWS_SECRET_ACCESS_KEY": "y", "PATH": "/bin"}
        with mock.patch.dict(os.environ, leak, clear=False):
            env = runner.clean_env(self.home)
        for k in ("ANTHROPIC_API_KEY", "GITHUB_TOKEN", "AWS_SECRET_ACCESS_KEY"):
            self.assertNotIn(k, env)
        self.assertEqual(env["PATH"], "/bin")
        for k in ("HOME", "USERPROFILE", "TEMP", "TMP", "APPDATA"):
            self.assertTrue(Path(env[k]).is_dir())
            self.assertEqual(Path(env[k]).parent, self.home)
        self.assertEqual(env["PYTHONDONTWRITEBYTECODE"], "1")


class RunProcess(TmpCase):
    def py(self, code):
        return [sys.executable, "-c", code]

    def test_success_captures_output(self):
        code, text = runner.run(self.py("print('hello')"), self.root, self.home, 30)
        self.assertEqual(code, 0)
        self.assertIn("hello", text)

    def test_nonzero_exit_is_reported(self):
        code, _ = runner.run(self.py("import sys; sys.exit(3)"), self.root, self.home, 30)
        self.assertEqual(code, 3)

    def test_launch_failure_returns_none(self):
        code, text = runner.run([str(self.tmp / "does_not_exist")], self.root, self.home, 30)
        self.assertIsNone(code)
        self.assertIn("cannot start", text)

    def test_timeout_kills_the_process(self):
        code, text = runner.run(self.py("import time; time.sleep(60)"), self.root, self.home, 1)
        self.assertIsNone(code)
        self.assertIn("TIMEOUT", text)

    def test_child_does_not_see_parent_credentials(self):
        with mock.patch.dict(os.environ, {"ANTHROPIC_API_KEY": "sk-test"}):
            _, text = runner.run(self.py("import os; print(os.environ.get('ANTHROPIC_API_KEY'))"),
                                 self.root, self.home, 30)
        self.assertIn("None", text)

    def test_stdin_is_closed(self):
        code, text = runner.run(self.py("import sys; print(repr(sys.stdin.read()))"), self.root, self.home, 30)
        self.assertEqual(code, 0)
        self.assertIn("''", text)

    def test_output_is_truncated(self):
        with mock.patch.object(runner, "MAX_LOG", 100):
            _, text = runner.run(self.py("print('a' * 5000)"), self.root, self.home, 30)
        self.assertIn("output truncated", text)
        self.assertLess(len(text), 300)

    def test_crlf_is_normalised(self):
        _, text = runner.run(self.py("import sys; sys.stdout.buffer.write(b'a\\r\\nb\\r\\n')"),
                             self.root, self.home, 30)
        self.assertNotIn("\r", text)


class Redact(unittest.TestCase):
    def test_secret_line_is_removed_other_lines_kept(self):
        key = "AKIA" + "B" * 16
        out = runner.redact(f"first\nleak {key}\nlast")
        self.assertEqual(out.split("\n")[0], "first")
        self.assertEqual(out.split("\n")[2], "last")
        self.assertNotIn(key, out)
        self.assertIn("possible secret", out.split("\n")[1])

    def test_clean_text_is_unchanged(self):
        text = "line one\nline two\n"
        self.assertEqual(runner.redact(text), text)

    def test_several_secret_kinds(self):
        text = "-----BEGIN RSA PRIVATE KEY-----\nok\n" + "gh" + "p_" + "a" * 36
        out = runner.redact(text)
        self.assertNotIn("BEGIN RSA", out)
        self.assertNotIn("a" * 36, out)
        self.assertIn("ok", out)


class AskHuman(unittest.TestCase):
    def tty(self, answer=None, exc=None):
        fake_in = mock.Mock(isatty=lambda: True)
        fake_out = mock.Mock(isatty=lambda: True, write=lambda s: len(s), flush=lambda: None)
        inp = mock.Mock(side_effect=exc) if exc else mock.Mock(return_value=answer)
        return mock.patch.multiple(sys, stdin=fake_in, stdout=fake_out), mock.patch("builtins.input", inp)

    def test_refused_without_a_terminal(self):
        with mock.patch.object(sys, "stdin", io.StringIO("GDAF-20261221-0001\n")):
            self.assertFalse(cli.ask_human("GDAF-20261221-0001", "0" * 64))

    def test_accepts_exact_task_id(self):
        a, b = self.tty("GDAF-20261221-0001")
        with a, b:
            self.assertTrue(cli.ask_human("GDAF-20261221-0001", "0" * 64))

    def test_rejects_anything_else(self):
        for ans in ("", "y", "yes", "gdaf-20261221-0001", "GDAF-20261221-0002"):
            a, b = self.tty(ans)
            with a, b:
                self.assertFalse(cli.ask_human("GDAF-20261221-0001", "0" * 64), ans)

    def test_eof_and_interrupt_mean_no(self):
        for exc in (EOFError, KeyboardInterrupt):
            a, b = self.tty(exc=exc)
            with a, b:
                self.assertFalse(cli.ask_human("GDAF-20261221-0001", "0" * 64))


class IdValidation(TmpCase):
    def test_ids_with_trailing_newline_are_blocked(self):
        from gdaf_p5 import verify as V
        good_t, good_i = "GDAF-20261221-0001", "imp-20261221T010203Z-abcd1234"
        for t, i in ((good_t + "\n", good_i), (good_t, good_i + "\n"), ("", good_i), (None, good_i)):
            res = V.verify(self.root, t, i, confirm=lambda *a: True, tools={})
            self.assertEqual(res["overall"], "BLOCKED", repr((t, i)))
            self.assertEqual(res["findings"][0]["code"], "ID_INVALID")


class MainCli(unittest.TestCase):
    RESULT = {"findings": [{"level": "WARN", "code": "X", "msg": "m"}],
              "layers": [{"name": "python_unittest", "status": "PASS", "reason": ""},
                         {"name": "gdscript_lint", "status": "SKIPPED", "reason": "no .gd"},
                         {"name": "godot_headless", "status": "FAIL", "reason": "boom"}]}

    def run_main(self, overall):
        res = dict(self.RESULT, overall=overall)
        buf = io.StringIO()
        with mock.patch.object(cli, "verify", return_value=res) as v, redirect_stdout(buf):
            code = cli.main(["--root", "R", "verify", "--task", "T", "--import-id", "I", "--timeout", "7"])
        return code, buf.getvalue(), v

    def test_exit_codes(self):
        for overall, want in (("PASS", 0), ("FAILED", 1), ("BLOCKED", 2)):
            code, _, _ = self.run_main(overall)
            self.assertEqual(code, want, overall)

    def test_output_and_arguments(self):
        code, out, v = self.run_main("FAILED")
        self.assertEqual(code, 1)
        self.assertIn("[WARN] X: m", out)
        self.assertIn("[PASS] python_unittest", out)
        self.assertIn("[SKIP] gdscript_lint: no .gd", out)
        self.assertIn("[FAIL] godot_headless: boom", out)
        self.assertIn("[RESULT] verify: FAILED", out)
        self.assertIn("not human approval", out)
        args, kwargs = v.call_args
        self.assertEqual(args, ("R", "T", "I"))
        self.assertEqual(kwargs["timeout"], 7)
        self.assertIs(kwargs["confirm"], cli.ask_human)

    def test_missing_required_arguments_exit_2(self):
        with self.assertRaises(SystemExit) as cm, redirect_stdout(io.StringIO()), \
                mock.patch.object(sys, "stderr", io.StringIO()):
            cli.main(["verify"])
        self.assertEqual(cm.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
