"""Clone or pull a git repo (GitHub or Bitbucket) and return the HEAD commit SHA."""
from __future__ import annotations

import subprocess
from pathlib import Path
from urllib.parse import quote


def _build_auth_url(repo_url: str, token: str, username: str) -> str:
    """
    Build an authenticated HTTPS clone URL for the given host.

    - GitHub:    https://x-access-token:{token}@github.com/owner/repo.git
    - Bitbucket: https://{email}:{token}@bitbucket.org/...   (Personal API token)
                 https://x-token-auth:{token}@bitbucket.org/... (access token)
    """
    repo_url = repo_url.rstrip("/")
    if not repo_url.endswith(".git"):
        repo_url += ".git"

    encoded_token = quote(token, safe="")

    if "github.com" in repo_url:
        credential = f"x-access-token:{encoded_token}"
    elif username:
        # Bitbucket Personal API token scheme
        credential = f"{quote(username, safe='')}:{encoded_token}"
    else:
        # Bitbucket access token / app password scheme
        credential = f"x-token-auth:{encoded_token}"

    return repo_url.replace("https://", f"https://{credential}@")


def clone_or_pull(repo_url: str, token: str, dest: Path, username: str = "") -> str:
    """
    Clone the repo if *dest* is empty, otherwise pull latest.
    Returns the HEAD commit SHA (full 40-char hex string).
    """
    auth_url = _build_auth_url(repo_url, token, username)
    encoded_token = quote(token, safe="")
    dest.parent.mkdir(parents=True, exist_ok=True)

    if (dest / ".git").exists():
        result = subprocess.run(
            ["git", "-C", str(dest), "pull", "--ff-only"],
            capture_output=True,
            text=True,
        )
    else:
        result = subprocess.run(
            ["git", "clone", "--depth", "1", auth_url, str(dest)],
            capture_output=True,
            text=True,
        )

    if result.returncode != 0:
        safe_err = (
            result.stderr.replace(token, "[REDACTED]")
            .replace(encoded_token, "[REDACTED]")
        )
        raise RuntimeError(f"git error (exit {result.returncode}):\n{safe_err}")

    sha_result = subprocess.run(
        ["git", "-C", str(dest), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    )
    return sha_result.stdout.strip()
