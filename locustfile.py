import csv
import itertools
import json
import logging
import os
import random
import threading
import uuid
from pathlib import Path
from urllib.parse import urlsplit

from gevent import socket as gevent_socket
from gevent.lock import Semaphore
from gevent.server import StreamServer
from locust import HttpUser, between, events, task
from locust.exception import StopTest

logger = logging.getLogger(__name__)

MAX_USERS = 10_000
ROLE = os.environ.get("LOCUST_ROLE", "local").strip().lower()
ACCOUNT_BROKER_PORT = int(os.environ.get("LOCUST_ACCOUNT_BROKER_PORT", "5559"))
GENRES = (
    "Action",
    "Comedy",
    "Drama",
    "Science fiction",
    "Horreur",
    "Romance",
    "Thriller",
    "💥",
    "😂",
)
_ACCOUNT_LOCK = threading.Lock()
_BROKER_LOCK = Semaphore()
_WORKER_POOL_LOCK = Semaphore()
_WORKER_POOLS = {}


def _load_accounts():
    csv_path = os.environ.get("LOCUST_USERS_CSV")
    if csv_path:
        path = Path(csv_path)
        if not path.is_file():
            raise RuntimeError(f"LOCUST_USERS_CSV does not exist: {path}")
        with path.open(newline="", encoding="utf-8-sig") as account_file:
            reader = csv.DictReader(account_file)
            if not {"username", "password"}.issubset(reader.fieldnames or ()):
                raise RuntimeError(
                    "The Locust account CSV must have username,password columns."
                )
            accounts = [
                {"username": row["username"].strip(), "password": row["password"]}
                for row in reader
                if row.get("username", "").strip() and row.get("password")
            ]
        if not accounts:
            raise RuntimeError("The Locust account CSV contains no usable accounts.")
        usernames = [account["username"].casefold() for account in accounts]
        if len(usernames) != len(set(usernames)):
            raise RuntimeError(
                "The Locust account CSV must contain unique usernames; "
                "duplicate accounts could be assigned across worker shards."
            )
        return accounts

    username = os.environ.get("LOCUST_USERNAME", "").strip()
    password = os.environ.get("LOCUST_PASSWORD", "")
    if username and password:
        logger.warning(
            "All simulated users share LOCUST_USERNAME; per-user DRF throttles "
            "and write behavior will not represent distinct users."
        )
        return [{"username": username, "password": password}]
    return []


_ACCOUNTS = [] if ROLE == "worker" else _load_accounts()
_ACCOUNT_SEQUENCE = itertools.count()
_WRITE_ENABLED = os.environ.get("LOCUST_ENABLE_WRITES", "0") == "1"


def _account_shard_count():
    try:
        count = int(os.environ.get("LOCUST_EXPECTED_WORKERS", "1"))
    except ValueError as exc:
        raise RuntimeError("LOCUST_EXPECTED_WORKERS must be a positive integer.") from exc
    if count < 1:
        raise RuntimeError("LOCUST_EXPECTED_WORKERS must be a positive integer.")
    return count


def _worker_account_shard(worker_id, assigned_shards):
    with _BROKER_LOCK:
        if worker_id not in assigned_shards:
            slot = len(assigned_shards)
            if slot >= _account_shard_count():
                raise ValueError(
                    "All account shards are assigned. Restart the Locust master "
                    "and workers together before retrying."
                )
            start = slot * len(_ACCOUNTS) // _account_shard_count()
            end = (slot + 1) * len(_ACCOUNTS) // _account_shard_count()
            if start == end:
                raise ValueError(
                    "There are fewer test accounts than configured Locust workers."
                )
            assigned_shards[worker_id] = (slot, start, end)

        slot, start, end = assigned_shards[worker_id]
        return {
            "slot": slot,
            "start": start,
            "end": end,
            "accounts": _ACCOUNTS[start:end],
        }


def _handle_account_broker_client(sock, _address, assigned_shards):
    try:
        with sock.makefile("rb") as reader:
            request_line = reader.readline(4097)
        if not request_line or len(request_line) > 4096:
            raise ValueError("Invalid or oversized account-shard request.")
        request = json.loads(request_line)
        worker_id = request.get("worker_id")
        if not isinstance(worker_id, str) or not worker_id or len(worker_id) > 256:
            raise ValueError("A valid Locust worker ID is required.")
        response = {"ok": True, **_worker_account_shard(worker_id, assigned_shards)}
    except (ValueError, KeyError, TypeError) as exc:
        response = {"ok": False, "error": str(exc)}
    except Exception:
        logger.exception("Unexpected error while assigning a Locust account shard.")
        response = {"ok": False, "error": "Internal account broker error."}

    try:
        sock.sendall((json.dumps(response) + "\n").encode("utf-8"))
    except OSError:
        logger.warning("Could not send account shard to a Locust worker.")
    finally:
        sock.close()


