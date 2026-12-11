"""Tiny wrapper around `gh api` so the harness needs no Python dependencies."""

import json
import subprocess


def api(path, method="GET", fields=None):
    cmd = ["gh", "api", "-X", method, path]
    for key, value in (fields or {}).items():
        flag = "-F" if value in ("true", "false") else "-f"
        cmd += [flag, f"{key}={value}"]
    out = subprocess.run(cmd, check=True, capture_output=True, text=True).stdout
    return json.loads(out) if out.strip() else None


def paged(path):
    """GET every page explicitly (gh --paginate can stop after page one)."""
    items, page = [], 1
    sep = "&" if "?" in path else "?"
    while True:
        batch = api(f"{path}{sep}per_page=100&page={page}")
        items += batch
        if len(batch) < 100:
            return items
        page += 1


def repo_for(config, name):
    """owner/repo for a provider; a provider-level "owner" overrides the default."""
    provider = config["providers"][name]
    return f"{provider.get('owner', config['owner'])}/{provider['repo']}"
