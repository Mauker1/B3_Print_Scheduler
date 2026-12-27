# SPDX-FileCopyrightText: Copyright (C) 2026 Mauker and the Bespok3d contributors
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Scheduled prints, as a Moonraker component.

Moonraker imports this file, so it runs inside Moonraker's process and on its event loop. It is
kept thin for that reason: it holds no schedule, applies no rule and starts nothing. Every request
is passed to the print scheduler service on the loopback interface, which decides, and the answer
is passed back. A scheduler that is stopped costs a client one clear error and Moonraker nothing.

What it adds is what a separate web page cannot have: a client that is already connected to
Moonraker reads the schedule over that same connection, behind that same login, finds out that
there is a scheduler from Moonraker's own component list, and is told when the schedule changes
instead of asking over and over.

It imports nothing from Moonraker, so it does not depend on where a given version keeps its names.

Starting a held job and accepting its toolheads are deliberately not here. Both can begin a print
at once, and they belong on the scheduler's page, where everything about the job is on screen.
"""

from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

ENDPOINT_ROOT = "/server/scheduled_prints"
CHANGED_EVENT = "scheduled_prints:scheduled_prints_changed"
DEFAULT_SERVER = "http://127.0.0.1:8095"

CONNECT_TIMEOUT_SECONDS = 2.0
READ_TIMEOUT_SECONDS = 15.0
# The service answers a change once the schedule is free, and while it starts a print it can hold
# the schedule for up to a minute. Giving up sooner would call a job refused that was then saved.
CHANGE_TIMEOUT_SECONDS = 75.0

HTTP_BAD_REQUEST = 400
# Said too when the scheduler is not running. The obvious 503 is taken: Moonraker answers 503 when
# Klipper is down, and Fluidd reads it from anywhere as the printer itself having failed.
HTTP_BAD_GATEWAY = 502

# What a client may send about a job. Anything else in the request is dropped here.
JOB_FIELDS = (
    "filename",
    "start_at",
    "typed_time",
    "timezone_name",
    "toolheads_chosen",
    "materials_acknowledged",
)
# Read as real yes or no answers. Sent in a web address they arrive as the text "false", which
# would otherwise count as yes, and one of these is the promise that the bed is clear.
JOB_YES_OR_NO_FIELDS = ("bed_acknowledged", "level_bed", "record_timelapse")


class ScheduledPrints:
    """Passes the schedule between Moonraker's clients and the scheduler service."""

    def __init__(self, config: Any) -> None:
        self.server = config.get_server()
        self.service_url = str(config.get("server", DEFAULT_SERVER)).rstrip("/")
        self.http_client = self.server.lookup_component("http_client")
        self.server.register_notification(CHANGED_EVENT)
        self._register_endpoints()

    def _register_endpoints(self) -> None:
        for name, method, answer in (
            ("status", "GET", self._answer_status),
            ("list", "GET", self._answer_list),
            ("printer", "GET", self._answer_printer),
            ("file", "GET", self._answer_file),
            ("wording", "GET", self._answer_wording),
            ("add", "POST", self._add),
            ("update", "POST", self._update),
            ("cancel", "POST", self._cancel),
        ):
            self.server.register_endpoint(f"{ENDPOINT_ROOT}/{name}", [method], answer)
        # The service's own way of saying that something changed. Anyone else calling it can only
        # make clients read the schedule once more.
        self.server.register_endpoint(
            f"{ENDPOINT_ROOT}/changed", ["POST"], self._tell_clients, transports=["http"]
        )

    async def _answer_status(self, _web_request: Any) -> dict[str, Any]:
        """Whether the scheduler is running. Not running is an answer here, not an error."""
        response = await self._ask("GET", "/health", None, READ_TIMEOUT_SECONDS)
        if response.has_error():
            return {"connected": False, "version": None}
        return {"connected": True, "version": response.json().get("version")}

    async def _answer_list(self, _web_request: Any) -> Any:
        return await self._read("/jobs")

    async def _answer_printer(self, _web_request: Any) -> Any:
        return await self._read("/printer")

    async def _answer_file(self, web_request: Any) -> Any:
        filename = web_request.get_str("filename")
        return await self._read(f"/file?filename={quote(filename, safe='')}")

    async def _answer_wording(self, web_request: Any) -> Any:
        language = web_request.get_str("language", "en")
        return await self._read(f"/wording?language={quote(language, safe='')}")

    async def _add(self, web_request: Any) -> dict[str, Any]:
        return await self._change("/jobs", job_in(web_request))

    async def _update(self, web_request: Any) -> dict[str, Any]:
        named = {"job_id": web_request.get_str("job_id")}
        return await self._change("/jobs/update", {**job_in(web_request), **named})

    async def _cancel(self, web_request: Any) -> dict[str, Any]:
        return await self._change("/jobs/cancel", {"job_id": web_request.get_str("job_id")})

    async def _tell_clients(self, _web_request: Any) -> str:
        self.server.send_event(CHANGED_EVENT)
        return "ok"

    async def _ask(
        self, method: str, path: str, body: dict[str, Any] | None, timeout_seconds: float
    ) -> Any:
        return await self.http_client.request(
            method,
            f"{self.service_url}{path}",
            body,
            connect_timeout=CONNECT_TIMEOUT_SECONDS,
            request_timeout=timeout_seconds,
        )

    async def _read(self, path: str) -> Any:
        response = await self._ask("GET", path, None, READ_TIMEOUT_SECONDS)
        if response.has_error():
            raise self._failure(response)
        return response.json()

    async def _change(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        """Ask for a change, and give back the job, or why the scheduler would not take it.

        A refusal is a result rather than an error. An error in Moonraker carries one line of
        text, and a refusal carries more: a key and its values, so that a client can say it in
        the reader's own language.
        """
        response = await self._ask("POST", path, body, CHANGE_TIMEOUT_SECONDS)
        if not response.has_error():
            return {"job": response.json(), "refused": None}
        said = what_the_service_said(response)
        if response.status_code != HTTP_BAD_REQUEST or "error_key" not in said:
            raise self._failure(response)
        return {
            "job": None,
            "refused": {
                "message": said["error"],
                "key": said["error_key"],
                "values": said.get("error_values") or {},
            },
        }

    def _failure(self, response: Any) -> Exception:
        said = what_the_service_said(response)
        if "error" not in said:
            return self._moonraker_error(
                f"The print scheduler did not answer: {response.error}", HTTP_BAD_GATEWAY
            )
        malformed = response.status_code == HTTP_BAD_REQUEST
        status = HTTP_BAD_REQUEST if malformed else HTTP_BAD_GATEWAY
        return self._moonraker_error(str(said["error"]), status)

    def _moonraker_error(self, message: str, status: int) -> Exception:
        failure: Exception = self.server.error(message, status)
        return failure


def what_the_service_said(response: Any) -> dict[str, Any]:
    """The service's own JSON out of a failed response, or nothing when it never answered.

    Read with Python's own reader. Moonraker's raises a different error where msgspec is installed.
    """
    try:
        said = json.loads(response.content)
    except ValueError:
        return {}
    return said if isinstance(said, dict) else {}


def job_in(web_request: Any) -> dict[str, Any]:
    """The job a client described, holding only what a job has."""
    sent = web_request.get_args()
    job = {name: sent[name] for name in JOB_FIELDS if name in sent}
    for name in JOB_YES_OR_NO_FIELDS:
        if sent.get(name) is not None:
            job[name] = web_request.get_boolean(name)
    return job


def load_component(config: Any) -> ScheduledPrints:
    """What Moonraker calls for a `[scheduled_prints]` section."""
    return ScheduledPrints(config)
