import json
import os
import re
from pathlib import Path
import subprocess
import sys

UPSTREAM = "jordan-cod/pullo"
BASELINE = "2026-11-23T20:03:06Z"
ROOT = Path(os.environ["RUNNER_TEMP"])
PLAN = ROOT / "fork-release-plan.json"
REPO = os.environ["GITHUB_REPOSITORY"]


def run(*args):
    return subprocess.check_output(args, text=True).strip()


def releases(repo):
    pages = json.loads(run("gh", "api", "--paginate", "--slurp", f"repos/{repo}/releases?per_page=100"))
    return [item for page in pages for item in page if not item["draft"]]


def merge(ref):
    if subprocess.run(["git", "merge-base", "--is-ancestor", ref, "HEAD"]).returncode == 0:
        return
    result = subprocess.run(["git", "merge", "--no-edit", ref])
    if result.returncode:
        conflicts = run("git", "diff", "--name-only", "--diff-filter=U")
        subprocess.run(["git", "merge", "--abort"], check=True)
        raise RuntimeError(f"Upstream conflicts require manual resolution; fork unchanged:\n{conflicts}")


def plan():
    run("git", "config", "user.name", "github-actions[bot]")
    run("git", "config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com")
    run("git", "fetch", "https://github.com/jordan-cod/pullo.git", "+refs/heads/main:refs/remotes/upstream/main", "+refs/tags/*:refs/upstream-tags/*")
    original = run("git", "rev-parse", "HEAD")
    merge("refs/remotes/upstream/main")
    upstream = sorted(
        (r for r in releases(UPSTREAM) if r["published_at"] >= BASELINE),
        key=lambda r: r["published_at"],
    )
    existing = {r["tag_name"] for r in releases(REPO)}
    pending = []
    for release in upstream:
        tag = f"fork-release-{release['id']}"
        if tag in existing:
            continue
        ref = "refs/upstream-tags/" + release["tag_name"]
        run("git", "check-ref-format", ref)
        merge(ref)
        pending.append({"tag": tag, "title": f"Pullo fork — {release['tag_name']}", "prerelease": release["prerelease"], "upstream": release["html_url"]})
    version = re.search(r"^## \[(\d+\.\d+\.\d+(?:-beta\.\d+)?)\]", Path("CHANGELOG.md").read_text(), re.MULTILINE)
    if not version:
        raise RuntimeError("No release version found in changelog")
    with open(os.environ["GITHUB_ENV"], "a") as env:
        env.write(f"FORK_VERSION={version.group(1)}\n")
    sha = run("git", "rev-parse", "HEAD")
    snapshot = f"fork-sync-{sha}"
    if snapshot not in existing:
        pending.insert(0, {"tag": snapshot, "title": f"Pullo fork sync — {sha[:7]}", "prerelease": True, "upstream": "https://github.com/jordan-cod/pullo/commits/main"})
    PLAN.write_text(json.dumps({"sha": sha, "original": original, "releases": pending}))
    with open(os.environ["GITHUB_OUTPUT"], "a") as output:
        output.write(f"pending={str(bool(pending)).lower()}\n")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
        summary.write(f"Merged source: `{sha}`. Pending releases: {len(pending)}.\n")


def publish():
    data = json.loads(PLAN.read_text())
    if run("git", "rev-parse", "HEAD") != data["sha"]:
        raise RuntimeError("Build commit changed after planning")
    run("git", "push", "origin", "HEAD:main")
    assets = ROOT / "fork-assets"
    for release in data["releases"]:
        notes = ROOT / "fork-notes.md"
        notes.write_text(
            f"Built from fork commit {data['sha']} after merging upstream.\n\n"
            f"Upstream reference: {release['upstream']}\n\n"
            "Includes the fork's Open Pullo on hover switch in Settings → General. "
            "This build includes all upstream main changes at sync time, which may be newer than the referenced release.\n\n"
            "Download Pullo.dmg and drag Pullo.app to Applications, or extract Pullo.zip. "
            "This personal fork build is ad-hoc signed, not Apple notarized. "
            "Built-in upstream updates are disabled so they cannot replace fork changes. "
            "Download future updates from this fork's Releases page.\n"
        )
        args = ["gh", "release", "create", release["tag"], "--repo", REPO, "--target", data["sha"],
                "--draft", "--title", release["title"], "--notes-file", str(notes),
                str(assets / "Pullo.zip"), str(assets / "Pullo.dmg"), str(assets / "SHA256SUMS")]
        if release["prerelease"]:
            args += ["--prerelease", "--latest=false"]
        else:
            args += ["--latest"]
        drafts = json.loads(run("gh", "api", "--paginate", "--slurp", f"repos/{REPO}/releases?per_page=100"))
        draft = next((r for page in drafts for r in page if r["tag_name"] == release["tag"] and r["draft"]), None)
        if draft:
            run("gh", "release", "upload", release["tag"], "--repo", REPO, "--clobber",
                str(assets / "Pullo.zip"), str(assets / "Pullo.dmg"), str(assets / "SHA256SUMS"))
        else:
            run(*args)
        run("gh", "release", "edit", release["tag"], "--repo", REPO, "--draft=false",
            "--latest=false" if release["prerelease"] else "--latest")
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            summary.write(f"Published https://github.com/{REPO}/releases/tag/{release['tag']}\n")


if __name__ == "__main__":
    {"plan": plan, "publish": publish}[sys.argv[1]]()
