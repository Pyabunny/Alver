"""Shared, dependency-free deployment contract for publisher, Web and host."""

import json
import re

DEPLOYMENT_CAPABILITIES = frozenset({
    "three-image-transaction-v1", "deployment-reconcile-v1", "deployment-manifest-v1",
})
MANIFEST_ANNOTATION = "com.sakura-ai.deployment.v1"
# Existing installations may still refer to the original package.
PUBLISH_REPOSITORY = "ghcr.io/pyabunny/alver"
REPOSITORIES = {
    "web": "ghcr.io/sakura520222/sakura-ai",
    "sandboxd": "ghcr.io/sakura520222/sakura-ai-sandboxd",
    "runner": "ghcr.io/sakura520222/sakura-ai-agent-runner",
}
WEB_REPOSITORIES = (REPOSITORIES["web"], "ghcr.io/pyabunny/sakura-ai", PUBLISH_REPOSITORY)


PUBLISH_REPOSITORIES = {
    "web": PUBLISH_REPOSITORY,
    "sandboxd": "ghcr.io/pyabunny/alver-sandboxd",
    "runner": "ghcr.io/pyabunny/alver-agent-runner",
}
SANDBOX_REPOSITORIES = {
    component: (REPOSITORIES[component], PUBLISH_REPOSITORIES[component])
    for component in ("sandboxd", "runner")
}


def sandbox_repositories(sandboxd, runner):
    """Validate a complete pinned pair and return its actual repository names."""
    for family in (REPOSITORIES, PUBLISH_REPOSITORIES):
        if all(
            isinstance(ref, str)
            and re.fullmatch(re.escape(family[key]) + r"@sha256:[0-9a-f]{64}", ref)
            for key, ref in (("sandboxd", sandboxd), ("runner", runner))
        ):
            return family["sandboxd"], family["runner"]
    raise ValueError("sandbox repositories must be a trusted immutable pair")


# Verified local rollback identities only. Never accept a personal mirror
# as a publication source in a downloaded manifest or update request.
LEGACY_STABLE = (
    "ghcr.io/cherrysakura0321/sakura-ai:v3.2.6@sha256:ea5f3e64c0abda2cfa06471a018cc3068e269f4b40edf6f55565b623e91f69d5",
    "ghcr.io/cherrysakura0321/sakura-ai-sandboxd@sha256:45afca8c5794e3be9bdb202cbd7a81e532ad7cee5787e0c9402c77374dde66bf",
    "ghcr.io/cherrysakura0321/sakura-ai-agent-runner@sha256:111dae661d90630143195685aaea3f47de594413b3801f91fa7648aecd456a28",
)
LEGACY_DEVELOPMENT = (
    "ghcr.io/cherrysakura0321/sakura-ai:dev-20261130031822-v3.2.7-0144f6ae36338f99125be492ee4e875063bea42d@sha256:f57fc44f130f51aaf09a18fe3f57d54cec9df722d9d5a4e675aef5456e8b4725",
    "ghcr.io/cherrysakura0321/sakura-ai-sandboxd@sha256:002607081446ec86d9f279fe639093cf0fd5e4b3a8434a17da5aa33fc996d8f5",
    "ghcr.io/cherrysakura0321/sakura-ai-agent-runner@sha256:edd67e90c077c34d03b8520b62eb1b31141da1a98e8ed0489ca74f9ccb2c13b2",
)


def validate_local_sandbox_pair(sandboxd, runner):
    if (sandboxd, runner) not in (LEGACY_STABLE[1:], LEGACY_DEVELOPMENT[1:]):
        sandbox_repositories(sandboxd, runner)


def compatibility(envelope):
    """Protocol reachability does not establish deployment compatibility."""
    envelope = envelope if isinstance(envelope, dict) else {}
    capabilities = envelope.get("capabilities")
    valid = isinstance(capabilities, list) and all(isinstance(x, str) for x in capabilities)
    missing = sorted(DEPLOYMENT_CAPABILITIES - set(capabilities if valid else []))
    return {
        "compatible": type(envelope.get("protocol_version")) is int
        and envelope["protocol_version"] == 1 and not missing,
        "missing_capabilities": missing,
    }


def parse_deployment_manifest(payload, *, channel, version, revision):
    """Read the complete contract bound into the Web OCI index digest.

    The Web platform descriptors are the Web identity; the annotation pins the
    two other components. No circular self-digest and no independently moving
    sandbox tags are needed.
    """
    try:
        manifest = json.loads(payload["annotations"][MANIFEST_ANNOTATION])
        if (type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1
            or manifest["channel"] != channel or manifest["version"] != version
            or manifest["revision"] != revision
            or not re.fullmatch(r"[0-9a-f]{40}", revision)):
            raise ValueError("deployment manifest identity mismatch")
        sandbox_repositories(manifest["sandboxd_image"], manifest["runner_image"])
        return manifest
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("complete deployment manifest required") from exc
