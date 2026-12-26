"""Behaviour added in 0.4.0: long stages, readable failures, file comparison, rounds.

The Host here is simulated (see fake_codex_host.py); these tests do not replace a
real Codex acceptance run.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fake_codex_host import FakeCodexHost


DRIVER_PATH = Path(
    os.environ.get("SOL_DRIVER_UNDER_TEST")
    or Path(__file__).resolve().parents[1]
    / "release" / "sol-project-orchestrator" / "scripts" / "sol_driver.py"
)
SPEC = importlib.util.spec_from_file_location("sol_driver_rounds", DRIVER_PATH)
assert SPEC is not None and SPEC.loader is not None
driver = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(driver)


class HostCase(unittest.TestCase):
    def setUp(self):
        self.root, state_home = self.new_dir(), self.new_dir()
        patch = mock.patch.object(driver, "STATE_HOME", state_home)
        patch.start()
        self.addCleanup(patch.stop)

    def new_dir(self) -> Path:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        return Path(temporary.name).resolve()

    def host(self, **options) -> FakeCodexHost:
        return FakeCodexHost(driver, options.pop("root", self.root), **options)

    def rows(self, sql: str) -> list[dict]:
        connection = sqlite3.connect(driver._ledger_path(self.root, "project-fake"))
        connection.row_factory = sqlite3.Row
        try:
            return [dict(row) for row in connection.execute(sql)]
        finally:
            connection.close()

    def assertPrompt(self, response: dict, *parts: str):
        for part in parts:
            self.assertIn(part, response["next_action"]["user_prompt"])


class LongRunTests(HostCase):
    def test_hour_long_stages_never_ask_the_user_to_poll(self):
        host = self.host(minutes={"execution": 60, "acceptance": 30, "closeout": 10})
        response = host.run_round()
        self.assertEqual(response["state"], "AWAIT_PRODUCT_DECISION")
        self.assertGreaterEqual(host.clock, 100 * 60)
        self.assertLess(host.calls["wait_threads"], 75)

    def test_very_long_work_checks_in_and_continues_on_request(self):
        host = self.host(minutes={"execution": 9})
        with mock.patch.object(driver, "MAX_RUNNING_WAITS", 2):
            response = host.run_round()
            self.assertEqual(response["state"], "NEEDS_INPUT")
            self.assertPrompt(response, "01 还在干活", "继续核对 / 停止", "ROLE_STILL_RUNNING:executor")
            nudges = 0
            while response["state"] == "NEEDS_INPUT":
                response, nudges = host.follow(host.say("继续核对")), nudges + 1
        self.assertEqual(response["state"], "AWAIT_PRODUCT_DECISION")
        self.assertEqual(nudges, 2)

    def test_role_waiting_for_approval_pauses_at_once_and_names_the_window(self):
        for flag, words in (("waitingOnApproval", "点授权"), ("waitingOnUserInput", "回答问题")):
            with self.subTest(flag=flag):
                host = self.host(root=self.new_dir(), project_id=f"project-{flag}", minutes={"execution": 20})
                host.follow(host.start())
                response = host.follow(host.say("去执行"), stop_before="WAIT_RESULT_EXECUTION")
                executor = host.threads["thread-1"]
                executor["flags"].append(flag)
                response = host.follow(response)
                self.assertEqual(response["state"], "NEEDS_INPUT")
                self.assertPrompt(response, "01 窗口在等你", words)
                self.assertLess(host.clock, 60)
                executor["flags"].clear()
                response = host.follow(host.say("继续核对"))
                self.assertEqual(response["state"], "AWAIT_PRODUCT_DECISION")

    def test_shorter_wait_is_used_when_the_host_rejects_a_long_one(self):
        host = self.host(minutes={"execution": 5}, max_wait_ms=60000)
        self.assertEqual(host.run_round()["state"], "AWAIT_PRODUCT_DECISION")
        self.assertIn(120000, host.wait_timeouts)
        self.assertIn(60000, host.wait_timeouts)

    def test_role_nudged_after_an_unreadable_report_is_waited_for(self):
        host = self.host(reports={"execution": "做完了，但忘了写结论"})
        response = host.run_round()
        self.assertEqual(response["state"], "NEEDS_INPUT")
        self.assertPrompt(response, "01 已经停下来了", "重发一次结论")
        send = self.rows("SELECT action_id FROM actions WHERE logical_key='send:execution'")[0]
        body = {"action_id": send["action_id"], "stage": "execution", "status": "COMPLETE", "summary": "补上结论"}
        host.work("thread-1", "SOL_EXECUTION_RESULT_V1\n" + json.dumps(body, ensure_ascii=False), minutes=15)
        response = host.follow(host.say("继续核对"))
        self.assertEqual(response["state"], "AWAIT_PRODUCT_DECISION")
        self.assertEqual(response["stage_reports"][0]["summary"], "补上结论")


class DeliveryTests(HostCase):
    def test_dispatches_are_recognised_however_codex_records_them(self):
        for delivery in ("delegated", "userMessage", "hidden"):
            for lose_receipts in (False, True):
                with self.subTest(delivery=delivery, lose_receipts=lose_receipts):
                    host = self.host(
                        root=self.new_dir(),
                        project_id=f"project-{delivery}-{lose_receipts}",
                        delivery=delivery,
                        lose_receipts=lose_receipts,
                    )
                    self.assertEqual(host.run_round()["state"], "AWAIT_PRODUCT_DECISION")
                    self.assertEqual(host.calls["create_thread"], 3)
                    self.assertEqual(host.calls["send_message_to_thread"], 3)
                    self.assertEqual(host.calls["set_thread_title"], 4)

    def test_ready_reply_may_carry_extra_words(self):
        host = self.host(ready_prefix="好的。\n")
        self.assertEqual(host.follow(host.start())["state"], "READY_FOR_AUTHORIZATION")

    def test_project_opened_through_a_link_is_the_same_project(self):
        link = self.new_dir() / "link"
        try:
            os.symlink(self.root, link, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"directory symlink unavailable: {exc}")
        host = self.host(reported_cwd=str(link))
        self.assertEqual(host.follow(host.start())["state"], "READY_FOR_AUTHORIZATION")

    def test_controller_does_not_have_to_copy_command_output(self):
        host = self.host()
        host.follow(host.start())
        with mock.patch.object(host, "read_thread", wraps=host.read_thread) as read:
            host.follow(host.say("去执行"))
        self.assertEqual([call.kwargs["includeOutputs"] for call in read.call_args_list], [False] * 3)


class ReportParsingTests(HostCase):
    def test_finished_reports_are_read_whatever_the_summary_contains(self):
        head = '{"action_id":"<ACTION_ID>","stage":"execution","status":"COMPLETE",'
        marker = "SOL_EXECUTION_RESULT_V1\n"
        cases = {
            "placeholder": ("COMPLETE", "新增 render()，支持 {name} 占位符"),
            "json in text": ("COMPLETE", '输出 {"sha256": "..."} 格式'),
            "lone brace": ("COMPLETE", "修掉多余的 } 和 {"),
            "code fence": f'{marker}```json\n{head}"summary":"完成"}}\n```\n以上。',
            "line break": f'{marker}{head}"summary":"第一行\n第二行"}}',
            "extra field": f'{marker}{head}"summary":"完成","files":["a.py"]}}',
            "earlier braces": f'{marker}说明 {{见下}}：\n{head}"summary":"完成"}}',
        }
        for name, report in cases.items():
            with self.subTest(name=name):
                host = self.host(
                    root=self.new_dir(), project_id=f"project-{name.replace(' ', '-')}",
                    reports={"execution": report},
                )
                self.assertEqual(host.run_round()["state"], "AWAIT_PRODUCT_DECISION")

    def test_two_different_conclusions_still_fail_closed(self):
        action_id = "a" * 64
        view = {
            "page": {"hasMore": False, "nextCursor": None, "order": "newest_first"},
            "turns": [{"status": "completed", "items": [
                {"type": "agentMessage", "text": "SOL_ACCEPTANCE_RESULT_V1\n" + json.dumps(
                    {"action_id": action_id, "stage": "acceptance", "status": status, "summary": "s"})}
                for status in ("PASS", "FAIL")
            ]}],
        }
        with self.assertRaisesRegex(driver.LedgerConflict, "MULTIPLE_ACCEPTANCE_RESULTS"):
            driver._parse_stage_result(view, "acceptance", action_id)


class ReadableOutcomeTests(HostCase):
    def test_failures_carry_their_reason_and_are_not_the_users_decision(self):
        cases = (
            ({"execution": ("BLOCKED", "缺少依赖 react")}, "EXECUTION_BLOCKED", "01 被卡住了", "缺少依赖 react"),
            ({"execution": ("PARTIAL", "只写完一半")}, "EXECUTION_PARTIAL", "01 只完成了一部分", "只写完一半"),
            (
                {"acceptance": ("FAIL", "空文件会崩溃"), "closeout": ("NEEDS_INPUT", "验收未通过")},
                "ACCEPTANCE_FAIL", "02 验收没有通过", "空文件会崩溃",
            ),
            ({"closeout": ("NEEDS_INPUT", "读不到 02 的报告")}, "CLOSEOUT_NEEDS_INPUT", "03 认为证据还不够", "读不到 02 的报告"),
        )
        for reports, reason, words, summary in cases:
            with self.subTest(reason=reason):
                host = self.host(root=self.new_dir(), project_id=f"project-{reason}", reports=reports)
                response = host.run_round()
                self.assertEqual(response["state"], "TECHNICALLY_FAILED")
                self.assertPrompt(response, words, "立项：<新目标>")
                self.assertIn(summary, [report["summary"] for report in response["stage_reports"]])

    def test_final_decision_shows_what_each_role_concluded(self):
        response = self.host().run_round()
        self.assertEqual(
            [(report["role"], report["status"]) for report in response["stage_reports"]],
            [("01｜任务执行", "COMPLETE"), ("02｜独立验收", "PASS"), ("03｜技术收口", "TECHNICALLY_CLOSED")],
        )

    def test_host_error_reaches_the_user(self):
        host = self.host()
        response = host.follow(host.start(), stop_before="CREATE_EXECUTOR")
        refusal = {"isError": True, "error": "prompt exceeded the maximum context budget"}
        response = host.follow(host.observe(response["next_action"], refusal))
        self.assertEqual(response["state"], "NEEDS_INPUT")
        self.assertPrompt(response, "新建 01 窗口", "不会重发")
        self.assertIn("maximum context budget", response["host_error"])
        self.assertEqual(host.calls["create_thread"], 0)


class FileComparisonTests(HostCase):
    def changes(self, response: dict) -> dict:
        return {
            report["stage"]: {kind: report[kind] for kind in ("added", "modified", "deleted") if report[kind]}
            for report in response["file_changes"]
        }

    def test_each_stage_reports_the_files_that_really_changed(self):
        (self.root / "keep.txt").write_text("same", encoding="utf-8")
        (self.root / "old.txt").write_text("bye", encoding="utf-8")

        def execute(root: Path):
            (root / "src").mkdir()
            (root / "src" / "app.py").write_text("print(1)", encoding="utf-8")
            (root / "old.txt").unlink()

        def accept(root: Path):
            (root / "src" / "app.py").write_text("print(2)", encoding="utf-8")
            (root / "__pycache__").mkdir()
            (root / "__pycache__" / "app.pyc").write_bytes(b"cache")

        host = self.host(effects={"execution": execute, "acceptance": accept})
        response = host.run_round()
        self.assertEqual(
            self.changes(response),
            {
                "execution": {"added": ["src/app.py"], "deleted": ["old.txt"]},
                "acceptance": {"modified": ["src/app.py"]},
                "closeout": {},
            },
        )
        evidence = host.prompts["closeout"].split("SOL_FILE_CHANGES_V1\n", 1)[1].splitlines()[0]
        self.assertEqual(json.loads(evidence), response["file_changes"][:2])
        self.assertNotIn("SOL_FILE_CHANGES_V1", host.prompts["acceptance"])

    def test_claimed_work_without_any_file_change_is_visible(self):
        response = self.host().run_round()
        self.assertEqual(response["state"], "AWAIT_PRODUCT_DECISION")
        self.assertEqual(self.changes(response)["execution"], {})

    def test_comparison_is_read_only_and_skips_git(self):
        (self.root / ".git").mkdir()
        (self.root / ".git" / "HEAD").write_text("ref", encoding="utf-8")
        (self.root / "a.txt").write_text("a", encoding="utf-8")
        before = {path: path.stat().st_mtime_ns for path in self.root.rglob("*")}
        files, complete = driver._tree_files(self.root)
        self.assertEqual((sorted(files), complete), (["a.txt"], True))
        self.assertEqual({path: path.stat().st_mtime_ns for path in self.root.rglob("*")}, before)

    def test_large_files_are_sampled_and_links_are_not_followed(self):
        big = self.root / "big.bin"
        with mock.patch.multiple(driver, MAX_HASHED_BYTES=1000, SAMPLE_BYTES=100):
            big.write_bytes(b"a" * 5000)
            first = driver._tree_files(self.root)[0]["big.bin"]
            big.write_bytes(b"a" * 4999 + b"b")
            self.assertNotEqual(driver._tree_files(self.root)[0]["big.bin"], first)
        outside = self.new_dir()
        (outside / "secret.txt").write_text("x", encoding="utf-8")
        try:
            os.symlink(outside, self.root / "elsewhere", target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"directory symlink unavailable: {exc}")
        self.assertEqual(sorted(driver._tree_files(self.root)[0]), ["big.bin", "elsewhere"])

    def test_a_cut_off_comparison_says_so_instead_of_inventing_changes(self):
        for index in range(6):
            (self.root / f"{index}.txt").write_text(str(index), encoding="utf-8")

        def execute(root: Path):
            (root / "0.txt").write_text("changed", encoding="utf-8")
            (root / "00.txt").write_text("new", encoding="utf-8")

        with mock.patch.object(driver, "MAX_TREE_FILES", 4):
            response = self.host(effects={"execution": execute}).run_round()
        report = response["file_changes"][0]
        self.assertFalse(report["complete"])
        self.assertEqual((report["modified"], report["added"], report["deleted"]), (["0.txt"], [], []))


class RoundTests(HostCase):
    def test_every_ending_allows_another_round_in_the_same_project(self):
        host = self.host()
        endings = ("接受产品", "需要修订", "拒绝产品", "停止")
        kind = "INIT"
        for number, ending in enumerate(endings, start=1):
            # The same objective every time: action tokens must still be distinct.
            response = host.run_round("同一个目标", kind)
            self.assertEqual((response["round"], response["state"]), (number, "AWAIT_PRODUCT_DECISION"))
            response = host.say(ending)
            self.assertEqual(response["next_action"]["kind"], "TERMINAL")
            self.assertPrompt(response, "立项：<新目标>")
            kind = "NEXT_ROUND"
        self.assertEqual(host.calls["create_thread"], 3 * len(endings))
        self.assertEqual(
            [row["final_phase"] for row in self.rows("SELECT final_phase FROM rounds ORDER BY round_no")],
            ["PRODUCT_ACCEPTED", "REVISION_REQUESTED", "PRODUCT_REJECTED"],
        )
        titles = [thread["title"] for thread in host.threads.values()]
        self.assertEqual(titles[1], "01｜任务执行")
        self.assertEqual(titles[4], "01｜任务执行（第 2 轮）")
        archived = self.rows("SELECT row_json FROM archived_rows WHERE round_no=1 AND table_name='stage_results'")
        self.assertEqual(len(archived), 3)
        report = driver.validate_ledger(self.root, project_id="project-fake")
        self.assertTrue(report["valid"], report)
        self.assertEqual((report["round"], report["terminal"]), (4, True))

    def test_failed_round_can_be_followed_by_a_fix(self):
        host = self.host(reports={"acceptance": ("FAIL", "空文件会崩溃"), "closeout": ("NEEDS_INPUT", "未通过")})
        self.assertEqual(host.run_round()["state"], "TECHNICALLY_FAILED")
        host.reports.update({"acceptance": ("PASS", "空文件已处理"), "closeout": ("TECHNICALLY_CLOSED", "一致")})
        response = host.run_round("修复空文件崩溃", "NEXT_ROUND")
        self.assertEqual(response["state"], "AWAIT_PRODUCT_DECISION")
        self.assertEqual(host.say("接受产品")["state"], "PRODUCT_ACCEPTED")

    def test_unfinished_round_is_neither_replaced_nor_restarted(self):
        host = self.host()
        waiting = host.follow(host.start("第一个目标"))
        with self.assertRaisesRegex(driver.RequestRejected, "current_round_not_finished"):
            host.start("第二个目标", "NEXT_ROUND")
        self.assertEqual(host.start("第一个目标", "NEXT_ROUND"), waiting)
        self.assertEqual(self.rows("SELECT * FROM rounds"), [])
        host.say("停止")
        first = host.start("第二个目标", "NEXT_ROUND")
        again = host.start("第二个目标", "NEXT_ROUND")
        self.assertEqual((first["round"], again["round"]), (2, 2))
        self.assertEqual(again["next_action"]["kind"], "HOST_OBSERVE")

    def test_old_role_windows_are_never_reused(self):
        host = self.host()
        host.run_round()
        host.say("接受产品")
        host.controller = "thread-2"
        with self.assertRaisesRegex(driver.RequestRejected, "role_window_cannot_be_controller"):
            host.start("下一个目标", "NEXT_ROUND")
        host.controller = "thread-sol"
        response = host.follow(host.start("下一个目标", "NEXT_ROUND"), stop_before="CREATE_EXECUTOR")
        response = host.observe(response["next_action"], {"threadId": "thread-2", "hostId": "local"})
        self.assertEqual(response["state"], "FAILED_CLOSED")

    def test_next_round_needs_an_existing_ledger_and_the_same_project(self):
        host = self.host()
        with self.assertRaisesRegex(driver.RequestRejected, "ledger:not_found"):
            host.start("目标", "NEXT_ROUND")
        host.run_round()
        host.say("接受产品")
        elsewhere = self.host(root=self.new_dir())
        with self.assertRaisesRegex(driver.RequestRejected, "ledger:identity_mismatch"):
            elsewhere.start("目标", "NEXT_ROUND")

    def test_ledger_written_by_0_3_3_can_go_on(self):
        host = self.host()
        host.run_round()
        host.say("接受产品")
        connection = sqlite3.connect(driver._ledger_path(self.root, "project-fake"))
        connection.executescript("DROP TABLE archived_rows; DROP TABLE rounds; DROP TABLE tree_snapshots;")
        connection.close()
        report = driver.validate_ledger(self.root, project_id="project-fake")
        self.assertEqual((report["valid"], report["round"], report["terminal"]), (True, 1, True))
        response = host.run_round("新目标", "NEXT_ROUND")
        self.assertEqual((response["round"], response["state"]), (2, "AWAIT_PRODUCT_DECISION"))


    def test_round_paused_by_0_3_3_while_01_was_working_goes_on(self):
        host = self.host(minutes={"execution": 30})
        host.follow(host.start())
        host.follow(host.say("去执行"), stop_before="WAIT_RESULT_EXECUTION")
        connection = sqlite3.connect(driver._ledger_path(self.root, "project-fake"))
        connection.execute(
            "UPDATE run SET phase='NEEDS_INPUT', resume_phase='READ_RESULT_execution', "
            "waiting_reason='STAGE_RESULT_INCOMPLETE:execution'"
        )
        connection.execute("UPDATE actions SET status='COMMITTED'")
        connection.commit()
        connection.close()
        self.assertEqual(host.follow(host.say("继续核对"))["state"], "AWAIT_PRODUCT_DECISION")


class StopTests(HostCase):
    def test_stop_is_accepted_everywhere_and_is_not_a_rejection(self):
        for phase in ("READY_FOR_AUTHORIZATION", "WAIT_RESULT_execution", "NEEDS_INPUT", "AWAIT_PRODUCT_DECISION"):
            with self.subTest(phase=phase):
                reports = {"execution": "没有结论"} if phase == "NEEDS_INPUT" else {}
                host = self.host(root=self.new_dir(), project_id=f"project-{phase}", reports=reports)
                response = host.follow(host.start())
                if phase != "READY_FOR_AUTHORIZATION":
                    stop_before = "WAIT_RESULT_EXECUTION" if phase == "WAIT_RESULT_execution" else None
                    response = host.follow(host.say("去执行"), stop_before=stop_before)
                self.assertEqual(response["state"], phase)
                stopped = host.say("停止")
                self.assertEqual(stopped["state"], "RUN_STOPPED")
                self.assertPrompt(stopped, "没有作出产品决定")

    def test_nothing_can_move_a_round_that_has_ended(self):
        host = self.host(minutes={"execution": 5})
        host.follow(host.start())
        pending = host.follow(host.say("去执行"), stop_before="WAIT_RESULT_EXECUTION")["next_action"]
        host.say("停止")
        late = host.observe(pending, host.call(pending["tool"], pending["args"]))
        self.assertEqual(late["state"], "RUN_STOPPED")

        host = self.host(root=self.new_dir(), project_id="project-conflict")
        create = host.follow(host.start(), stop_before="CREATE_EXECUTOR")["next_action"]
        pending = host.observe(create, {})["next_action"]
        receipt = host.call(create["tool"], create["args"])
        self.assertEqual(host.observe(create, receipt)["state"], "FAILED_CLOSED")
        late = host.observe(pending, host.call(pending["tool"], pending["args"]))
        self.assertEqual(late["state"], "FAILED_CLOSED")


if __name__ == "__main__":
    unittest.main()
