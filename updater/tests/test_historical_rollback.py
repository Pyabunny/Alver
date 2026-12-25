"""Exercise historical rollback using the real snapshot and crash journal."""

import json

import pytest
from sakura_ai_updater.adapters.image import (
    ImageAdapter,
    ImageAdapterError,
    ImageCommandError,
)
from sakura_ai_updater.contract import LEGACY_DEVELOPMENT, LEGACY_STABLE
from sakura_ai_updater.deployment import _read_env_file

KEYS = (
    "SAKURA_AI_IMAGE",
    "SAKURA_SANDBOXD_IMAGE_DIGEST",
    "SAKURA_AGENT_RUNNER_IMAGE_DIGEST",
)


def original(family):
    return tuple(ref.replace("/cherrysakura0321/", "/sakura520222/") for ref in family)


class Cache:
    def __init__(self, path, refs):
        self.path = path
        self.cached = set(refs)
        self.pulls = []
        self.bad = None
        self.fail = None
        path.write_text(
            "COMPOSE_PROJECT_NAME=sakura-ai\nUNRELATED=keep\n"
            + "".join(f"{k}={v}\n" for k, v in zip(KEYS, refs, strict=True))
        )

    async def command(self, argv, **kwargs):
        ref = argv[-1]
        if argv[:3] == ["docker", "image", "inspect"]:
            if ref not in self.cached:
                raise ImageCommandError("No such image")
            repo, digest = ref.split("@")
            if ref == self.bad:
                digest = "sha256:" + "0" * 64
            return json.dumps({"RepoDigests": [repo.split(":")[0] + "@" + digest]}), ""
        if argv[:2] == ["docker", "pull"]:
            self.pulls.append(ref)
            if ref == self.fail:
                raise ImageCommandError("offline")
            self.cached.add(ref)
            return "", ""
        if argv[0] == "bash" or argv[:2] == ["docker", "compose"]:
            assert set(self.selected()) <= self.cached
            return "", ""
        raise AssertionError(argv)

    def selected(self):
        env = _read_env_file(str(self.path))
        return tuple(env[k] for k in KEYS)

    def adapter(self):
        adapter = ImageAdapter(
            str(self.path.parent / "docker/compose.yml"), str(self.path)
        )
        adapter._run_command = self.command
        adapter._project_start_script = lambda: self.path.parent / "start.sh"
        return adapter


@pytest.mark.asyncio
@pytest.mark.parametrize("family", [LEGACY_STABLE, LEGACY_DEVELOPMENT])
@pytest.mark.parametrize("missing", [None, 0, 1, 2])
async def test_prepare_and_recover_only_whole_sets(tmp_path, family, missing):
    refs = original(family)
    cache = Cache(tmp_path / "deployment.env", refs)
    if missing is not None:
        cache.cached.remove(refs[missing])
    before = cache.path.read_bytes()
    adapter = cache.adapter()
    snapshot = await adapter.prepare_rollback_snapshot(await adapter.capture_snapshot())
    assert cache.path.read_bytes() == before
    assert cache.pulls == ([] if missing is None else list(family))
    await adapter._begin_transaction(snapshot)
    cache.path.write_text("INCOMPLETE=1\n")
    await cache.adapter().recover_pending_transaction()
    assert cache.selected() == (refs if missing is None else family)
    assert "UNRELATED=keep" in cache.path.read_text()
    assert not list(tmp_path.glob("*transaction*"))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "fault", ["mixed", "digest", "partial", "repository", "bad_cache", "offline"]
)
async def test_invalid_historical_baseline_never_activates(tmp_path, fault):
    refs = list(original(LEGACY_STABLE))
    if fault == "mixed":
        refs[1] = LEGACY_STABLE[1]
    if fault == "digest":
        refs[2] = refs[2][:-1] + "0"
    if fault == "partial":
        refs[1] = ""
    if fault == "repository":
        refs = [ref.replace("sakura520222", "untrusted") for ref in refs]
    cache = Cache(tmp_path / "deployment.env", refs)
    if fault == "bad_cache":
        cache.bad = refs[2]
    if fault == "offline":
        cache.cached.remove(refs[0])
        cache.fail = LEGACY_STABLE[2]
    before = cache.path.read_bytes()
    adapter = cache.adapter()
    with pytest.raises(ImageAdapterError):
        await adapter.prepare_rollback_snapshot(await adapter.capture_snapshot())
    assert cache.path.read_bytes() == before
    assert not list(tmp_path.glob("*transaction*"))
    assert not cache.pulls or fault == "offline"


@pytest.mark.asyncio
async def test_restart_retries_failed_restore_without_replaying_old_refs(tmp_path):
    refs = original(LEGACY_STABLE)
    cache = Cache(tmp_path / "deployment.env", refs)
    adapter = cache.adapter()
    await adapter._begin_transaction(await adapter.capture_snapshot())
    cache.path.write_text("INCOMPLETE=1\n")
    cache.cached.remove(refs[2])
    cache.fail = LEGACY_STABLE[2]
    with pytest.raises(ImageCommandError):
        await cache.adapter().recover_pending_transaction()
    assert list(tmp_path.glob("*transaction*"))
    cache.fail = None
    await cache.adapter().recover_pending_transaction()
    assert cache.selected() == LEGACY_STABLE
    assert not list(tmp_path.glob("*transaction*"))
