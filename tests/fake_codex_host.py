"""A stand-in for Codex's task tools and the three role windows, for tests only.

Response shapes and waiting rules follow the task tools in the public openai/codex
source (codex-rs/tui/src/dynamic_tools.rs, read on 2026-12-23), plus the ``hostId``
field that the desktop app adds.  Time is simulated.  Passing against this host is
not a real Codex acceptance run.
"""

from __future__ import annotations

import collections
import json
import re
from pathlib import Path


READY_LINE = "本轮只回复以下一句，不调用工具："
RESULT_MARKER = re.compile(r"最终回复必须包含：\n(SOL_(EXECUTION|ACCEPTANCE|CLOSEOUT)_RESULT_V1)")
DEFAULT_REPORTS = {
    "execution": ("COMPLETE", "已按目标完成"),
    "acceptance": ("PASS", "已逐条核对，符合目标"),
    "closeout": ("TECHNICALLY_CLOSED", "目标、证据一致"),
}


class FakeCodexHost:
    def __init__(
        self,
        driver,
        root: Path,
        *,
        project_id: str = "project-fake",
        controller: str = "thread-sol",
        delivery: str = "delegated",  # or "userMessage" (older Codex) or "hidden"
        minutes: dict | None = None,
        reports: dict | None = None,
        effects: dict | None = None,
        max_wait_ms: int = 120000,
        reported_cwd: str | None = None,
        lose_receipts: bool = False,
        ready_prefix: str = "",
    ):
        self.driver, self.root, self.project_id = driver, Path(root), project_id
        self.controller, self.delivery = controller, delivery
        self.minutes = minutes or {}
        self.reports = {**DEFAULT_REPORTS, **(reports or {})}
        self.effects = effects or {}
        self.max_wait_ms, self.lose_receipts = max_wait_ms, lose_receipts
        self.reported_cwd, self.ready_prefix = reported_cwd or str(root), ready_prefix
        self.clock = 0.0
        self.threads: dict[str, dict] = {}
        self.add_thread(controller, "old title")
        self.calls: collections.Counter = collections.Counter()
        self.prompts: dict[str, str] = {}
        self.wait_timeouts: list[int] = []

    # ------------------------------------------------------------ driver side
    def advance(self, request: dict) -> dict:
        request = {"schema": self.driver.REQUEST_SCHEMA, **request}
        return self.driver.advance(self.root, request, project_id=self.project_id)

    def start(self, objective: str = "做一个小工具", kind: str = "INIT") -> dict:
        project = {
            "project_id": self.project_id,
            "host_id": "local",
            "root": str(self.root),
            "sol_thread_id": self.controller,
            "is_git_repository": False,
        }
        if kind == "INIT":
            project["fresh_asserted"] = True
        return self.advance({"kind": kind, "objective": objective, "project": project})

    def say(self, text: str) -> dict:
        return self.advance(
            {"kind": "USER_INPUT", "text": text, "source_thread_id": self.controller}
        )

    def observe(self, action: dict, result) -> dict:
        return self.advance(
            {
                "kind": "OBSERVATION",
                "action_id": action["action_id"],
                "observation_id": action["observation_id"],
                "tool": action["tool"],
                "result": result,
            }
        )

    def follow(self, response: dict, *, stop_before: str | None = None, limit: int = 2000) -> dict:
        """Do what 00 does: carry out next_action until the user is needed."""
        for _ in range(limit):
            action = response["next_action"]
            if action["kind"] in {"WAIT_USER", "TERMINAL"} or action["operation"] == stop_before:
                return response
            result = json.loads(json.dumps(self.call(action["tool"], action["args"])))
            if action["kind"] == "HOST_MUTATE" and self.lose_receipts:
                response = self.advance({"kind": "TICK"})
            else:
                response = self.observe(action, result)
        raise AssertionError("the driver never returned to the user")

    def run_round(self, objective: str = "做一个小工具", kind: str = "INIT") -> dict:
        self.follow(self.start(objective, kind))
        return self.follow(self.say("去执行"))

    # ------------------------------------------------------------ role side
    def add_thread(self, thread_id: str, title: str) -> dict:
        self.threads[thread_id] = {
            "title": title, "preview": "", "flags": [], "turns": [], "job": None, "revision": 0,
        }
        return self.threads[thread_id]

    def deliver(self, thread_id: str, tool: str, prompt: str) -> None:
        thread = self.threads[thread_id]
        thread["preview"] = thread["preview"] or prompt
        if self.delivery == "delegated":
            item = {
                "type": "functionCallOutput", "id": f"in-{len(thread['turns'])}", "name": tool,
                "namespace": "codex_app",
                "codexDelegation": {"sourceThreadId": self.controller, "input": prompt[:1999]},
            }
        elif self.delivery == "userMessage":
            item = {"type": "userMessage", "id": f"in-{len(thread['turns'])}",
                    "content": [{"type": "text", "text": prompt[:1999]}]}
        else:
            item = {"type": "functionCallOutput", "id": f"in-{len(thread['turns'])}", "name": tool}
        marker = RESULT_MARKER.findall(prompt)
        if marker:
            name, stage = marker[-1][0], marker[-1][1].lower()
            self.prompts[stage] = prompt
            action_id = re.match(r"\[sol-action:([0-9a-f]{64})\]", prompt).group(1)
            report = self.reports[stage]
            if isinstance(report, tuple):
                body = {"action_id": action_id, "stage": stage, "status": report[0], "summary": report[1]}
                report = f"{name}\n{json.dumps(body, ensure_ascii=False)}"
            text = report.replace("<ACTION_ID>", action_id)
            minutes, effect = self.minutes.get(stage, 0), self.effects.get(stage)
        else:
            text, minutes, effect = self.ready_prefix + prompt.rsplit(READY_LINE, 1)[1], 0, None
        self.work(thread_id, text, minutes=minutes, effect=effect, items=[item])

    def work(self, thread_id: str, text: str, *, minutes: float = 0, effect=None, items=()) -> None:
        """Open a turn that ends with ``text`` after the given simulated minutes."""
        thread = self.threads[thread_id]
        turn = {"id": f"turn-{len(thread['turns']) + 1}", "status": "inProgress", "items": list(items)}
        thread["turns"].insert(0, turn)
        thread["job"] = {"at": self.clock + 60 * minutes, "text": text, "effect": effect}
        thread["revision"] += 1
        self.settle()

    def settle(self) -> None:
        for thread in self.threads.values():
            job = thread["job"]
            if job is None or thread["flags"] or job["at"] > self.clock:
                continue
            if job["effect"] is not None:
                job["effect"](self.root)
            turn = thread["turns"][0]
            turn["items"].append({"type": "agentMessage", "id": "answer", "text": job["text"], "phase": "final"})
            turn["status"], thread["job"] = "completed", None
            thread["revision"] += 1

    @staticmethod
    def status(thread: dict) -> dict:
        if thread["job"] is None:
            return {"type": "idle"}
        return {"type": "active", "activeFlags": list(thread["flags"])}

    # ------------------------------------------------------------ Host tools
    def call(self, tool: str, args: dict):
        self.calls[tool] += 1
        return getattr(self, tool)(**args)

    def create_thread(self, target: dict, prompt: str):
        thread_id = f"thread-{len(self.threads)}"
        self.add_thread(thread_id, "untitled")
        self.deliver(thread_id, "create_thread", prompt)
        return {"threadId": thread_id, "hostId": "local"}

    def set_thread_title(self, threadId: str, title: str):
        self.threads[threadId]["title"] = title
        return {"threadId": threadId, "title": title}

    def send_message_to_thread(self, threadId: str, hostId: str, prompt: str):
        self.deliver(threadId, "send_message_to_thread", prompt)
        return {"threadId": threadId}

    def list_threads(self, limit: int):
        return {
            "schemaVersion": 5,
            "pinnedThreads": [],
            "threads": [
                {
                    "id": thread_id, "kind": "codex", "hostId": "local", "projectId": self.project_id,
                    "title": thread["title"], "summary": thread["preview"][:300],
                    "status": self.status(thread)["type"], "cwd": self.reported_cwd,
                }
                for thread_id, thread in self.threads.items()
            ][-limit:],
            "unavailableHosts": [],
            "unavailableSources": [],
        }

    def read_thread(self, threadId: str, hostId: str, turnLimit: int, includeOutputs: bool):
        thread = self.threads[threadId]
        return {
            "schemaVersion": 1,
            "thread": {"id": threadId, "kind": "codex", "title": thread["title"], "status": self.status(thread)},
            "page": {
                "order": "newest_first", "limit": turnLimit,
                "hasMore": len(thread["turns"]) > turnLimit, "nextCursor": None,
            },
            "turns": [
                {"id": turn["id"], "status": turn["status"], "error": None, "items": turn["items"][-20:]}
                for turn in thread["turns"][:turnLimit]
            ],
        }

    def wait_threads(self, targets: list, timeoutMs: int):
        self.wait_timeouts.append(timeoutMs)
        if timeoutMs > self.max_wait_ms:
            return {"isError": True, "error": f"timeoutMs must not exceed {self.max_wait_ms}"}
        target, deadline = targets[0], self.clock + timeoutMs / 1000
        thread = self.threads[target["threadId"]]
        while True:
            self.settle()
            status, turn = self.status(thread), thread["turns"][0]
            cursor = json.dumps([thread["revision"], status, turn["id"], turn["status"]])
            changed, wake = target.get("afterCursor") != cursor, None
            if status["type"] == "idle" and changed:
                wake = {"threadId": target["threadId"], "reason": "turnCompleted", "turnId": turn["id"]}
            elif status.get("activeFlags"):
                wake = {"threadId": target["threadId"], "reason": "actionableStatus"}
            if wake is not None or self.clock >= deadline:
                break
            job = thread["job"]
            self.clock = deadline if job is None else min(deadline, max(job["at"], self.clock))
        return {
            "timedOut": wake is None,
            "wake": wake,
            "polls": [
                {
                    "schemaVersion": 1,
                    "thread": {"id": target["threadId"], "hostId": "local", "status": status},
                    "cursor": cursor,
                    "changed": changed,
                    "latestTurn": {"id": turn["id"], "status": turn["status"], "error": None},
                }
            ],
        }
