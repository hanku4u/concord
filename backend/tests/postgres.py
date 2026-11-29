"""An isolated PostgreSQL for tests: one throwaway container per session, one fresh database per test.

The image must already be present (``docker pull postgres:17`` once); the container is started with ``--pull never``
so tests never reach a registry. It listens on a random loopback port. Credentials are test-only values.
"""

from __future__ import annotations

import secrets
import shutil
import subprocess
from dataclasses import dataclass, field

import psycopg
from psycopg import sql

IMAGE = "postgres:17"
ADMIN_PASSWORD = "admin-test-only"
MIGRATOR = "concord_migrator"
RUNTIME = "concord_runtime"


@dataclass
class PostgresServer:
    container: str
    port: int
    passwords: dict[str, str] = field(default_factory=dict)

    def admin(self, dbname: str = "postgres") -> psycopg.Connection:
        return psycopg.connect(host="127.0.0.1", port=self.port, user="postgres", password=ADMIN_PASSWORD,
                               dbname=dbname, autocommit=True)

    def new_database(self) -> str:
        name = "concord_test_" + secrets.token_hex(4)
        with self.admin() as conn:
            conn.execute(f'CREATE DATABASE "{name}" OWNER {MIGRATOR}')
        return name

    def set_password(self, role: str, password: str) -> None:
        with self.admin() as conn:
            conn.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(role), sql.Literal(password)))
        self.passwords[role] = password

    def url(self, role: str, dbname: str) -> str:
        return f"postgresql://{role}@127.0.0.1:{self.port}/{dbname}"


def docker_available() -> bool:
    if shutil.which("docker") is None:
        return False
    images = subprocess.run(["docker", "images", "-q", IMAGE], capture_output=True, text=True, check=False)
    return images.returncode == 0 and bool(images.stdout.strip())


def start() -> PostgresServer:
    run = subprocess.run(
        ["docker", "run", "-d", "--rm", "--pull", "never", "--label", "concord-test=1", "-e", f"POSTGRES_PASSWORD={ADMIN_PASSWORD}",
         "-p", "127.0.0.1::5432", IMAGE],
        capture_output=True, text=True, check=True,
    )
    container = run.stdout.strip()
    # Wait for the real server inside the container. The image's init phase listens on the Unix socket only, so a
    # TCP probe succeeds only once the final server is up. This is environment setup; no test asserts on timing.
    wait = "for i in $(seq 600); do pg_isready -q -h 127.0.0.1 && exit 0; sleep 0.1; done; exit 1"
    try:
        subprocess.run(["docker", "exec", container, "sh", "-c", wait], capture_output=True, check=True)
    except subprocess.CalledProcessError:
        subprocess.run(["docker", "rm", "-f", "-v", container], capture_output=True, check=False)
        raise
    port_line = subprocess.run(["docker", "port", container, "5432/tcp"], capture_output=True, text=True,
                               check=True).stdout.splitlines()[0]
    server = PostgresServer(container, int(port_line.rsplit(":", 1)[1]))
    with server.admin() as conn:
        for role in (MIGRATOR, RUNTIME):
            password = f"{role}-test-only-" + secrets.token_hex(4)
            conn.execute(sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(sql.Identifier(role), sql.Literal(password)))
            server.passwords[role] = password
    return server


def stop(server: PostgresServer) -> None:
    # -v removes the image's anonymous data volume too; without it every run leaks one (about 0.7 GB).
    subprocess.run(["docker", "rm", "-f", "-v", server.container], capture_output=True, check=False)
