"""Create a portable, hash-verified, secret-safe project backup bundle.

Produces under the target directory:
1. evolving-kg-drift_<stamp>.bundle      (full git history via `git bundle create --all`)
2. working_tree_tracked_diff.patch       (exact `git diff HEAD` for modified tracked files)
3. evolving-kg-drift_repo_tree_<stamp>.zip (all source/configs/docs/decisions/reports/tests/scripts)
4. evolving-kg-drift_deliverables_<stamp>.zip (compact key M1/M2 audit & planning outputs)
5. PACKAGE_MANIFEST.json, SHA256SUMS.txt, RESTORE_AND_VERIFY.md

Strictly excludes secrets (.env*), virtualenvs (.venv*), locked test data (data/locked_test/*),
raw scraped corpora (data/raw/*), and cache/junk directories.
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import get_git_info, sha256_file, utc_now_iso  # noqa: E402

EXCLUDED_TOP_DIRS = {
    ".git",
    ".venv",
    ".venv-m1",
    "venv",
    "ENV",
    "outputs",
    "runs",
    "logs",
    "backups",
    ".claude",
    ".agents",
    ".serena",
    "graphify-out",
    "plan_context",
    ".pytest_cache",
    ".ruff_cache",
    ".pytest-tmp",
    "htmlcov",
    "Microsoft",
}
EXCLUDED_PART_NAMES = {"__pycache__", ".pytest_cache", ".ruff_cache", ".DS_Store", "Thumbs.db"}
EXCLUDED_SUFFIXES = {".pyc", ".pyo", ".pyd", ".aux", ".log", ".out", ".toc", ".lof", ".lot", ".blg", ".bbl", ".bak"}

KEY_DELIVERABLE_PATHS = [
    "outputs/m1_s49_struct_v1_audit_20261213",
    "outputs/m1_s49_round02a_recheck_20261213",
    "outputs/m1_s49_b5_triage_20261213",
    "outputs/m2_b51_preflight_20261213",
    "outputs/m2_b51a_20261213",
    "outputs/m2_b51a_stress_20261213",
    "outputs/m2_b51b_step3_20261213",
    "outputs/m2_b5_20261213/screen/manifest.json",
    "outputs/m2_b5_20261213/screen/summary.csv",
]


def _should_include_repo_file(rel: Path) -> bool:
    parts = rel.parts
    if not parts:
        return False
    top = parts[0]
    if top in EXCLUDED_TOP_DIRS or top.startswith(".pytest-") or top.startswith(".tmp-pytest-") or top.startswith("tmp-"):
        return False
    if any(p in EXCLUDED_PART_NAMES for p in parts):
        return False
    name = rel.name
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return False
    if rel.suffix.lower() in EXCLUDED_SUFFIXES:
        return False
    # Exclude heavy data dirs and strictly exclude data/locked_test contents (except README/.gitkeep)
    if top == "data":
        if len(parts) >= 2 and parts[1] == "locked_test":
            return name in {"README.md", ".gitkeep"}
        if len(parts) >= 2 and parts[1] in {
            "raw",
            "discovery",
            "stage_4_3_runs",
            "stage_4_4_runs",
            "stage_4_4",
            "evolving_kg_downstream_v3_1",
            "evolving_kg_downstream_v3_2",
            "evolving_kg_downstream_v3_3",
            "entity_map_v2",
            "m1_audit_and_gates_bundle",
            "KG_lan2",
            "KG3.1",
        }:
            return False
        if rel.suffix.lower() in {".parquet", ".tar", ".zst", ".zip", ".docx"}:
            return False
    if rel.as_posix() == "docs/audit/m1_implementation_20261004/preexisting.patch":
        return False
    if rel.suffix.lower() in {".zip", ".crdownload"} and len(parts) == 1:
        return False
    return True


def package(out: Path, stamp: str = "20261213") -> dict[str, object]:
    if out.exists():
        raise FileExistsError(f"Target package directory already exists: {out}")
    commit, dirty = get_git_info(ROOT)
    if commit == "unknown":
        raise RuntimeError("Cannot resolve git commit")
    out.mkdir(parents=True, exist_ok=False)

    # 1. Full git bundle
    bundle_path = out / f"evolving-kg-drift_{stamp}.bundle"
    subprocess.run(
        ["git", "bundle", "create", str(bundle_path), "--all"],
        cwd=str(ROOT),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    subprocess.run(
        ["git", "bundle", "verify", str(bundle_path)],
        cwd=str(ROOT),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    # 2. Exact tracked working-tree diff
    diff_res = subprocess.run(
        ["git", "diff", "HEAD"],
        cwd=str(ROOT),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    patch_path = out / "working_tree_tracked_diff.patch"
    patch_path.write_bytes(diff_res.stdout)

    status_res = subprocess.run(
        ["git", "status", "--short"],
        cwd=str(ROOT),
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    (out / "git_status_snapshot.txt").write_text(status_res.stdout, encoding="utf-8")

    # 3. Complete working-tree code/docs/configs/decisions/reports/tests archive (secret- & locked-test-safe)
    repo_zip = out / f"evolving-kg-drift_repo_tree_{stamp}.zip"
    repo_files: list[str] = []
    with zipfile.ZipFile(repo_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for dirpath, dirnames, filenames in os.walk(ROOT, topdown=True, followlinks=False):
            rel_dir = Path(dirpath).relative_to(ROOT)
            pruned: list[str] = []
            for d in sorted(dirnames):
                sub_rel = rel_dir / d if rel_dir != Path(".") else Path(d)
                top = sub_rel.parts[0]
                if (
                    top in EXCLUDED_TOP_DIRS
                    or top.startswith(".pytest-")
                    or top.startswith(".tmp-pytest-")
                    or top.startswith("tmp-")
                    or d in EXCLUDED_PART_NAMES
                ):
                    continue
                if top == "data" and len(sub_rel.parts) >= 2 and sub_rel.parts[1] in {
                    "raw",
                    "discovery",
                    "stage_4_3_runs",
                    "stage_4_4_runs",
                    "stage_4_4",
                    "evolving_kg_downstream_v3_1",
                    "evolving_kg_downstream_v3_2",
                    "evolving_kg_downstream_v3_3",
                    "entity_map_v2",
                    "m1_audit_and_gates_bundle",
                    "KG_lan2",
                    "KG3.1",
                }:
                    continue
                pruned.append(d)
            dirnames[:] = pruned
            for fn in sorted(filenames):
                path = Path(dirpath) / fn
                if path.is_symlink():
                    continue
                rel = path.relative_to(ROOT)
                if not _should_include_repo_file(rel):
                    continue
                zf.write(path, arcname=f"evolving-kg-drift/{rel.as_posix()}")
                repo_files.append(rel.as_posix())
    with zipfile.ZipFile(repo_zip, "r") as zf:
        if zf.testzip() is not None:
            raise RuntimeError("CRC failure in repo_tree zip")

    # 4. Key M1/M2 audit & planning deliverables archive
    deliv_zip = out / f"evolving-kg-drift_deliverables_{stamp}.zip"
    deliv_files: list[str] = []
    missing_deliv: list[str] = []
    with zipfile.ZipFile(deliv_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel_str in KEY_DELIVERABLE_PATHS:
            target = ROOT / rel_str
            if not target.exists():
                missing_deliv.append(rel_str)
                continue
            if target.is_file():
                zf.write(target, arcname=f"evolving-kg-drift/{rel_str}")
                deliv_files.append(rel_str)
            else:
                for p in sorted(target.rglob("*")):
                    if p.is_file():
                        sub = p.relative_to(ROOT).as_posix()
                        zf.write(p, arcname=f"evolving-kg-drift/{sub}")
                        deliv_files.append(sub)
    if missing_deliv:
        raise FileNotFoundError(f"Missing expected deliverables: {missing_deliv}")
    with zipfile.ZipFile(deliv_zip, "r") as zf:
        if zf.testzip() is not None:
            raise RuntimeError("CRC failure in deliverables zip")

    # 5. Instructions, SHA256SUMS, and manifest
    readme = (
        f"# Gói sao lưu và bàn giao dự án evolving-kg-drift ({stamp})\n\n"
        f"- **Git HEAD commit:** `{commit}` (`dirty_state={dirty}`)\n"
        f"- **Nội dung đóng gói:**\n"
        f"  1. `{bundle_path.name}` — toàn bộ lịch sử Git (mọi nhánh và tag, đã qua `git bundle verify`).\n"
        f"  2. `{repo_zip.name}` — toàn bộ cây mã nguồn làm việc hiện tại (`{len(repo_files)}` tệp: `src/`, `scripts/`, `tests/`, `configs/`, `config/`, `decisions/`, `amendments/`, `docs/`, `reports/`, `research_notes/`, `data/manifests/`).\n"
        f"  3. `{deliv_zip.name}` — `{len(deliv_files)}` tệp kết quả kiểm toán/thiết kế trọng yếu của M1 (gồm gói kiểm toán `S49-STRUCT-v1` 225 ca, sổ tái kiểm ROUND02A, phân nhóm triage) và M2 (`B5.3` phần 1, `B5.1` preflight, `B5.1a`, `B5.1b` Bước 3).\n"
        f"  4. `working_tree_tracked_diff.patch` & `git_status_snapshot.txt` — đối chiếu đầy đủ các thay đổi chưa commit so với `HEAD`.\n"
        f"- **Ngoại trừ có chủ đích (an toàn & dung lượng):** `.env` / bí mật cục bộ, `.venv/`, `data/locked_test/*` (trừ README/.gitkeep), `data/raw/*` (HTML thô), checkpoint/artifact trung gian lớn trong `outputs/` và `runs/`.\n\n"
        "## Cách khôi phục và kiểm chứng\n\n"
        "```bash\n"
        "# 1. Kiểm tra toàn vẹn SHA-256\n"
        "sha256sum -c SHA256SUMS.txt\n\n"
        f"# 2. Khôi phục lịch sử Git từ bundle\ngit clone {bundle_path.name} evolving-kg-drift-restored\n\n"
        f"# 3. Hoặc giải nén cây mã nguồn hiện tại + gói kết quả\nunzip {repo_zip.name}\nunzip {deliv_zip.name}\n"
        "```\n"
    )
    readme_path = out / "RESTORE_AND_VERIFY.md"
    readme_path.write_text(readme, encoding="utf-8")

    packaged_files = [
        bundle_path.name,
        repo_zip.name,
        deliv_zip.name,
        patch_path.name,
        "git_status_snapshot.txt",
        readme_path.name,
    ]
    hashes = {name: sha256_file(out / name) for name in packaged_files}
    sizes = {name: (out / name).stat().st_size for name in packaged_files}
    (out / "SHA256SUMS.txt").write_text(
        "".join(f"{hashes[name]}  {name}\n" for name in packaged_files),
        encoding="utf-8",
    )

    manifest = {
        "package_id": f"evolving-kg-drift_pack_{stamp}",
        "created_at": utc_now_iso(),
        "git": {"commit": commit, "dirty_state": dirty},
        "environment": {"python": platform.python_version(), "os": platform.platform()},
        "counts": {"repo_tree_files": len(repo_files), "deliverable_files": len(deliv_files)},
        "included_deliverable_roots": KEY_DELIVERABLE_PATHS,
        "excluded_for_safety_and_size": [
            ".env*",
            ".venv*/",
            "data/locked_test/* (except README.md, .gitkeep)",
            "data/raw/*",
            "large intermediate outputs/runs/logs",
        ],
        "artifacts": {name: {"sha256": hashes[name], "bytes": sizes[name]} for name in packaged_files},
        "sha256sums_file_sha256": sha256_file(out / "SHA256SUMS.txt"),
    }
    (out / "PACKAGE_MANIFEST.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"out": str(out), "counts": manifest["counts"], "sizes_bytes": sizes}, indent=2))
    return manifest


if __name__ == "__main__":
    dest = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "outputs/backups/evolving-kg-drift_20261213"
    tag = sys.argv[2] if len(sys.argv) > 2 else "20261213"
    package(dest, tag)
