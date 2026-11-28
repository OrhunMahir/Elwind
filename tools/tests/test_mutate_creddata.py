"""tools/mutate_creddata.py keeps labels exact and draws new key names from the seed.

    python3 -m unittest tools/tests/test_mutate_creddata.py
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "tools" / "mutate_creddata.py"
VALIDATE = ROOT / "holdout_synth" / "validate.py"


def make_bench(d: Path, text: str, secrets, decoys):
    (d / "r1" / "cfg").mkdir(parents=True)
    (d / "r1" / "cfg" / "a.md").write_text(text)
    (d / "r1.labels.json").write_text(json.dumps({"repo": "r1", "secrets": secrets, "decoys": decoys}))


def run(src: Path, dst: Path, seed: int, *extra):
    subprocess.run([sys.executable, str(TOOL), str(src), str(dst), "--seed", str(seed), *extra], check=True,
                   capture_output=True)
    return subprocess.run([sys.executable, str(VALIDATE), str(dst), "--no-parse"], capture_output=True, text=True)


def secret(line, form):
    return {"id": 1, "file": "cfg/a.md", "line": line, "start": 0, "end": 0, "category": "Password",
            "mutation": "none", "forms": [form], "multiline": False, "source": "creddata"}


class MutateTest(unittest.TestCase):
    def test_value_partly_overlapping_a_decoy_keeps_labels(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            make_bench(t / "src", "one\nthe code jrjh502810hrgtyQWE end\n", [secret(2, "10hrgtyQWE")],
                       [{"file": "cfg/a.md", "line": 2, "value": "jrjh502810hrgty", "source": "creddata"}])
            self.assertEqual(run(t / "src", t / "out", 5).returncode, 0)

    def test_value_inside_a_decoy_changes_both(self):
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            make_bench(t / "src", "one\nref jrjh502810hrgty and pass=jrjh5028\n", [secret(2, "jrjh5028")],
                       [{"file": "cfg/a.md", "line": 2, "value": "jrjh502810hrgty", "source": "creddata"}])
            self.assertEqual(run(t / "src", t / "out", 5).returncode, 0)
            self.assertNotIn("jrjh5028", (t / "out" / "r1" / "cfg" / "a.md").read_text())

    def test_new_key_names_depend_on_the_seed(self):
        lines = "".join(f"db_password_{i} = 'Xy{i:02d}abcdefgh'\n" for i in range(20))
        names = set()
        with tempfile.TemporaryDirectory() as t:
            t = Path(t)
            make_bench(t / "src", lines, [secret(i + 1, f"Xy{i:02d}abcdefgh") for i in range(20)], [])
            for seed in (1, 2, 3):
                self.assertEqual(run(t / "src", t / f"o{seed}", seed, "--p-rename", "1").returncode, 0)
                out = (t / f"o{seed}" / "r1" / "cfg" / "a.md").read_text()
                names.add(out.split()[0].rsplit("_", 1)[0])
        self.assertEqual(len(names), 3, names)

    def test_format_defined_values_keep_their_format(self):
        # values whose format is fixed by a public spec must stay valid examples of that format after mutation
        import re
        sys.path.insert(0, str(ROOT / "tools"))
        import mutate_creddata as m
        nkey = "SU" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567" + "ABCDEFGHIJKLMNOPQRSTUV"  # 2 + 54 base32 chars
        for seed in range(20):
            m.R.seed(seed)
            self.assertRegex(m.fresh(nkey, "NKEY Seed"), r"^SU[A-Z2-7]{54}$")
            self.assertRegex(m.fresh("AROAJ2UCCR6DPCEXAMPL", "AWS Client ID"), r"^AROA[A-Z0-9]{16}$")
            self.assertRegex(m.fresh("JBSWY3DPEHPK3PXPJBSWY3DP", "Key"), r"^[A-Z2-7]{24}$")
            fb = m.fresh("my-app-1234.firebaseio.com", "Firebase Domain")
            self.assertTrue(fb.endswith(".firebaseio.com") and fb != "my-app-1234.firebaseio.com", fb)
            self.assertTrue(re.fullmatch(r"[0-9a-f]{32}", m.fresh("0123456789abcdef0123456789abcdef", "Key")))


if __name__ == "__main__":
    unittest.main()