@events.init.add_listener
def start_account_broker(environment, runner, **_kwargs):
    if ROLE != "master":
        return
    if len(_ACCOUNTS) < _account_shard_count():
        raise RuntimeError(
            "The Locust account CSV must contain at least one account per "
            "configured worker."
        )

    assigned_shards = {}
    broker = StreamServer(
        ("0.0.0.0", ACCOUNT_BROKER_PORT),
        lambda sock, address: _handle_account_broker_client(
            sock, address, assigned_shards
        ),
    )
    broker.start()
    environment.locust_account_broker = broker
    logger.info(
        "Account broker listening on port %s with %s accounts split across %s worker shards.",
        ACCOUNT_BROKER_PORT,
        len(_ACCOUNTS),
        _account_shard_count(),
    )


def _fetch_worker_account_shard(worker_id):
    broker_host = os.environ.get(
        "LOCUST_ACCOUNT_BROKER_HOST",
        os.environ.get("LOCUST_MASTER_HOST", "locust-master"),
    )
    try:
        with gevent_socket.create_connection(
            (broker_host, ACCOUNT_BROKER_PORT), timeout=10
        ) as connection:
            connection.sendall(
                (json.dumps({"worker_id": worker_id}) + "\n").encode(
                    "utf-8"
                )
            )
            with connection.makefile("rb") as reader:
                response_line = reader.readline(4 * 1024 * 1024 + 1)
    except OSError as exc:
        raise RuntimeError(
            f"Cannot retrieve the unique account shard from {broker_host}:"
            f"{ACCOUNT_BROKER_PORT}."
        ) from exc

    if not response_line or len(response_line) > 4 * 1024 * 1024:
        raise RuntimeError("Locust account broker returned an invalid response.")
    response = json.loads(response_line)
    if not response.get("ok"):
        raise RuntimeError(response.get("error", "Locust account shard unavailable."))
    accounts = response.get("accounts")
    if not isinstance(accounts, list) or not accounts:
        raise RuntimeError("Locust account broker returned an empty account shard.")
    logger.info(
        "Worker %s assigned exclusive account shard %s (CSV rows %s–%s).",
        worker_id,
        response["slot"] + 1,
        response["start"] + 1,
        response["end"],
    )
    return accounts


def _next_account(worker_id):
    if ROLE == "worker":
        if not worker_id:
            raise RuntimeError("Locust worker runner did not provide a worker ID.")
        with _WORKER_POOL_LOCK:
            if worker_id not in _WORKER_POOLS:
                _WORKER_POOLS[worker_id] = {
                    "accounts": _fetch_worker_account_shard(worker_id),
                    "next": 0,
                }
            pool = _WORKER_POOLS[worker_id]
            if pool["next"] >= len(pool["accounts"]):
                raise RuntimeError(
                    "This Locust worker exhausted its exclusive account shard. "
                    "Increase the test account pool before spawning more users."
                )
            account = pool["accounts"][pool["next"]]
            pool["next"] += 1
            return account

    if not _ACCOUNTS:
        return None
    with _ACCOUNT_LOCK:
        index = next(_ACCOUNT_SEQUENCE)
    if index >= len(_ACCOUNTS):
        raise RuntimeError("The Locust test account pool is exhausted.")
    return _ACCOUNTS[index]


@events.test_start.add_listener
def validate_load_test_target(environment, **_kwargs):
    if ROLE == "worker":
        return

    options = environment.parsed_options
    requested_users = getattr(options, "num_users", None) if options else None
    if requested_users and requested_users > MAX_USERS:
        raise StopTest(f"This test profile is capped at {MAX_USERS:,} virtual users.")

    target = environment.host or getattr(options, "host", None)
    if not target:
        raise StopTest("Set Locust --host to the authorized CENTLEWOOD test URL.")

    parsed_target = urlsplit(target)
    allowed_hosts = {
        item.strip().lower()
        for item in os.environ.get("LOCUST_ALLOWED_HOSTS", "").split(",")
        if item.strip()
    }
    if not parsed_target.hostname or parsed_target.hostname.lower() not in allowed_hosts:
        raise StopTest(
            "The target host must exactly match an entry in LOCUST_ALLOWED_HOSTS."
        )

    allow_http = os.environ.get("LOCUST_ALLOW_HTTP", "0") == "1"
    if parsed_target.scheme != "https" and not (
        parsed_target.scheme == "http" and allow_http
    ):
        raise StopTest(
            "HTTPS is required. Set LOCUST_ALLOW_HTTP=1 only for a private test network."
        )

    if os.environ.get("LOCUST_AUTHORIZED_TARGET") != "I_OWN_OR_AM_AUTHORIZED":
        raise StopTest(
            "Set LOCUST_AUTHORIZED_TARGET=I_OWN_OR_AM_AUTHORIZED after confirming "
            "this is an authorized test environment."
        )

    if not _ACCOUNTS:
        raise StopTest(
            "Configure a dedicated Locust account pool with LOCUST_USERS_CSV "
            "before starting the authenticated workload."
        )
    target_users = requested_users or getattr(environment.runner, "target_user_count", 0)
    if target_users > MAX_USERS:
        raise StopTest(f"This test profile is capped at {MAX_USERS:,} virtual users.")
    if target_users and target_users > len(_ACCOUNTS):
        raise StopTest(
            f"The test requested {target_users} users but the CSV has only "
            f"{len(_ACCOUNTS)} unique accounts."
        )
    if _WRITE_ENABLED and not _ACCOUNTS:
        raise StopTest(
            "Comment writes require test accounts; configure LOCUST_USERS_CSV "
            "or LOCUST_USERNAME/LOCUST_PASSWORD."
        )


