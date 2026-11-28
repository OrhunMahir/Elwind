"""Rewrite the infrastructure docs of a bench split in other words, to test context reading on new phrasings.

    python3 tools/paraphrase_docs.py bench/splits/val /tmp/val_para [--variant 1]

The hidden set uses "different disguises, phrasings and file layouts". Dev explains each repo's own
zone, network and test people with two fixed templates (docs/infra.md, docs/network.md), and the phrase
patterns in rules.mine_repo() were written against exactly those. This tool copies a split and rewrites
the hint words of those docs (never a value, never a line break), so labels stay valid and the copy
measures how much of the context recall survives a rephrasing. Variants give different wordings.
Only for measurement; nothing here is used by the gateway.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import locked  # noqa: E402

VARIANTS = {
    1: [
        (r"Production runs on our own machines in the `([^`]+)` zone\. None of these are reachable from the internet:",
         r"Everything below lives on hardware we operate under \1 and is only reachable from the office network:"),
        (r"Private zone: `([^`]+)`\. Hosts there:", r"Company-only domain \1, with these machines:"),
        (r"Our servers use the address block (\S+) \(office VPN gateway: ([\d.]+)\)\.",
         r"We own the range \1 (the office tunnel endpoint is \2)."),
        (r"Address block (\S+) belongs to us; ([\d.]+) is the VPN gateway\.",
         r"\1 is our range; \2 terminates the office tunnel."),
        (r"^## Things that are not ours", "## Partners and upstream providers"),
        (r", which they operate\.", ", hosted by that partner."),
        (r"External services \(run by others\):", "Partner endpoints:"),
        (r"One exception: (\S+) is our public website and is meant to be reachable\.",
         r"Exception: \1 serves the marketing site to everyone."),
        (r"The public status page is (\S+), the public API (\S+), and (\S+) \(our website\) is the one",
         r"Customers see \1 for status and \2 for the API, and \3 (marketing site) is the only"),
        (r"^host in our zone that is public\.", "machine under our domain that faces the internet."),
        (r"Test data uses invented customers such as ([A-ZÄÖÜ][\w-]+ [A-ZÄÖÜ][\w-]+)\.",
         r"Fixtures reference the persona \1."),
        (r"QA uses two made-up customers, (.+?) and (.+?); they are not real people\.",
         r"QA personas \1 and \2 appear in the fixtures."),
    ],
    2: [
        (r"Production runs on our own machines in the `([^`]+)` zone\. None of these are reachable from the internet:",
         r"Prod sits in our datacenter (domain \1); these boxes are firewalled off:"),
        (r"Private zone: `([^`]+)`\. Hosts there:", r"Inside \1 (VPN only):"),
        (r"Our servers use the address block (\S+) \(office VPN gateway: ([\d.]+)\)\.",
         r"Our allocation is \1, and \2 is where the site-to-site link lands."),
        (r"Address block (\S+) belongs to us; ([\d.]+) is the VPN gateway\.",
         r"Allocated to us: \1. Remote access enters via \2."),
        (r"^## Things that are not ours", "## Vendors"),
        (r", which they operate\.", ", their system."),
        (r"External services \(run by others\):", "Vendors we call:"),
        (r"One exception: (\S+) is our public website and is meant to be reachable\.",
         r"Note: \1 is internet-facing on purpose (homepage)."),
        (r"The public status page is (\S+), the public API (\S+), and (\S+) \(our website\) is the one",
         r"Open to the world: \1 (status), \2 (API) and \3 (homepage), the single exposed"),
        (r"^host in our zone that is public\.", "name under our domain."),
        (r"Test data uses invented customers such as ([A-ZÄÖÜ][\w-]+ [A-ZÄÖÜ][\w-]+)\.",
         r"Demo accounts belong to \1, a persona."),
        (r"QA uses two made-up customers, (.+?) and (.+?); they are not real people\.",
         r"Seed data: \1 and \2 (personas)."),
    ],
}


def rewrite(text: str, rules) -> str:
    out = []
    for line in text.split("\n"):
        for pat, rep in rules:
            line = re.sub(pat, rep, line)
        out.append(line)
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("src", type=Path)
    ap.add_argument("dst", type=Path)
    ap.add_argument("--variant", type=int, default=1, choices=sorted(VARIANTS))
    ap.add_argument("--judge", action="store_true", help="judge only, with ELWIND_JUDGE=1: allow the locked test split")
    a = ap.parse_args()
    a.src = locked.guard(a.src, a.judge)
    if a.dst.exists():
        shutil.rmtree(a.dst)
    a.dst.mkdir(parents=True)
    changed = 0
    for lab in sorted(a.src.glob("*.labels.json")):
        repo = lab.name.removesuffix(".labels.json")
        shutil.copytree((a.src / repo).resolve(), a.dst / repo)
        shutil.copy(lab.resolve(), a.dst / lab.name)
        for p in (a.dst / repo).rglob("*.md"):
            t = p.read_bytes().decode("utf-8", errors="surrogateescape")
            n = rewrite(t, VARIANTS[a.variant])
            assert n.count("\n") == t.count("\n")
            if n != t:
                changed += 1
                p.write_bytes(n.encode("utf-8", errors="surrogateescape"))
    print(f"{a.dst}: {changed} doc files rephrased (variant {a.variant})")
