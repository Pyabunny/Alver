"""Alver rename boundaries, including old installations and published content."""

import json
import os
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from sakura_ai_updater.contract import PUBLISH_REPOSITORY, REPOSITORIES
from sakura_ai_updater.registry import parse_development_target

from backend.api.v1 import version
from backend.core import branding
from backend.core.build_info import deployed_web_repository
from backend.services.check_run_service import CheckRunService
from backend.services.container_registry import ContainerRegistryClient
from backend.services.pr_body import strip_sakura_generated_sections
from tests.platform_support import posix_bash

ROOT = Path(__file__).parents[1]
DIGEST = "sha256:" + "a" * 64
REVISION = "b" * 40
DEV_TAG = f"dev-20261201000000-v3.3.0-{REVISION}"


@pytest.mark.parametrize("english", [True, False])
@pytest.mark.parametrize("old", ["Sakura520222/Sakura-AI", "Pyabunny/Sakura-AI"])
def test_old_review_footer_is_not_duplicated(old, english):
    assert branding.canonical_repository(old.lower()) == "Pyabunny/Alver"
    assert branding.canonical_repository("team/Sakura-AI") == "team/Sakura-AI"
    assert branding.SAKURA_AI_REPO_URL == "https://github.com/Pyabunny/Alver"
    signed = branding.append_review_signature("review", english)
    assert "[Alver](https://github.com/Pyabunny/Alver)" in signed
    historical = signed.replace("[Alver]", "[Sakura AI]").replace("Pyabunny/Alver", old)
    assert branding.append_review_signature(historical, english) == historical


def test_github_object_identities_survive_rename():
    assert CheckRunService.OWNED_CHECK_NAMES == (
        "Sakura AI Review",
        "Sakura AI - Analysis",
        "Sakura AI - Findings",
    )
    assert CheckRunService.EXTERNAL_ID_PREFIX == "sakura-ai"
    pr = "owner\n<!-- sakura-ai-summary-start -->old<!-- sakura-ai-summary-end -->"
    assert strip_sakura_generated_sections(pr) == "owner"


def test_registry_stays_on_existing_installation_until_package_is_pinned(monkeypatch):
    assert PUBLISH_REPOSITORY == "ghcr.io/pyabunny/alver"
    assert REPOSITORIES["web"] == "ghcr.io/sakura520222/sakura-ai"
    for image in (
        "",
        f"{PUBLISH_REPOSITORY}:latest",
        f"example.org/alver:v3.3.0@{DIGEST}",
    ):
        monkeypatch.setenv("SAKURA_AI_IMAGE", image)
        assert deployed_web_repository() == REPOSITORIES["web"]
    monkeypatch.setenv("SAKURA_AI_IMAGE", f"{PUBLISH_REPOSITORY}:{DEV_TAG}@{DIGEST}")
    assert (
        ContainerRegistryClient(deployed_web_repository()).repository
        == PUBLISH_REPOSITORY
    )


@pytest.mark.asyncio
async def test_catalog_selects_repository_server_side(monkeypatch):
    target = {
        "channel": "stable",
        "version": "3.3.0",
        "tag": "v3.3.0",
        "digest": DIGEST,
    }
    catalog = {"repository": PUBLISH_REPOSITORY, "heads": {"stable": target}}
    client = SimpleNamespace(list_images=AsyncMock(return_value=catalog))
    monkeypatch.setattr(version, "_get_registry_client", lambda: client)
    selected, error = await version._resolve_catalog_target({"target": target})
    assert error is None and selected == {**target, "repository": PUBLISH_REPOSITORY}
    selected, error = await version._resolve_catalog_target(
        {"target": {**target, "repository": REPOSITORIES["web"]}}
    )
    assert selected is None and error.status_code == 409


@pytest.mark.parametrize("repository", [REPOSITORIES["web"], PUBLISH_REPOSITORY])
def test_host_script_passes_the_pinned_repository_to_updater(repository):
    result = subprocess.run(
        [posix_bash()],
        cwd=ROOT,
        env={**os.environ, "_START_SH_SOURCED": "1", "TERM": "dumb"},
        input=f"""set -euo pipefail
source ./start.sh
production_web_reference_is_safe '{repository}:v3.3.0@{DIGEST}'
[[ $(sandbox_release_version_from_reference '{repository}:v3.3.0@{DIGEST}') == 3.3.0 ]]
production_dev_web_reference_is_safe '{repository}:{DEV_TAG}@{DIGEST}'
updater_development_target_body '{repository}:{DEV_TAG}@{DIGEST}'
""".encode(),
        capture_output=True,
        check=True,
    )
    target = parse_development_target(json.loads(result.stdout)["target"])
    assert target.repository == repository


def test_claude_imports_guides_and_commands_are_synchronized():
    commands = []
    for suffix in ("", "_EN"):
        guide = f"AGENTS{suffix}.md"
        entry = (ROOT / f"CLAUDE{suffix}.md").read_text(encoding="utf-8")
        assert entry.strip() == f"@{guide}"
        text = (ROOT / guide).read_text(encoding="utf-8")
        assert len(re.findall(r"^## \d+\.", text, re.MULTILINE)) == 8
        commands.append(re.findall(r"```bash\n(.*?)```", text, re.DOTALL))
    assert commands[0] and commands[0] == commands[1]
