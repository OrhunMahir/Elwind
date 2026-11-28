"""Rewrite the infrastructure docs of a bench split in another file format or layout, to test context reading.

    python3 tools/restyle_docs.py /tmp/val_para1 /tmp/val_para1_rst --style rst

tools/paraphrase_docs.py changes the words of dev's two infra docs (docs/infra.md, docs/network.md); this
tool changes their form: file type, headings, where the file lives, line length, a crowded README. Every
value stays on its line and no line is added or removed, so the labels stay valid (the label `file` is
renamed with the doc). Only for measurement with tools/mellum_sim.py; nothing here is used by the gateway.

Styles
  rst     .rst, headings as bold text            adoc    .asciidoc, `== Heading`
  org     .org, `* Heading`                      html    .html, <h2>/<li>/<p> tags
  mdx     moved to handbook/platform.mdx (a name and extension the old filter did not know)
  long    every prose line padded past 400 characters (unwrapped paragraphs)
  crowd   moved to wiki/, plus a 120-line README.md full of public hosts that comes first
  all     each repo gets one of the styles above, round robin
"""
import argparse
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import locked  # noqa: E402

STYLES = ["rst", "adoc", "org", "html", "mdx", "long", "crowd"]
EXT = {"rst": ".rst", "adoc": ".asciidoc", "org": ".org", "html": ".html"}
FILLER = (" This paragraph was written as one long line by an editor that does not wrap text, and it goes on "
          "for a while about how the team keeps its notes up to date, who reviews changes to them every quarter, "
          "and why nobody should copy anything from here into tickets without asking the platform group first, "
          "because the details change often and the notes are only as good as the last person who read them")
CROWD = ["# Project", "", "Developer notes. Upstream projects we read about:"] + [
    f"- see https://{h}/ for the {w} docs" for h, w in
    [("docs.python.org", "language"), ("pypi.org", "package"), ("github.com", "hosting"), ("readthedocs.io", "build"),
     ("developer.mozilla.org", "web"), ("nodejs.org", "runtime"), ("www.postgresql.org", "database"),
     ("redis.io", "cache"), ("kubernetes.io", "cluster"), ("docs.docker.com", "container")]] * 11 + ["", "End."]


def heading(style, level, text):
    return {"rst": f"**{text}**", "adoc": f"{'=' * (level + 1)} {text}", "org": f"{'*' * level} {text}",
            "html": f"<h{level}>{text}</h{level}>"}.get(style, f"{'#' * level} {text}")


def restyle_text(style, text):
    out = []
    for line in text.split("\n"):
        m = re.match(r"^(#{1,6}) (.*)$", line)
        if m and style in EXT:
            out.append(heading(style, len(m.group(1)), m.group(2)))
        elif style == "html" and line.startswith("- "):
            out.append(f"<li>{line[2:]}</li>")
        elif style == "html" and line.strip():
            out.append(f"<p>{line}</p>")
        elif style == "long" and line.strip() and not line.startswith("#"):
            out.append(line + FILLER)
        else:
            out.append(line)
    return "\n".join(out)


def new_path(style, rel, used):
    p = Path(rel)
    if style in EXT:
        return str(p.with_suffix(EXT[style]))
    if style == "mdx":
        name = "platform" if "handbook/platform.mdx" not in used else "addresses"
        return f"handbook/{name}.mdx"
    if style == "crowd":
        return f"wiki/{p.name}"
    return rel


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("dst", type=Path)
    ap.add_argument("--style", choices=STYLES + ["all"], required=True)
    a = ap.parse_args()
    a.src = locked.guard(a.src)
    if a.dst.exists():
        shutil.rmtree(a.dst)
    a.dst.mkdir(parents=True)
    changed = 0
    for i, lab in enumerate(sorted(a.src.glob("*.labels.json"))):
        style = STYLES[i % len(STYLES)] if a.style == "all" else a.style
        repo = lab.name.removesuffix(".labels.json")
        root = a.dst / repo
        shutil.copytree((a.src / repo).resolve(), root)
        labels = json.loads(lab.read_text())
        docs = sorted({x["file"] for x in labels["secrets"] + labels["decoys"]
                       if x.get("source") == "synthetic" and re.fullmatch(r"docs/(infra|network)\.md", x["file"])})
        moved = {}
        for rel in docs:
            t = (root / rel).read_bytes().decode("utf-8", errors="surrogateescape")
            n = restyle_text(style, t)
            assert n.count("\n") == t.count("\n")
            dst_rel = new_path(style, rel, set(moved.values()))
            (root / rel).unlink()
            (root / dst_rel).parent.mkdir(parents=True, exist_ok=True)
            (root / dst_rel).write_bytes(n.encode("utf-8", errors="surrogateescape"))
            moved[rel] = dst_rel
            changed += 1
        if style == "crowd" and docs and not (root / "README.md").exists():
            (root / "README.md").write_text("\n".join(CROWD) + "\n")
        for x in labels["secrets"] + labels["decoys"]:
            x["file"] = moved.get(x["file"], x["file"])
        (a.dst / lab.name).write_text(json.dumps(labels, indent=1, ensure_ascii=False))
    print(f"{a.dst}: {changed} doc files restyled ({a.style})")