class CentlewoodUser(HttpUser):
    wait_time = between(2, 6)
    abstract = False

    def on_start(self):
        self.access_token = None
        self.refresh_token = None
        self.series_ids = []
        self.episode_ids = []
        self.catalog_page = 1
        self.catalog_genre = None
        worker_id = getattr(self.environment.runner, "client_id", None)
        self.account = _next_account(worker_id)
        if self.account:
            self._login()

    def _login(self):
        with self.client.post(
            "/api/auth/token/",
            json=self.account,
            name="POST /api/auth/token/",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"JWT login returned HTTP {response.status_code}")
                return False
            try:
                tokens = response.json()
            except ValueError:
                response.failure("JWT login returned invalid JSON")
                return False

            if not tokens.get("access") or not tokens.get("refresh"):
                response.failure("JWT login response did not contain both tokens")
                return False
            self.access_token = tokens["access"]
            self.refresh_token = tokens["refresh"]
            response.success()
            return True

    def _refresh_access_token(self):
        if not self.refresh_token:
            return False
        with self.client.post(
            "/api/auth/token/refresh/",
            json={"refresh": self.refresh_token},
            name="POST /api/auth/token/refresh/",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"JWT refresh returned HTTP {response.status_code}")
                return False
            try:
                tokens = response.json()
            except ValueError:
                response.failure("JWT refresh returned invalid JSON")
                return False
            if not tokens.get("access"):
                response.failure("JWT refresh response did not contain an access token")
                return False
            self.access_token = tokens["access"]
            self.refresh_token = tokens.get("refresh", self.refresh_token)
            response.success()
            return True

    def _request_json(self, method, path, *, name, **kwargs):
        headers = dict(kwargs.pop("headers", {}))
        if self.access_token:
            headers["Authorization"] = f"Bearer {self.access_token}"

        for attempt in range(2):
            with self.client.request(
                method,
                path,
                name=name,
                headers=headers,
                catch_response=True,
                **kwargs,
            ) as response:
                if response.status_code == 401 and attempt == 0 and self._refresh_access_token():
                    headers["Authorization"] = f"Bearer {self.access_token}"
                    response.success()
                    continue
                if not 200 <= response.status_code < 300:
                    response.failure(f"HTTP {response.status_code}")
                    return None
                if response.status_code == 204:
                    response.success()
                    return {}
                try:
                    payload = response.json()
                except ValueError:
                    response.failure("Response was not valid JSON")
                    return None
                response.success()
                return payload
        return None

    @task(10)
    def browse_series(self):
        genre = random.choice(GENRES)
        if genre != self.catalog_genre:
            self.catalog_page = 1
            self.catalog_genre = genre
        params = {
            "page": self.catalog_page,
            "page_size": 24,
            "genre": genre,
        }
        payload = self._request_json(
            "GET",
            "/api/series/",
            name="GET /api/series/?genre=&page=",
            params=params,
        )
        if not isinstance(payload, dict):
            return
        results = payload.get("results", [])
        if isinstance(results, list):
            found = [item["id"] for item in results if isinstance(item, dict) and "id" in item]
            if found:
                self.series_ids = found
        self.catalog_page = self.catalog_page + 1 if payload.get("next") else 1

    @task(4)
    def view_series_detail(self):
        if not self.series_ids:
            self.browse_series()
            if not self.series_ids:
                return

        serie_id = random.choice(self.series_ids)
        payload = self._request_json(
            "GET",
            f"/api/series/{serie_id}/",
            name="GET /api/series/[id]/",
        )
        if not isinstance(payload, dict):
            return

        episode_ids = []
        for season in payload.get("seasons", []):
            if isinstance(season, dict):
                episode_ids.extend(
                    episode["id"]
                    for episode in season.get("episodes", [])
                    if isinstance(episode, dict) and "id" in episode
                )
        if episode_ids:
            self.episode_ids = episode_ids

    @task(3)
    def read_episode_comments(self):
        if not self.episode_ids:
            self.view_series_detail()
            if not self.episode_ids:
                return

        episode_id = random.choice(self.episode_ids)
        self._request_json(
            "GET",
            f"/api/series/episodes/{episode_id}/comments/",
            name="GET /api/series/episodes/[id]/comments/",
        )

    @task(1)
    def post_episode_comment(self):
        if not _WRITE_ENABLED or not self.access_token:
            return
        if not self.episode_ids:
            self.view_series_detail()
            if not self.episode_ids:
                return

        episode_id = random.choice(self.episode_ids)
        self._request_json(
            "POST",
            f"/api/series/episodes/{episode_id}/comments/",
            name="POST /api/series/episodes/[id]/comments/",
            json={"content": f"Load-test comment {uuid.uuid4().hex}"},
        )
