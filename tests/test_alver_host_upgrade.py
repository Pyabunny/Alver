"""No registry or daemon required. Run the real host lifecycle on Linux CI."""

import subprocess
from pathlib import Path

import pytest

from tests.platform_support import posix_bash

ROOT = Path(__file__).parents[1]


def shell(script):
    return subprocess.run(
        [
            posix_bash(),
            "-c",
            "set -eu\nexport _START_SH_SOURCED=1\nsource ./start.sh\n" + script,
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=20,
        check=False,
    )


@pytest.mark.parametrize("release", ["3.2.7", "3.2.6", "unavailable"])
def test_reinstall_latest_stable_selects_compatible_host_before_stop(release):
    result = shell(
        """
updater_current_uid() { echo 0; }
updater_installed_identity() { echo disk; }
updater_ipc_get() { echo running; }
updater_identity_is_current() { [[ "$1" == "$fixture_release" ]]; }
resolve_latest_stable_updater_version() { [[ "$fixture_release" != unavailable ]] && echo "$fixture_release"; }
updater_reinstall_release() { echo "install=$*"; }
fixture_release="""
        + release
        + """
cmd_updater_reinstall --latest-stable --startup-timeout 35
"""
    )
    if release == "3.2.7":
        assert result.returncode == 0, result.stderr
        assert "install=3.2.7 --startup-timeout 35" in result.stdout
    else:
        assert result.returncode != 0
        assert "install=" not in result.stdout


@pytest.mark.parametrize(
    "state",
    ["offline", "missing", "mixed", "partial", "bad", "wrong_cache", "wrong_owner"],
)
def test_sandbox_reinstall_never_splits_historical_set(state):
    result = shell(
        "state="
        + state
        + """
DEPLOYMENT_ENV_FILE=$(mktemp)
trap 'rm -f "$DEPLOYMENT_ENV_FILE"' EXIT
web=${HISTORICAL_WEB/cherrysakura0321/sakura520222}
daemon=${HISTORICAL_SANDBOXD/cherrysakura0321/sakura520222}
runner=${HISTORICAL_RUNNER/cherrysakura0321/sakura520222}
[[ "$state" != mixed ]] || runner=$HISTORICAL_RUNNER
[[ "$state" != partial ]] || runner=""
[[ "$state" != bad ]] || daemon=${daemon%?}0
if [[ "$state" == wrong_owner ]]; then
    web=${web/sakura520222/untrusted}
    daemon=${daemon/sakura520222/untrusted}
    runner=${runner/sakura520222/untrusted}
fi
printf '%s\\n' "SAKURA_AI_IMAGE=$web" "SAKURA_SANDBOXD_IMAGE_DIGEST=$daemon" \
    "SAKURA_AGENT_RUNNER_IMAGE_DIGEST=$runner" "SAKURA_SANDBOX_RELEASE_VERSION=3.2.6" \
    "SAKURA_DEPLOY_CHANNEL=stable" > "$DEPLOYMENT_ENV_FILE"
docker() {
    local ref="${!#}"
    [[ "$1 $2" == "image inspect" ]] || return 1
    [[ "$state" != missing || "$ref" != "$runner" ]] || return 1
    if [[ "$state" == wrong_cache && "$ref" == "$daemon" ]]; then
        ref=${ref%?}0
    fi
    echo "$(image_repo_of "$ref")@${ref##*@}"
}
sandbox_fetch_release_digests() { echo unexpected-release >&2; return 1; }
sandbox_pull_image() { echo unexpected-pull >&2; return 1; }
sandbox_pull_or_build_images true || exit 1
if [[ "$state" == offline ]]; then
    [[ "$PRODUCTION_WEB_IMAGE" == "$web" && "$SANDBOX_IMAGE_DIGEST" == "$daemon" && "$SANDBOX_RUNNER_DIGEST" == "$runner" ]]
elif [[ "$state" == missing ]]; then
    [[ "$PRODUCTION_WEB_IMAGE" == "$HISTORICAL_WEB" && "$SANDBOX_IMAGE_DIGEST" == "$HISTORICAL_SANDBOXD" && "$SANDBOX_RUNNER_DIGEST" == "$HISTORICAL_RUNNER" ]]
else
    echo unexpected-success
fi
"""
    )
    assert "unexpected-" not in result.stdout + result.stderr
    assert (result.returncode == 0) == (state in ("offline", "missing")), result.stderr


@pytest.mark.parametrize(
    "metadata",
    [
        '{"tag_name":"v3.2.7","draft":true}',
        '{"tag_name":"v3.2.7","prerelease":true}',
        '{"assets":[{"tag_name":"v3.2.7"}]}',
        '{"tag_name":"v3.2.7-rc1"}',
    ],
)
def test_reinstall_rejects_invalid_release_metadata(metadata):
    result = shell(
        "payload='"
        + metadata
        + r"""'
updater_current_uid() { echo 0; }
updater_curl() { echo "$payload" > "$2"; }
updater_reinstall_release() { echo unexpected-install; }
cmd_updater reinstall --latest-stable
"""
    )
    assert result.returncode != 0
    assert "unexpected-install" not in result.stdout


def test_sandbox_reinstall_checks_pins_before_uninstall():
    result = shell(
        """
sandbox_require_root() { :; }
should_use_production_mode() { return 0; }
sandbox_uninstall() { echo unexpected-uninstall; }
production_prepare_env_stage() { PRODUCTION_STAGED_ENV_FILE=unused; }
production_restore_env_transaction() { :; }
sandbox_pull_or_build_images() { echo checked; return 1; }
cmd_sandbox reinstall
"""
    )
    assert result.returncode != 0
    assert "checked" in result.stdout
    assert "unexpected-uninstall" not in result.stdout
