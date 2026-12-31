# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""The Moonraker component, against the real scheduler service.

Only Moonraker is a stand-in here, and it is small: what the component asks of it is to register
endpoints and one notification, and to make a web request. The service on the other side is the
one that ships, served on a real socket, so an endpoint renamed on one side alone fails here
instead of on a printer.
"""

from __future__ import annotations

import asyncio
import importlib.util
import json
import re
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest
from print_scheduler import ScheduleService, ScheduleStore, Settings, build_server
from print_scheduler.messages import say
from print_scheduler.moonraker import SCHEDULE_CHANGED_PATH
from printer_stand_in import BENCHY, CHINESE_NAME, StandInPrinter

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
COMPONENT_PATH = PLUGIN_ROOT / "files" / "moonraker" / "scheduled_prints.py"
FRAGMENT_PATH = PLUGIN_ROOT / "files" / "etc" / "moonraker" / "print-scheduler.cfg"
FAR_FUTURE = 4_102_444_800.0
NOBODY_LISTENS_HERE = "http://127.0.0.1:1"


def load_component_module() -> Any:
    """Load the file the way Moonraker does: by its path, and as no part of our package."""
    described = importlib.util.spec_from_file_location("scheduled_prints", COMPONENT_PATH)
    assert described is not None and described.loader is not None
    module = importlib.util.module_from_spec(described)
    described.loader.exec_module(module)
    return module


COMPONENT = load_component_module()


class MoonrakerError(Exception):
    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


class UnreadableByMsgspecError(Exception):
    pass


@dataclass
class StandInResponse:
    status_code: int
    content: bytes
    error: Exception | None = None

    def has_error(self) -> bool:
        return self.error is not None

    def json(self) -> Any:
        # What Moonraker does where msgspec is installed: its error is not a ValueError.
        try:
            return json.loads(self.content)
        except ValueError as unreadable:
            raise UnreadableByMsgspecError from unreadable


class StandInHttpClient:
    """Moonraker's own client, as far as the component can tell."""

    async def request(
        self, method: str, url: str, body: Any = None, **timeouts: float
    ) -> StandInResponse:
        assert timeouts["request_timeout"] > 0
        return await asyncio.to_thread(self._fetch, method, url, body)

    @staticmethod
    def _fetch(method: str, url: str, body: Any) -> StandInResponse:
        sent = None if body is None else json.dumps(body).encode("utf-8")
        headers = {} if body is None else {"Content-Type": "application/json"}
        try:
            request = Request(url, data=sent, method=method, headers=headers)
            with urlopen(request, timeout=5) as response:
                return StandInResponse(response.status, response.read())
        except HTTPError as refused:
            return StandInResponse(refused.code, refused.read(), refused)
        except OSError as unreachable:
            return StandInResponse(599, b"", unreachable)


@dataclass
class StandInWebRequest:
    """One client's request, with Moonraker's own reading of a yes or a no."""

    args: dict[str, Any] = field(default_factory=dict)

    def get_args(self) -> dict[str, Any]:
        return self.args

    def get_str(self, name: str, default: str | None = None) -> str:
        if name not in self.args and default is not None:
            return default
        if name not in self.args:
            raise MoonrakerError(f"No data for argument: {name}")
        return str(self.args[name])

    def get_boolean(self, name: str) -> bool:
        said = str(self.args[name]).lower()
        if said not in ("true", "false"):
            raise MoonrakerError(f"Unable to convert argument {name}")
        return said == "true"


class StandInMoonraker:
    """The server, and the config that hands it over."""

    error = MoonrakerError

    def __init__(self, service_url: str) -> None:
        self.service_url = service_url
        self.endpoints: dict[str, Any] = {}
        self.methods: dict[str, list[str]] = {}
        self.transports: dict[str, Any] = {}
        self.notifications: list[str] = []
        self.events: list[str] = []

    def get_server(self) -> StandInMoonraker:
        return self

    def get(self, option: str, default: str) -> str:
        return self.service_url if option == "server" else default

    def lookup_component(self, name: str) -> StandInHttpClient:
        assert name == "http_client"
        return StandInHttpClient()

    def register_notification(self, event: str) -> None:
        self.notifications.append(event)

    def register_endpoint(
        self, path: str, methods: list[str], answer: Any, transports: Any = None
    ) -> None:
        self.endpoints[path] = answer
        self.methods[path] = methods
        self.transports[path] = transports

    def send_event(self, event: str) -> None:
        self.events.append(event)

    def call(self, name: str, **args: Any) -> Any:
        answer = self.endpoints[f"/server/scheduled_prints/{name}"]
        return asyncio.run(answer(StandInWebRequest(args)))


def moonraker_with_the_component(service_url: str) -> StandInMoonraker:
    moonraker = StandInMoonraker(service_url)
    COMPONENT.load_component(moonraker)
    return moonraker


@pytest.fixture(name="schedule")
def fixture_schedule(tmp_path: Path) -> ScheduleService:
    return ScheduleService(
        ScheduleStore(tmp_path / "jobs.json"),
        StandInPrinter(),
        Settings(tmp_path / "user_vars.json"),
    )


@pytest.fixture(name="moonraker")
def fixture_moonraker(schedule: ScheduleService) -> Iterator[StandInMoonraker]:
    server = build_server("127.0.0.1", 0, schedule)
    serving = threading.Thread(target=server.serve_forever, daemon=True)
    serving.start()
    try:
        yield moonraker_with_the_component(f"http://127.0.0.1:{server.server_address[1]}")
    finally:
        server.shutdown()
        server.server_close()
        serving.join(timeout=5)


def a_job(**changes: Any) -> dict[str, Any]:
    return {"filename": BENCHY, "start_at": FAR_FUTURE, "bed_acknowledged": True, **changes}


