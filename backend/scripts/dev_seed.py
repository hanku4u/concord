"""Seed a local development backend with a server and a second account (`10`, "Local development", step 4).

Development only: it is outside the package and talks to a running backend through the HTTP API alone, with the
approved ``Origin`` and the CSRF token from ``readSession``, as the browser does. It signs in as the setup account,
creates a server if that account has none, registers a second account (or signs it in if it exists), issues an
invitation as the setup account, and accepts it as the second account.

Passwords follow `06` P16: each is read from a non-echoing prompt, or with ``--password-stdin`` from one line each
(the setup account's first, then the second account's), never from a flag or an environment variable. The developer
chooses the second account's password. Only the second account's username is printed; no password, cookie, token,
or invitation code is ever printed.

Usage, from ``backend/`` with the backend running:
``uv run python scripts/dev_seed.py --username <setup account> --second-username <name> [--password-stdin]``
"""

from __future__ import annotations

import argparse
import getpass
import sys

import httpx

COOKIE = "__Host-concord_session"


class Client:
    """One account's session. The ``__Host-`` cookie is ``Secure``, so an HTTP client will not send it back over a
    plain ``http://`` loopback connection; it is kept here and sent explicitly instead."""

    def __init__(self, base: str, origin: str, http: httpx.Client | None = None) -> None:
        self.http = http or httpx.Client(base_url=base.rstrip("/"), timeout=30)
        self.origin = origin
        self.cookie: str | None = None

    def call(self, method: str, path: str, *, json: object | None = None, write: bool = False) -> httpx.Response:
        headers = {"Origin": self.origin} | ({"Cookie": f"{COOKIE}={self.cookie}"} if self.cookie else {})
        if write and self.cookie:
            headers["X-CSRF-Token"] = self.call("GET", "/session").json()["csrf_token"]
        self.http.cookies.clear()  # the two accounts may share one client: only this account's cookie is sent
        response = self.http.request(method, "/api/v1" + path, json=json, headers=headers)
        for header in response.headers.get_list("set-cookie"):  # read directly: a jar may refuse it over http
            name, _, rest = header.partition("=")
            if name == COOKIE:
                self.cookie = rest.split(";", 1)[0] or None
        return response


def fail(step: str, response: httpx.Response) -> None:
    try:
        body = response.json()
        reason = body.get("domain_error") or body.get("category")
    except ValueError:
        reason = None
    sys.exit(f"dev_seed: {step} failed with HTTP {response.status_code} ({reason or 'no identifier'})")


def passwords(from_stdin: bool) -> tuple[str, str]:
    if from_stdin:
        lines = sys.stdin.read().splitlines()
        if len(lines) < 2:
            sys.exit("dev_seed: --password-stdin needs two lines: the setup account's, then the second account's")
        return lines[0], lines[1]
    return (getpass.getpass("Setup account password: "),
            getpass.getpass("Second account password (choose one): "))


def main(argv: list[str], http: httpx.Client | None = None) -> int:
    """``http`` lets a test supply its own transport; each account still keeps its own session cookie."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--username", required=True, help="the setup (instance administrator) account")
    parser.add_argument("--second-username", required=True, help="the account to create or reuse")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--origin", default="http://localhost:5173", help="an origin in http.origins")
    parser.add_argument("--server-name", default="Dev")
    parser.add_argument("--password-stdin", action="store_true")
    args = parser.parse_args(argv)
    setup_password, second_password = passwords(args.password_stdin)

    admin = Client(args.base_url, args.origin, http)
    signed = admin.call("POST", "/sessions", json={"username": args.username, "password": setup_password})
    if signed.status_code != 201:
        fail("signing in as the setup account", signed)
    servers = admin.call("GET", "/servers").json()["servers"]
    if servers:
        server = servers[0]["id"]
    else:
        created = admin.call("POST", "/servers", json={"name": args.server_name, "first_channel": "general"},
                             write=True)
        if created.status_code != 201:
            fail("creating a server", created)
        server = created.json()["id"]

    second = Client(args.base_url, args.origin, http)
    registered = second.call("POST", "/registrations",
                             json={"username": args.second_username, "password": second_password})
    if registered.status_code != 201:
        signed = second.call("POST", "/sessions", json={"username": args.second_username, "password": second_password})
        if signed.status_code != 201:
            fail("registering or signing in the second account", registered)

    issued = admin.call("POST", f"/servers/{server}/invitations", write=True)
    if issued.status_code != 201:
        fail("issuing an invitation", issued)
    accepted = second.call("POST", "/invitation-acceptances", json={"code": issued.json()["code"]}, write=True)
    if accepted.status_code != 201 and accepted.json().get("domain_error") != "AlreadyMember":
        fail("accepting the invitation", accepted)
    print(f"seeded: {args.second_username} is a member of the server")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
