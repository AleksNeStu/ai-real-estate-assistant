from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from typing import Callable


def _project_root() -> Path:
    """Get project root directory (2 levels up from scripts/docker/)."""
    return Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class SmokeConfig:
    compose_file: Path
    compose_override: Optional[Path]
    profiles: tuple[str, ...]
    backend_health_url: str
    backend_verify_auth_url: str
    frontend_url: str
    api_access_key: str
    timeout_seconds: int
    interval_seconds: float
    build: bool
    down: bool
    dry_run: bool


def build_compose_base_command(
    compose_file: Path,
    compose_override: Path | None = None,
    profiles: tuple[str, ...] = (),
) -> list[str]:
    cmd = ["docker", "compose", "-f", str(compose_file)]
    if compose_override is not None:
        # A workstation that hosts several stacks needs its own host ports;
        # the override is a local file that changes nothing inside the
        # compose network.
        cmd.extend(["-f", str(compose_override)])
    for profile in profiles:
        # The compose profiles carry the parts of the stack that the default
        # profile leaves out: `local-llm` adds the Ollama container a local
        # model answers from, `internet` adds the search container. They are
        # compose's own flags, so they sit next to the -f flags, before the
        # subcommand.
        cmd.extend(["--profile", profile])
    return cmd


COMPOSE_PORT_VARS = {
    "BACKEND_HOST_PORT",
    "FRONTEND_HOST_PORT",
    "REDIS_PORT",
    "POSTGRES_PORT",
}


def publish_compose_ports(compose_file: Path) -> dict[str, str]:
    """Put the compose file's own .env ports into the environment.

    Compose gives the shell precedence over the file it reads, and the
    machine's environment carries REDIS_PORT for the non-Docker stack: the
    compose stack would bind a port another service holds, and the smoke
    would report a healthy stack as broken. The file next to the compose
    file is the sanctioned place for these ports - it is what
    .env.example documents - so its values are what compose reads.

    The ports are returned as they were read, for the caller to report.
    """
    env_file = compose_file.parent / ".env"
    if not env_file.exists():
        return {}

    ports: dict[str, str] = {}
    for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, _, value = line.partition("=")
        name = name.strip()
        value = value.strip().strip('"').strip("'")
        if name in COMPOSE_PORT_VARS and value.isdigit():
            ports[name] = value
            os.environ[name] = value
    return ports


def build_compose_up_command(base: list[str], *, build: bool) -> list[str]:
    cmd = [*base, "up", "-d"]
    if build:
        cmd.append("--build")
    return cmd


def build_compose_down_command(base: list[str]) -> list[str]:
    return [*base, "down", "--volumes", "--remove-orphans"]


def build_compose_ps_command(base: list[str]) -> list[str]:
    return [*base, "ps"]


def build_compose_logs_command(base: list[str]) -> list[str]:
    return [*base, "logs", "--no-color", "--tail", "200"]


