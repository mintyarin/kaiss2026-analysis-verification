"""Download immutable public inputs; source files are intentionally not redistributed."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone, timedelta
import hashlib
import json
from pathlib import Path
import urllib.request

COMMIT = "2f63dae1a01d51453826fe07ef5cf6678e339588"
REPOSITORY = "https://github.com/obastani/GenAICanHarmLearning"
EXPECTED = {
    "README.md": "bfe28efc30e64d89e83665b22f671b725bd40a8106f389306912202ee1c5529c",
    "main_regressions/final_data.csv": "430055b4633eaaf87879bb38eb4b1c9425b91e1d7f529029dc1883e33d91df0a",
    "main_regressions/gpt_answers_full.csv": "728858e1009b8719dd325993badc56e8363085e429316cb0ed04eaefdae3820b",
    "main_regressions/main_analysis.R": "cc4b648ab969789e5590983f7e4f8fdcf5d83916957716df8f8bbb29d1d5449c",
    "text_analysis/check_gpt_accuracy.py": "96aeb6f2fab8a7ba9c9148730d8af17b7589da855333d731b989d41f0ba8b180",
}
AUTHOR_PDF_URL = "https://hamsabastani.github.io/education_llm.pdf"
AUTHOR_PDF_HASH = "3c480fab94d0b6e466741a181724eba2bb868015f1a16ab998894a3a61067b4a"


def fetch(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "KAISS2026-reproducibility-audit/1.0"})
    with urllib.request.urlopen(request, timeout=90) as response:
        return response.read()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def download(output: Path, include_author_pdf: bool = True) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    api_url = f"https://api.github.com/repos/obastani/GenAICanHarmLearning/commits/{COMMIT}"
    commit_metadata = json.loads(fetch(api_url))
    if commit_metadata["sha"] != COMMIT:
        raise ValueError("Commit verification failed")
    tree_url = f"https://api.github.com/repos/obastani/GenAICanHarmLearning/git/trees/{COMMIT}?recursive=1"
    tree = json.loads(fetch(tree_url))
    if tree.get("truncated"):
        raise ValueError("Incomplete upstream tree; cannot check license inventory")
    license_paths = [x["path"] for x in tree["tree"] if Path(x["path"]).name.lower().startswith(("license", "copying"))]
    manifest = {
        "repository_url": REPOSITORY,
        "commit": COMMIT,
        "commit_verified_via": api_url,
        "paper_url": "https://doi.org/10.1073/pnas.2422633122",
        "paper_full_text_url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC12232635/",
        "upstream_license_paths": license_paths,
        "redistribution": "No explicit repository LICENSE found; do not redistribute source data or upstream code in this package. Download from origin.",
        "files": [],
    }
    inputs = [(f, f"https://raw.githubusercontent.com/obastani/GenAICanHarmLearning/{COMMIT}/{f}", expected) for f, expected in EXPECTED.items()]
    if include_author_pdf:
        inputs.append(("evidence/education_llm_author.pdf", AUTHOR_PDF_URL, AUTHOR_PDF_HASH))
    for relative, url, expected in inputs:
        payload = fetch(url)
        actual = sha256(payload)
        if actual != expected:
            raise ValueError(f"SHA256 mismatch for {relative}: expected {expected}, obtained {actual}. Preserve new bytes separately and review upstream change.")
        path = output / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        now = datetime.now(timezone.utc)
        record = {"path": relative, "url": url, "bytes": len(payload), "sha256": actual,
                  "downloaded_at_utc": now.isoformat(), "downloaded_at_asia_seoul": now.astimezone(timezone(timedelta(hours=9))).isoformat()}
        manifest["files"].append(record)
        print(f"Verified download: {relative} ({len(payload)} bytes; SHA256 {actual})", flush=True)
    (output / "source_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("data/source"))
    parser.add_argument("--no-author-pdf", action="store_true")
    args = parser.parse_args()
    download(args.output, not args.no_author_pdf)
