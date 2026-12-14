import argparse
import json
import subprocess
from urllib.parse import quote


def gh(*args, **kwargs):
    return subprocess.run(["gh", *args], text=True, **kwargs)


def publish_release(tag, commit, ref_type):
    archive = f"ANCAD_Latex2CAD-manual-install-{tag}.zip"
    release = gh("release", "view", tag, "--json", "isDraft,assets", capture_output=True)
    if release.returncode == 0:
        existing = json.loads(release.stdout)
        if existing["isDraft"]:
            raise RuntimeError(f"A draft for {tag} already exists. Review it before retrying publication.")
        if not any(asset["name"] == archive and asset["state"] == "uploaded" for asset in existing["assets"]):
            raise RuntimeError(f"Release {tag} exists without the uploaded asset {archive}.")
        print(f"Release {tag} already contains {archive}.")
        return

    target = ["--verify-tag"]
    if ref_type == "branch":
        ref = f"refs/tags/{tag}"
        matching_ref = gh(
            "api", f"repos/{{owner}}/{{repo}}/git/matching-refs/tags/{tag}",
            "--paginate", "--jq", f".[] | select(.ref == {json.dumps(ref)}) | .ref",
            stdout=subprocess.PIPE, check=True,
        ).stdout.strip()
        if matching_ref:
            tagged_commit = gh(
                "api", f"repos/{{owner}}/{{repo}}/commits/{quote(ref, safe='')}", "--jq", ".sha",
                stdout=subprocess.PIPE, check=True,
            ).stdout.strip()
            if tagged_commit != commit:
                raise RuntimeError(f"Tag {tag} points to {tagged_commit}, but this ZIP was built from {commit}.")
        else:
            target = ["--target", commit]

    gh(
        "release", "create", tag, archive, *target,
        "--title", f"ANCAD_Latex2CAD {tag}",
        "--notes", "Ручная установка ANCAD_Latex2CAD для AutoCAD 2020–2024 x64. Инструкция INSTALL.md находится в ZIP.",
        check=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Publish the verified AutoCAD release ZIP.")
    parser.add_argument("tag")
    parser.add_argument("commit")
    parser.add_argument("ref_type", choices=("branch", "tag"))
    args = parser.parse_args()
    try:
        publish_release(args.tag, args.commit, args.ref_type)
    except RuntimeError as error:
        parser.exit(1, f"{error}\n")