def run_command(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def run_diagnostics(base: list[str]) -> None:
    for cmd in (build_compose_ps_command(base), build_compose_logs_command(base)):
        try:
            run_command(cmd)
        except Exception:
            continue


def http_get_status(
    url: str, timeout_seconds: float, headers: dict[str, str] | None = None
) -> int:
    req = urllib.request.Request(url, method="GET", headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
            return int(resp.status)
    except urllib.error.HTTPError as exc:
        return int(exc.code)


def wait_for_http_ok(
    url: str,
    *,
    timeout_seconds: int,
    interval_seconds: float,
    get_status: Callable[[str, float], int],
    sleep: Callable[[float], None],
) -> None:
    deadline = time.monotonic() + timeout_seconds
    last_status: int | None = None
    while time.monotonic() < deadline:
        try:
            last_status = get_status(url, 2.0)
            if 200 <= last_status < 300:
                return
        except OSError:
            last_status = None
        sleep(interval_seconds)

    status_part = "unknown" if last_status is None else str(last_status)
    raise TimeoutError(f"Timed out waiting for {url} (last_status={status_part})")


def get_default_api_access_key_from_env() -> str:
    raw = os.environ.get("API_ACCESS_KEY", "").strip()
    if raw:
        return raw

    rotated = os.environ.get("API_ACCESS_KEYS", "")
    if not rotated:
        return ""
    first = next((v.strip() for v in rotated.split(",") if v.strip()), "")
    return first


def parse_args(argv: list[str]) -> SmokeConfig:
    parser = argparse.ArgumentParser(
        description="Docker Compose smoke test (backend + frontend)."
    )
    default_compose = _project_root() / "deploy" / "compose" / "docker-compose.yml"
    parser.add_argument("--compose-file", default=str(default_compose))
    parser.add_argument(
        "--compose-override",
        default="",
        help="A second compose file, applied over the first one (local host ports).",
    )
    parser.add_argument(
        "--profile",
        action="append",
        default=[],
        help=(
            "A compose profile to enable (repeatable): `local-llm` starts the "
            "Ollama container a local model answers from, `internet` starts the "
            "search container."
        ),
    )
    # The ports the compose file publishes: the backend on 8082, the frontend
    # on 3082. The old defaults (8001/3001) are the ports of the local
    # non-Docker stack, so the smoke test was probing a host that the compose
    # stack never opens - and in CI, where nothing else listens, it waited out
    # the whole timeout for a port that would never answer.
    #
    # The ports are the compose file's own variables, so the smoke probes
    # where the stack actually listens. A machine where another service holds
    # 8082 moves the stack - and the smoke follows it.
    backend_port = int(os.environ.get("BACKEND_HOST_PORT", "8082"))
    frontend_port = int(os.environ.get("FRONTEND_HOST_PORT", "3082"))
    parser.add_argument(
        "--backend-health-url", default=f"http://localhost:{backend_port}/health"
    )
    parser.add_argument(
        "--backend-verify-auth-url",
        default=f"http://localhost:{backend_port}/api/v1/verify-auth",
    )
    parser.add_argument("--frontend-url", default=f"http://localhost:{frontend_port}/")
    parser.add_argument(
        "--api-access-key", default=get_default_api_access_key_from_env()
    )
    parser.add_argument("--timeout-seconds", type=int, default=180)
    parser.add_argument("--interval-seconds", type=float, default=2.0)
    parser.add_argument("--build", action="store_true")
    parser.add_argument("--down", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--ci", action="store_true", help="CI defaults: build+down, longer timeout."
    )
    parser.add_argument(
        "--keep-up",
        action="store_true",
        help=(
            "Leave the stack running after the health checks. The caller runs "
            "something against it (the e2e suite) and tears it down itself."
        ),
    )

    ns = parser.parse_args(argv)
    build = bool(ns.build)
    down = bool(ns.down)
    timeout_seconds = int(ns.timeout_seconds)

    if ns.ci:
        build = True
        down = True
        timeout_seconds = max(timeout_seconds, 240)

    if ns.keep_up:
        # The stack is the subject of the caller's next step, so it outlives
        # the health checks. The caller owns the teardown.
        down = False

    return SmokeConfig(
        compose_file=Path(ns.compose_file),
        compose_override=Path(ns.compose_override) if ns.compose_override else None,
        profiles=tuple(str(p) for p in ns.profile),
        backend_health_url=str(ns.backend_health_url),
        backend_verify_auth_url=str(ns.backend_verify_auth_url),
        frontend_url=str(ns.frontend_url),
        api_access_key=str(ns.api_access_key),
        timeout_seconds=timeout_seconds,
        interval_seconds=float(ns.interval_seconds),
        build=build,
        down=down,
        dry_run=bool(ns.dry_run),
    )


def main(argv: list[str]) -> int:
    cfg = parse_args(argv)
    compose_file = cfg.compose_file.resolve()

    if not compose_file.exists():
        raise FileNotFoundError(f"Compose file not found: {compose_file}")

    # The compose file's own .env decides the ports, before compose reads
    # the environment. The URLs the smoke probes are built from the
    # environment, so the arguments are parsed again once the ports are
    # known - the first parse is only to find the compose file.
    publish_compose_ports(compose_file)
    cfg = parse_args(argv)

    override = cfg.compose_override
    if override is not None and not override.exists():
        raise FileNotFoundError(f"Compose override not found: {override}")
    base = build_compose_base_command(compose_file, override, cfg.profiles)
    up_cmd = build_compose_up_command(base, build=cfg.build)
    down_cmd = build_compose_down_command(base)

    if cfg.dry_run:
        print("UP:", " ".join(up_cmd))
        print("DOWN:", " ".join(down_cmd))
        print("CHECK:", cfg.backend_health_url)
        print("CHECK:", cfg.frontend_url)
        if cfg.api_access_key:
            print("CHECK_AUTH:", cfg.backend_verify_auth_url)
        else:
            print("CHECK_AUTH: (skipped; API_ACCESS_KEY/API_ACCESS_KEYS not set)")
        return 0

    try:
        try:
            run_command(up_cmd)
        except Exception:
            # A failed `up` means a container died, or a dependency never
            # became healthy. The container's own output is the only place the
            # reason is written - compose reports the symptom ("unhealthy")
            # and nothing else, so without these lines the gate fails with no
            # cause at all.
            run_diagnostics(base)
            raise
        try:
            wait_for_http_ok(
                cfg.backend_health_url,
                timeout_seconds=cfg.timeout_seconds,
                interval_seconds=cfg.interval_seconds,
                get_status=http_get_status,
                sleep=time.sleep,
            )
            wait_for_http_ok(
                cfg.frontend_url,
                timeout_seconds=cfg.timeout_seconds,
                interval_seconds=cfg.interval_seconds,
                get_status=http_get_status,
                sleep=time.sleep,
            )
            if cfg.api_access_key:
                wait_for_http_ok(
                    cfg.backend_verify_auth_url,
                    timeout_seconds=cfg.timeout_seconds,
                    interval_seconds=cfg.interval_seconds,
                    get_status=lambda url, timeout: http_get_status(
                        url, timeout, headers={"X-API-Key": cfg.api_access_key}
                    ),
                    sleep=time.sleep,
                )
        except Exception:
            run_diagnostics(base)
            raise
        return 0
    finally:
        if cfg.down:
            run_command(down_cmd)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