def test_a_job_added_through_moonraker_is_on_the_schedule(
    moonraker: StandInMoonraker, schedule: ScheduleService
) -> None:
    added = moonraker.call("add", **a_job(level_bed=False, record_timelapse=True))
    assert added["refused"] is None
    [job] = schedule.jobs()
    assert added["job"]["job_id"] == job.job_id
    assert (job.filename, job.level_bed, job.record_timelapse) == (BENCHY, False, True)
    [listed] = moonraker.call("list")["jobs"]
    assert listed["job_id"] == job.job_id


def test_a_job_can_be_changed_and_cancelled(
    moonraker: StandInMoonraker, schedule: ScheduleService
) -> None:
    job_id = moonraker.call("add", **a_job())["job"]["job_id"]
    moved = moonraker.call("update", job_id=job_id, **a_job(start_at=FAR_FUTURE + 60))
    assert moved["job"]["start_at"] == FAR_FUTURE + 60
    assert moonraker.call("cancel", job_id=job_id)["job"]["state"] == "cancelled"
    assert schedule.jobs()[0].state.value == "cancelled"


def test_a_refusal_is_a_result_a_client_can_say_in_its_own_language(
    moonraker: StandInMoonraker, schedule: ScheduleService
) -> None:
    refused = moonraker.call("add", **a_job(start_at=time.time() - 3600))
    assert refused["job"] is None
    assert refused["refused"]["key"]
    assert refused["refused"]["message"]
    assert isinstance(refused["refused"]["values"], dict)
    assert schedule.jobs() == []


@pytest.mark.parametrize("no", [False, "false", "False"])
def test_a_bed_not_promised_clear_is_never_read_as_promised(
    moonraker: StandInMoonraker, schedule: ScheduleService, no: Any
) -> None:
    # In a web address a no is the text "false", and any text at all counts as true in Python.
    refused = moonraker.call("add", **a_job(bed_acknowledged=no))
    assert refused["refused"] is not None
    assert schedule.jobs() == []


def test_a_preference_left_open_stays_open(
    moonraker: StandInMoonraker, schedule: ScheduleService
) -> None:
    moonraker.call("add", **a_job(level_bed=None))
    assert schedule.jobs()[0].level_bed is None
    assert schedule.jobs()[0].record_timelapse is None


def test_a_file_is_described_whatever_its_name(moonraker: StandInMoonraker) -> None:
    assert moonraker.call("file", filename=CHINESE_NAME)["filename"] == CHINESE_NAME


@pytest.mark.parametrize(
    ("asked", "given"), [("pt-BR", "pt-BR"), ("pt", "pt-BR"), ("de", "en"), ("../x", "en")]
)
def test_the_wording_comes_in_the_language_asked_for_or_the_closest(
    moonraker: StandInMoonraker, asked: str, given: str
) -> None:
    answered = moonraker.call("wording", language=asked)
    assert answered["language"] == given
    assert answered["sentences"]["page.tomorrow"] == say(given, "page.tomorrow")


def test_the_printer_and_the_status_are_answered(moonraker: StandInMoonraker) -> None:
    assert moonraker.call("printer")["reachable"] is True
    status = moonraker.call("status")
    assert status["connected"] is True
    assert status["version"]


def test_a_malformed_request_is_an_error_and_not_a_refusal(moonraker: StandInMoonraker) -> None:
    with pytest.raises(MoonrakerError) as malformed:
        moonraker.call("add", **a_job(toolheads_chosen="T0"))
    assert malformed.value.status_code == 400


def test_a_stopped_scheduler_is_an_answer_for_status_and_a_clear_error_for_the_rest() -> None:
    moonraker = moonraker_with_the_component(NOBODY_LISTENS_HERE)
    assert moonraker.call("status") == {"connected": False, "version": None}
    for name, sent in (("list", {}), ("add", a_job())):
        with pytest.raises(MoonrakerError, match="did not answer") as stopped:
            moonraker.call(name, **sent)
        # Never 503, which Fluidd takes to mean that the printer has failed.
        assert stopped.value.status_code == 502


def test_clients_are_told_when_the_service_says_something_changed() -> None:
    moonraker = moonraker_with_the_component(NOBODY_LISTENS_HERE)
    moonraker.call("changed")
    assert moonraker.events == moonraker.notifications
    # Moonraker names the notification after what follows the colon.
    assert moonraker.events[0].split(":")[1] == "scheduled_prints_changed"


def test_the_service_announces_where_the_component_listens() -> None:
    moonraker = moonraker_with_the_component(NOBODY_LISTENS_HERE)
    assert moonraker.methods[SCHEDULE_CHANGED_PATH] == ["POST"]
    assert moonraker.transports[SCHEDULE_CHANGED_PATH] == ["http"]


def test_nothing_that_can_start_a_print_at_once_is_offered() -> None:
    moonraker = moonraker_with_the_component(NOBODY_LISTENS_HERE)
    offered = {path.rsplit("/", 1)[1] for path in moonraker.endpoints}
    assert offered == {
        "status", "list", "printer", "file", "wording", "add", "update", "cancel", "changed",
    }


def test_the_config_names_the_component_and_the_port_the_service_binds() -> None:
    fragment = FRAGMENT_PATH.read_text(encoding="utf-8")
    manifest = json.loads((PLUGIN_ROOT / "manifest.json").read_text(encoding="utf-8"))
    [port] = manifest["install"]["service"][0]["ports"]
    assert re.findall(r"^\[(\w+)\]$", fragment, re.M) == [COMPONENT_PATH.stem]
    assert f"\nserver: http://127.0.0.1:{port}\n" in fragment
