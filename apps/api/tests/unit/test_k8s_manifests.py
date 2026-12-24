"""Drift guard for the Kubernetes manifests under `k8s/`.

The manifests are a deployment surface the repository's own test suites never
observe: nothing in `apps/api` or `apps/web` imports them, and the CI jobs do
not apply them. That is why the defects the #199 review found (a demo bypass
switched on in a production manifest, a Secret carrying a working credential, a
placeholder host left in a tracked file) survived until a human read the diff.

These assertions are cheap, need no cluster, and pin the properties that make
the manifests safe to apply:

* every credential in the tracked Secret is EMPTY - a non-empty placeholder is
  a working key (apps/api/api/auth.py accepts any non-empty string);
* no tracked manifest carries a literal placeholder host or a "REPLACE_ME";
* the deployment does not switch the demo bypass on, does not enable JWT with
  an empty signing key, and does not seed the demo catalogue;
* every Secret and ConfigMap the deployment reads exists in the tree;
* the schema is created before the application starts (an initContainer), so a
  cluster never serves a pod whose database tables do not exist.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, cast

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[4]
K8S_DIR = REPO_ROOT / "k8s"
BACKEND_DOCKERFILE = REPO_ROOT / "deploy" / "docker" / "Dockerfile.backend"

# Keys in the Secret that carry a CREDENTIAL. They must be empty in a tracked
# file: the real values arrive from the operator's environment.
CREDENTIAL_KEYS = frozenset(
    {
        "API_ACCESS_KEYS",
        "OPENAI_API_KEY",
        "ANTHROPIC_API_KEY",
        "GOOGLE_API_KEY",
        "JWT_SECRET_KEY",
        "SECURITY_PEPPER",
    }
)

# A key that is not a credential: a browser origin is deployment-specific but
# not sensitive, so it may carry a placeholder that matches no browser.
NON_CREDENTIAL_KEYS = frozenset({"CORS_ALLOW_ORIGINS"})


def _manifest_files() -> list[Path]:
    files = sorted(p for p in K8S_DIR.rglob("*.yaml") if p.is_file())
    assert files, "no Kubernetes manifests found under k8s/"
    return files


def _documents() -> list[tuple[Path, dict[str, Any]]]:
    documents: list[tuple[Path, dict[str, Any]]] = []
    for path in _manifest_files():
        for document in yaml.safe_load_all(path.read_text(encoding="utf-8")):
            if isinstance(document, dict) and document.get("kind"):
                documents.append((path, document))
    return documents


def _by_kind(kind: str) -> list[tuple[Path, dict[str, Any]]]:
    return [(path, doc) for path, doc in _documents() if doc["kind"] == kind]


def _deployment() -> tuple[Path, dict[str, Any]]:
    deployments = _by_kind("Deployment")
    assert deployments, "no Deployment manifest in k8s/"
    return next((path, doc) for path, doc in deployments if doc["metadata"]["name"] == "backend")


def _pod_spec() -> dict[str, Any]:
    _, deployment = _deployment()
    return cast(dict[str, Any], deployment["spec"]["template"]["spec"])


def _env_by_name() -> dict[str, dict[str, Any]]:
    env: dict[str, dict[str, Any]] = {}
    for container in _pod_spec().get("containers", []):
        for entry in container.get("env", []) or []:
            env[entry["name"]] = entry
    return env


def test_every_manifest_parses() -> None:
    """A manifest that does not parse cannot be applied - and cannot be read."""
    assert _documents()


def test_no_manifest_carries_a_placeholder_host_or_key() -> None:
    for path in _manifest_files():
        text = path.read_text(encoding="utf-8")
        assert "yourdomain" not in text, f"{path} carries a placeholder host"
        assert "REPLACE_ME" not in text, f"{path} carries a placeholder credential"


def test_the_tracked_secret_carries_no_credential() -> None:
    secrets = _by_kind("Secret")
    assert secrets, "no Secret manifest in k8s/"
    for path, secret in secrets:
        values = secret.get("stringData") or secret.get("data") or {}
        for key, value in values.items():
            if key in NON_CREDENTIAL_KEYS:
                continue
            assert key in CREDENTIAL_KEYS, f"{path}: unexpected Secret key {key}"
            assert value in ("", None), (
                f"{path}: the credential {key} is not empty - a non-empty value in a "
                "tracked file is a working credential"
            )


def test_the_deployment_does_not_switch_the_demo_bypass_on() -> None:
    """DEMO_MODE turns on demo_api_key_bypass: the API then answers anyone."""
    demo = _env_by_name().get("DEMO_MODE")
    if demo is not None and "value" in demo:
        assert demo["value"] == "false", "DEMO_MODE must not be true in a production manifest"


def test_the_deployment_does_not_enable_jwt_with_a_tracked_secret() -> None:
    jwt = _env_by_name().get("AUTH_JWT_ENABLED")
    if jwt is not None and "value" in jwt:
        assert jwt["value"] != "true", (
            "AUTH_JWT_ENABLED requires a real JWT_SECRET_KEY, which a tracked file cannot carry"
        )


def test_the_deployment_does_not_seed_the_demo_catalogue() -> None:
    """SEED_ON_STARTUP creates demo accounts with a publicly known password."""
    seed = _env_by_name().get("SEED_ON_STARTUP")
    if seed is not None and "value" in seed:
        assert seed["value"] != "true", "SEED_ON_STARTUP must not be true in a production manifest"


def test_the_ingress_carries_no_literal_host() -> None:
    """An Ingress host is environment: a literal is a host nobody owns."""
    for path, ingress in _by_kind("Ingress"):
        spec = ingress.get("spec", {})
        for rule in spec.get("rules") or []:
            host = rule.get("host")
            if host is None:
                continue
            assert host.startswith("${") and host.endswith("}"), (
                f"{path}: the ingress host {host!r} is a literal - it must be a "
                "placeholder the operator renders"
            )
        for entry in spec.get("tls") or []:
            for host in entry.get("hosts") or []:
                assert host.startswith("${") and host.endswith("}"), (
                    f"{path}: the TLS host {host!r} is a literal - it must be a "
                    "placeholder the operator renders"
                )


def test_every_secret_the_deployment_reads_exists_in_the_tree() -> None:
    names = {doc["metadata"]["name"] for _, doc in _by_kind("Secret")}
    for container in _pod_spec().get("containers", []):
        for entry in container.get("env", []) or []:
            ref = (entry.get("valueFrom") or {}).get("secretKeyRef")
            if ref:
                assert ref["name"] in names, (
                    f"the deployment reads the Secret {ref['name']}, which no manifest creates"
                )


def test_every_configmap_the_deployment_reads_exists_in_the_tree() -> None:
    names = {doc["metadata"]["name"] for _, doc in _by_kind("ConfigMap")}
    for container in _pod_spec().get("containers", []):
        for entry in container.get("env", []) or []:
            ref = (entry.get("valueFrom") or {}).get("configMapKeyRef")
            if ref:
                assert ref["name"] in names, (
                    f"the deployment reads the ConfigMap {ref['name']}, which no manifest creates"
                )


def test_the_schema_is_created_before_the_application_starts() -> None:
    """Without it the pod serves a database with no tables in it."""
    init_containers = _pod_spec().get("initContainers") or []
    assert init_containers, (
        "the deployment has no initContainer - the schema is created only when "
        "JWT auth is enabled or a seed runs, and neither is on in this manifest"
    )


def test_the_deployment_runs_one_writer() -> None:
    """The state is SQLite: one file, one writer.

    A second replica would own a SECOND, separate database instead of
    joining the first one, and the autoscaler and the disruption budget
    have to agree with that.
    """
    _, deployment = _deployment()
    assert deployment["spec"].get("replicas") == 1, (
        "the deployment must run one replica - the state is one SQLite file on a "
        "ReadWriteOnce volume, and a second pod would own a second database"
    )
    for path, hpa in _by_kind("HorizontalPodAutoscaler"):
        spec = hpa.get("spec", {})
        assert spec.get("minReplicas") == 1 and spec.get("maxReplicas") == 1, (
            f"{path}: the autoscaler must stay at 1..1 for the same reason"
        )
    for path, pdb in _by_kind("PodDisruptionBudget"):
        assert pdb.get("spec", {}).get("minAvailable") == 0, (
            f"{path}: a one-replica backend has no availability to promise - a "
            "budget of 1 would block a node drain forever"
        )


def test_the_state_sits_on_a_volume_not_on_the_application_package() -> None:
    """/app/data is the application's own `data` Python package.

    A volume mounted over it HIDES the package and the container dies with
    "No module named data.csv_loader". The writable state belongs on
    /app/state, on a claim.
    """
    pod_spec = _pod_spec()
    claims = {
        entry["name"] for entry in pod_spec.get("volumes") or [] if "persistentVolumeClaim" in entry
    }
    assert "app-state" in claims, "the state must sit on a PersistentVolumeClaim"
    for container in pod_spec.get("containers", []) + (pod_spec.get("initContainers") or []):
        for mount in container.get("volumeMounts") or []:
            assert mount["mountPath"] in ("/app/state", "/app/chroma_db", "/tmp"), (
                f"the container {container['name']} mounts {mount['name']} at "
                f"{mount['mountPath']} - only /app/state, /app/chroma_db and /tmp are "
                "writable mounts, and /app/data in particular is the "
                "application's own data package"
            )


def _all_containers() -> list[dict[str, Any]]:
    pod_spec = _pod_spec()
    return [*pod_spec["containers"], *(pod_spec.get("initContainers") or [])]


def test_the_root_filesystem_is_read_only() -> None:
    for container in _all_containers():
        context = container.get("securityContext") or {}
        assert context.get("readOnlyRootFilesystem") is True, (
            f"the container {container['name']} can write its own root filesystem"
        )


def test_every_path_the_application_writes_is_a_mounted_volume() -> None:
    """On a read-only root a path outside a volume is a pod that does not start."""
    volumes = {volume["name"]: volume for volume in _pod_spec().get("volumes") or []}
    for container in _all_containers():
        mounts = {mount["mountPath"]: mount["name"] for mount in container["volumeMounts"]}
        env = {entry["name"]: entry.get("value") for entry in container["env"]}
        written = {
            "APP_STATE_DIR": env.get("APP_STATE_DIR"),
            "AUDIT_LOG_DIR": env.get("AUDIT_LOG_DIR"),
            "DATABASE_URL": (env.get("DATABASE_URL") or "").removeprefix("sqlite+aiosqlite:///"),
            "the temporary files": "/tmp",
        }
        if "CHROMA_DIR" in env:
            written["CHROMA_DIR"] = env["CHROMA_DIR"]
        for name, path in written.items():
            assert path, f"the container {container['name']} does not set {name}"
            home = next((m for m in mounts if path == m or path.startswith(f"{m}/")), None)
            assert home, f"the container {container['name']}: {name} ({path}) is on no volume"
            kind = "emptyDir" if home == "/tmp" else "persistentVolumeClaim"
            assert kind in volumes[mounts[home]], f"{home} must be a {kind}"


def test_the_container_has_a_startup_probe() -> None:
    """The image's cold start is slower than the liveness probe's budget.

    Measured 66.3 s on the staging against a ~50 s liveness budget: without
    a startup probe the container is killed during the boot and the pod
    never becomes Ready.
    """
    for container in _pod_spec().get("containers", []):
        assert container.get("startupProbe"), (
            f"the container {container['name']} has no startupProbe - the "
            "liveness probe's budget is shorter than the cold start"
        )


@pytest.mark.parametrize("name", ["backend", "backend-config"])
def test_the_manifests_the_deployment_needs_are_present(name: str) -> None:
    kinds = {doc["metadata"]["name"] for _, doc in _documents()}
    assert name in kinds


def _image_uid() -> tuple[int, int]:
    """The uid and gid the IMAGE runs as.

    `useradd -r` allocates the first free SYSTEM id from the base image, so
    the number is a property of the base image, not of this repository: a
    base-image bump can move it. The manifest pins a number instead, and the
    two have to be the same number - otherwise the container runs as an id
    that does not own the files in the image, and the volumes the kubelet
    hands it are owned by a group the container is not in.
    """
    text = BACKEND_DOCKERFILE.read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if "appuser" in line]
    user = next((line for line in lines if "useradd" in line), "")
    group = next((line for line in lines if "groupadd" in line), "")
    assert user, f"{BACKEND_DOCKERFILE} creates no user"
    assert group, f"{BACKEND_DOCKERFILE} creates no group"
    uid = re.search(r"(?:^|\s)-u\s+(\d+)", user)
    gid = re.search(r"(?:^|\s)-g\s+(\d+)", group)
    assert uid, (
        f"{BACKEND_DOCKERFILE} does not pin the uid - `useradd -r` takes the "
        "first free system id of the base image, so the number can move under "
        "the manifest's pinned runAsUser"
    )
    assert gid, (
        f"{BACKEND_DOCKERFILE} does not pin the gid - the same argument applies "
        "to the group the container runs in and to the fsGroup"
    )
    return int(uid.group(1)), int(gid.group(1))


def test_the_image_and_the_manifest_agree_on_the_ids() -> None:
    """The container's ids are the image's ids.

    The manifest pins runAsUser / runAsGroup / fsGroup, and the image's
    `useradd -r` allocated them by accident. Both sides have to name the
    same number, or the pod runs as a stranger in its own image.
    """
    uid, gid = _image_uid()
    pod_spec = _pod_spec()
    security_context = pod_spec.get("securityContext") or {}
    assert security_context.get("runAsUser") == uid, (
        f"the manifest runs as uid {security_context.get('runAsUser')} but the "
        f"image's user is uid {uid}"
    )
    assert security_context.get("runAsGroup") == gid, (
        f"the manifest runs as gid {security_context.get('runAsGroup')} but the "
        f"image's group is gid {gid}"
    )
    assert security_context.get("fsGroup") == gid, (
        f"the manifest asks for fsGroup {security_context.get('fsGroup')} but "
        f"the image's group is gid {gid}"
    )
