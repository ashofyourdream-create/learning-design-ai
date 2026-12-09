#!/usr/bin/env python3
"""Import the 100 original skill folders listed in manifest/skills-100.json."""
from pathlib import Path
import json, subprocess, tempfile, shutil, sys

ROOT = Path(__file__).resolve().parents[1]
rows = json.loads((ROOT / "manifest/skills-100.json").read_text(encoding="utf-8"))
DEST = ROOT / "originals"
DEST.mkdir(exist_ok=True)

def run(args, cwd=None, capture=False):
    return subprocess.run(args, cwd=cwd, check=True, text=True,
                          stdout=subprocess.PIPE if capture else None)

with tempfile.TemporaryDirectory(prefix="learning-design-ai-") as td:
    tmp = Path(td)
    by_repo = {}
    for row in rows:
        by_repo.setdefault(row["repository"], []).append(row)

    for repo, items in by_repo.items():
        local = tmp / repo.replace("/", "__")
        print(f"Cloning {repo}", flush=True)
        run(["git", "clone", "--depth", "1", "--filter=blob:none", "--sparse",
             f"https://github.com/{repo}.git", str(local)])
        tree = run(["git", "ls-tree", "-r", "--name-only", "HEAD"], cwd=local, capture=True).stdout.splitlines()
        available = set(tree)
        wanted = set()
        resolved = {}
        for row in items:
            expected = row["folder"].strip("/")
            candidate = expected + "/SKILL.md"
            if candidate in available:
                folder = expected
            else:
                matches = [p[:-len("/SKILL.md")] for p in tree
                           if p.endswith("/SKILL.md") and p.split("/")[-2] == row["skill"]]
                if len(matches) != 1:
                    raise RuntimeError(f"Cannot uniquely resolve {row['skill']} in {repo}: {matches}")
                folder = matches[0]
            resolved[row["skill"]] = folder
            wanted.add(folder)
        # Sparse-checkout the exact skill folders and root licence files.
        run(["git", "sparse-checkout", "set", "--no-cone", *sorted(wanted),
             "LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"], cwd=local)
        for row in items:
            folder = resolved[row["skill"]]
            src = local / folder
            if not (src / "SKILL.md").exists():
                raise RuntimeError(f"Missing SKILL.md after checkout: {repo}/{folder}")
            target = DEST / row["category"] / f'{row["number"]:03d}-{row["skill"]}'
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                shutil.rmtree(target)
            shutil.copytree(src, target)
            (target / "SOURCE.txt").write_text(
                f'Original repository: {repo}\n'
                f'Original path: {folder}\n'
                f'Source URL: https://github.com/{repo}/tree/main/{folder}\n'
                'Files copied without editing.\n', encoding="utf-8")
            print(f'[OK] {row["number"]:03d}/100 {row["skill"]}', flush=True)

        license_dir = ROOT / "licenses"
        license_dir.mkdir(exist_ok=True)
        for name in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"):
            p = local / name
            if p.is_file():
                shutil.copy2(p, license_dir / f'{repo.replace("/", "__")}__{name}')

    # Refresh the source map with the paths actually imported.
    source_map = []
    for row in rows:
        source_map.append({
            "number": row["number"], "phase": row["category"], "skill": row["skill"],
            "repository": row["repository"], "folder": row["folder"],
            "source_url": row["current_source_url"],
            "local_path": f'originals/{row["category"]}/{row["number"]:03d}-{row["skill"]}/'
        })
    (ROOT / "manifest/source-map.json").write_text(
        json.dumps(source_map, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

print("All 100 original skill folders imported.")
