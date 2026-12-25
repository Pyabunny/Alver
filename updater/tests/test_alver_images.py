"""Release and development manifests must bind each digest to the correct package."""

import json
from pathlib import Path

import pytest
from sakura_ai_updater.contract import (
    LEGACY_DEVELOPMENT,
    LEGACY_STABLE,
    MANIFEST_ANNOTATION,
    PUBLISH_REPOSITORIES,
    REPOSITORIES,
    parse_deployment_manifest,
    validate_local_sandbox_pair,
)
from sakura_ai_updater.registry import (
    RegistryClient,
    RegistryTargetError,
    parse_development_target,
    parse_stable_target,
)
from sakura_ai_updater.release_client import (
    SandboxManifestInvalidError,
    parse_sandbox_manifest,
)

REVISION = "b" * 40
DIGEST = "sha256:" + "a" * 64


def refs(family):
    return {
        "sandboxd_image": family["sandboxd"] + "@" + DIGEST,
        "runner_image": family["runner"] + "@sha256:" + "c" * 64,
    }


def stable(pair):
    return {
        "schema_version": 1,
        "manifest": "agent-sandbox",
        "channel": "stable",
        "version": "3.2.7",
        **pair,
    }


def development(pair):
    return {
        "schema_version": 1,
        "channel": "development",
        "version": "3.2.7",
        "revision": REVISION,
        "tag": "dev-20261213105500-v3.2.7-" + REVISION,
        **pair,
    }


@pytest.mark.parametrize("family", [PUBLISH_REPOSITORIES, REPOSITORIES])
@pytest.mark.asyncio
async def test_registry_uses_actual_packages_for_both_channels(monkeypatch, family):
    pair = refs(family)
    manifest = parse_sandbox_manifest(stable(pair), expected_version="3.2.7")
    client = RegistryClient(family["web"])
    contract = development(pair)
    index = {"annotations": {MANIFEST_ANNOTATION: json.dumps(contract)}}
    target = parse_development_target(
        {**contract, "repository": family["web"], "digest": DIGEST}
    )
    calls = []

    def read(repository, digest, token, **expected):
        calls.append((repository, digest))
        assert expected["expected_revision"] == REVISION
        assert expected["expected_version"] == "3.2.7"
        return digest

    monkeypatch.setattr(client, "_token_sync", lambda name: "fixture")
    monkeypatch.setattr(client, "_revision_sync", lambda *args: REVISION)
    monkeypatch.setattr(client, "_image_reference_sync", read)
    monkeypatch.setattr(
        client,
        "_manifest_response_sync",
        lambda *args: (index, {"docker-content-digest": DIGEST}),
    )
    resolved = await client.resolve_development_sandbox_pair(target)
    assert resolved.sandboxd_ref == manifest.sandboxd_ref
    assert resolved.runner_ref == manifest.runner_ref
    expected = [tuple(ref.split("@")) for ref in pair.values()]
    assert calls == expected
    calls.clear()
    release = parse_stable_target(
        {
            "channel": "stable",
            "version": "3.2.7",
            "tag": "v3.2.7",
            "digest": DIGEST,
            "repository": family["web"],
        }
    )
    assert (
        await client.verify_stable_deployment(
            release, manifest.sandboxd_ref, manifest.runner_ref
        )
        == REVISION
    )
    assert calls == [(family["web"], DIGEST), *expected]


@pytest.mark.parametrize(
    "invalid",
    [
        refs(REPOSITORIES)["runner_image"],
        refs(PUBLISH_REPOSITORIES)["sandboxd_image"],
        "ghcr.io/pyabunny/alver-agent-runner:latest",
        "ghcr.io/example/alver-agent-runner@" + DIGEST,
    ],
)
def test_reject_mixed_swapped_mutable_and_untrusted_pairs(invalid):
    pair = {**refs(PUBLISH_REPOSITORIES), "runner_image": invalid}
    with pytest.raises(SandboxManifestInvalidError):
        parse_sandbox_manifest(stable(pair))
    payload = {"annotations": {MANIFEST_ANNOTATION: json.dumps(development(pair))}}
    with pytest.raises(ValueError):
        parse_deployment_manifest(
            payload, channel="development", version="3.2.7", revision=REVISION
        )


@pytest.mark.parametrize("deployment", [LEGACY_STABLE, LEGACY_DEVELOPMENT])
def test_historical_transport_is_for_exact_local_recovery_only(deployment):
    web, daemon, runner = deployment
    shell = (Path(__file__).resolve().parents[2] / "start.sh").read_text(
        encoding="utf8"
    )
    for pin in deployment:
        assert f"='{pin}'" in shell
    validate_local_sandbox_pair(daemon, runner)
    with pytest.raises(ValueError):
        validate_local_sandbox_pair(
            daemon, runner[:-1] + ("0" if runner[-1] != "0" else "1")
        )
    with pytest.raises(ValueError):
        RegistryClient(web.partition(":")[0])
    with pytest.raises(SandboxManifestInvalidError):
        parse_sandbox_manifest(
            stable({"sandboxd_image": daemon, "runner_image": runner})
        )


@pytest.mark.asyncio
async def test_alias_and_digest_must_both_match_before_acceptance(monkeypatch):
    client = RegistryClient(PUBLISH_REPOSITORIES["web"])
    monkeypatch.setattr(client, "_token_sync", lambda name: "fixture")
    wrong = DIGEST[:-1] + "0"
    monkeypatch.setattr(client, "_manifest_sync", lambda tag, token: DIGEST)
    with pytest.raises(RegistryTargetError, match="does not match"):
        await client.resolve_stable_target("3.2.7", expected_digest=wrong)
    monkeypatch.setattr(
        client,
        "_manifest_sync",
        lambda tag, token: wrong if tag == "latest" else DIGEST,
    )
    with pytest.raises(RegistryTargetError, match="latest"):
        await client.resolve_stable_target("3.2.7", expected_digest=DIGEST)
