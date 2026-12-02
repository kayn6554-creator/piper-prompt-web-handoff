#!/usr/bin/env python3
"""Local operator panel for the existing PiPER ROS 2 measurement controller."""
from __future__ import annotations

import argparse
from collections import deque
import fcntl
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import signal
import subprocess
import sys
import threading
import time


DEPLOYMENT = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("PIPER_MEASUREMENT_ROOT", DEPLOYMENT.parent)).resolve()
TASKS = {
    "water_temperature": ("水温", None, False, "run_ros2_temperature_vla_client.bash"),
    "water_ph": ("pH", "tmp/ph_profiles/ph_meter.json", True, "run_ros2_vla_client.bash"),
    "tds_meter": ("TDS", "tmp/tds_profiles/tds_meter.json", True, "run_ros2_vla_client.bash"),
    "infrared_temperature": ("红外测温枪", None, True, "run_ros2_vla_client.bash"),
}
PROMPT_TOPIC = "/starvla_dual/prompt"
RESET_TOPIC = "/starvla_dual/reset"
OWNER_TOPIC = "/starvla_dual/recovery_state"
DEMO_PROMPTS = {
    "water_temperature": ["测量水温", "抓起温度计", "将探头插入水中", "保持探头稳定", "取出并放回温度计"],
    "water_ph": ["测量液体 pH", "抓起 pH 计", "移动到容器上方", "将探头浸入液体", "保持探头稳定", "取出并放回 pH 计"],
    "tds_meter": ["测量液体 TDS", "抓起 TDS 计", "移动到容器上方", "将探头浸入液体", "保持探头稳定", "取出并放回 TDS 计"],
    "infrared_temperature": ["测量目标表面温度", "抓起红外测温枪", "靠近并瞄准目标", "保持瞄准五秒", "放回测温枪并读数"],
}
REASONS = {
    "fresh_feedback_required": "关节反馈未到达或已过期",
    "recovery_owns_control_or_owner_unknown": "控制权尚未交给 VLA",
    "ownership_changed_before_prompt": "发布前控制权已切换",
    "controller_stopping_before_prompt": "控制器已关闭",
}


class PanelError(Exception):
    pass


class Panel:
    def __init__(self, args):
        self.args = args
        self.tasks = TASKS.copy()
        self.driver_root = args.manage_ph_driver
        if args.left_only_temperature or self.driver_root is not None:
            self.tasks["water_temperature"] = ("水温", None, True, "run_ros2_vla_client.bash")
        self.lock = threading.RLock()
        self.log_lock = threading.Lock()
        self.logs = deque(maxlen=240)
        self.controls = {}
        self.unavailable = {}
        self.task = None
        self.mode = None
        self.session = None
        self.process = None
        self.driver = None
        self.driver_mode = None
        self.reader = None
        self.exit_code = None
        self.token = secrets.token_urlsafe(24)
        self.rclpy = self.executor = self.worker = None
        if not args.demo:
            self.start_ros()

    def log(self, source, message):
        entry = {"time": time.strftime("%H:%M:%S"), "source": source, "message": message}
        with self.log_lock:
            self.logs.append(entry)

    def start_ros(self):
        sys.path.insert(0, str(ROOT))
        import rclpy
        from rclpy.executors import SingleThreadedExecutor
        from rclpy.node import Node
        from deployment.ros2_task_control import TaskControl

        panel = self

        class WebControl(TaskControl):
            manual_arm_keys = False
            last_error = None

            def command_event(self, event, key, **fields):
                if event == "command_published":
                    detail = fields.get("prompt") or fields["action"]
                    panel.log("ROS 2", f"[{self.task} · {key}] 已发布 · {detail}")
                elif event in {"command_rejected", "command_cancelled"}:
                    reason = fields["reason"]
                    self.last_error = REASONS.get(reason, reason)
                    panel.log("ROS 2", f"[{self.task} · {key}] {self.last_error}")

        self.rclpy = rclpy
        rclpy.init(args=[])
        self.executor = SingleThreadedExecutor()
        for task, (_, profile, left_only, _) in self.tasks.items():
            node = Node(f"piper_prompt_web_{task}")
            try:
                control = WebControl(node, task, ROOT / profile if profile else None, left_only=left_only)
            except (OSError, KeyError, ValueError, TypeError) as exc:
                node.destroy_node()
                self.unavailable[task] = f"加载任务失败 · {exc}"
                self.log("控制台", self.unavailable[task])
                continue
            self.controls[task] = control
            self.executor.add_node(node)
        self.worker = threading.Thread(target=self.executor.spin, daemon=True)
        self.worker.start()

    def catalog(self, task):
        if self.args.demo:
            return {str(key): prompt for key, prompt in enumerate(DEMO_PROMPTS[task], 2)}
        if task in self.controls:
            return self.controls[task].tasks
        return {}

    def connection(self, task):
        if self.args.demo:
            return {"owner": True, "feedback": True, "proxy": True, "client": True}
        control = self.controls[task]
        node = control.node
        with control.lock:
            now = time.monotonic()
            return {
                "owner": not control.recovery_owned and node.count_publishers(OWNER_TOPIC) == 1,
                "feedback": all(
                    side in control.feedback and now - control.feedback[side][1] <= 0.5
                    for side in control.active_arms
                ),
                "proxy": node.count_subscribers(RESET_TOPIC) > 0,
                "client": node.count_subscribers(PROMPT_TOPIC) > 0,
            }

    def state(self):
        with self.lock:
            driver = None
            monitored_task = self.task
            if self.driver_root is not None:
                monitored_task = self.task or next(iter(self.controls), None)
                control = self.controls.get(monitored_task)
                driver = {
                    "mode": self.driver_mode if self.driver_running() else None,
                    "can_switch": self.task is None and control is not None
                    and control.node.count_subscribers(PROMPT_TOPIC) == 0,
                }
            return {
                "ph_driver": driver,
                "demo": self.args.demo,
                "task": self.task,
                "mode": self.mode,
                "session": self.session,
                "connection": self.connection(monitored_task) if monitored_task else None,
                "client_exit": self.exit_code,
                "tasks": {
                    task: {"title": title, "left_only": left_only, "prompts": self.catalog(task),
                           "error": self.unavailable.get(task)}
                    for task, (title, _, left_only, _) in self.tasks.items()
                },
                "token": self.token,
                "logs": self.recent_logs(),
            }

    def recent_logs(self):
        with self.log_lock:
            return list(self.logs)

    def driver_running(self):
        return self.driver is not None and self.driver.poll() is None

    def switch_driver(self, mode, confirmed):
        if self.driver_root is None or mode not in ("feedback", "motion"):
            raise PanelError("当前网页未启用左臂驱动切换")
        if mode == "motion" and confirmed is not True:
            raise PanelError("请在现场确认动作模式")
        if self.task is not None:
            raise PanelError("请先结束当前任务会话")
        control = next(iter(self.controls.values()), None)
        if control is None:
            raise PanelError("左臂任务控制器未加载")
        if control.node.count_subscribers(PROMPT_TOPIC):
            raise PanelError("请等待旧 VLA 客户端退出")
        if self.driver_running() and self.driver_mode == mode:
            return

        self.stop_driver()
        if control.node.count_publishers("/left/joint_states_single"):
            raise PanelError("仍发现左臂反馈发布者，请等旧驱动退出后重试")
        for task_control in self.controls.values():
            with task_control.lock:
                task_control.feedback.clear()
        command = [
            "bash", str(self.driver_root / "deployment/start_ros2_arm_feedback.bash"),
            "--left-only",
        ]
        if mode == "motion":
            command.append("--motion")
        self.driver = subprocess.Popen(
            command, cwd=self.driver_root, stdin=subprocess.DEVNULL, start_new_session=True,
        )
        self.driver_mode = mode
        self.log("驱动", f"已请求启动左臂{'动作' if mode == 'motion' else '反馈'}模式，请等待关节反馈")

    def stop_driver(self):
        if self.driver is None:
            return
        self.driver_mode = None
        try:
            os.killpg(self.driver.pid, signal.SIGINT)
        except ProcessLookupError:
            pass
        try:
            self.driver.wait(timeout=4)
        except subprocess.TimeoutExpired as exc:
            raise PanelError("旧驱动仍在退出，请查看网页终端并重试") from exc
        try:
            os.killpg(self.driver.pid, 0)
        except ProcessLookupError:
            self.driver = None
            return
        raise PanelError("旧驱动还有子进程，请查看网页终端并重试")

    def start(self, task, mode):
        if self.task is not None:
            raise PanelError("请先结束当前会话")
        if not isinstance(task, str) or task not in self.tasks or mode not in ("attach", "launch"):
            raise PanelError("请选择有效的任务和启动方式")
        if task in self.unavailable:
            raise PanelError(self.unavailable[task])
        if self.driver_root is not None:
            if not self.driver_running() or self.driver_mode != "motion":
                raise PanelError("请先切换到动作模式")
            if mode != "launch":
                raise PanelError("请由网页启动新的 VLA 客户端")
            checks = self.connection(task)
            if not all(checks.get(key) for key in ("owner", "feedback", "proxy")):
                raise PanelError("等待控制权、左臂反馈和 Reset 订阅就绪")
        if mode == "launch" and not self.args.demo:
            control = self.controls[task]
            if control.node.count_subscribers(PROMPT_TOPIC):
                raise PanelError("已发现 Prompt 订阅者，请先结束旧客户端再启动当前任务")
            _, _, left_only, script = self.tasks[task]
            client_root = self.driver_root or ROOT
            wrapper = client_root / "deployment" / script
            if not wrapper.is_file():
                raise PanelError(f"找不到 VLA 启动脚本 · {wrapper.name}")
            command = ["bash", str(wrapper)]
            if left_only:
                command.append("--left-only")
            if task == "infrared_temperature":
                command.extend(["--task", task])
            command.extend(["--server-host", self.args.server_host, "--server-port", str(self.args.server_port)])
            self.process = subprocess.Popen(
                command, cwd=client_root, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True,
                env={**os.environ, "PYTHONUNBUFFERED": "1"},
            )
        self.task, self.mode, self.exit_code = task, mode, None
        self.session = secrets.token_urlsafe(16)
        self.log("控制台", f"打开 {self.tasks[task][0]} 会话 · {'启动 VLA' if mode == 'launch' else '接入现有 VLA'}")
        if self.process is not None:
            self.reader = threading.Thread(target=self.read_client_log, args=(self.process,), daemon=True)
            self.reader.start()

    def read_client_log(self, process):
        with process.stdout:
            for line in process.stdout:
                self.log("VLA", line.rstrip()[:2500])
        code = process.wait()
        self.log("VLA", f"客户端退出 · {code}")

    def send(self, key):
        if self.task is None:
            raise PanelError("请先打开任务会话")
        if not isinstance(key, str) or key not in {"0", "1", *self.catalog(self.task)}:
            raise PanelError("该按键不属于当前任务")
        if self.driver_root is not None and (not self.driver_running() or self.driver_mode != "motion"):
            raise PanelError("左臂动作驱动未运行")
        if self.args.demo:
            label = {"0": "保持当前位置", "1": "回到 Home"}.get(key) or self.catalog(self.task)[key]
            self.log("演示", f"[{key}] {label}")
            return
        if self.process is not None:
            self.exit_code = self.process.poll()
        checks = self.connection(self.task)
        if not checks["owner"] or not checks["proxy"]:
            raise PanelError("等待执行代理与 VLA 控制权")
        if not checks["feedback"]:
            raise PanelError("等待新鲜的关节反馈")
        if key not in {"0", "1"} and (not checks["client"] or self.exit_code is not None):
            raise PanelError("等待 VLA 客户端订阅 Prompt")
        control = self.controls[self.task]
        control.last_error = None
        if not control.handle_key(key):
            raise PanelError(control.last_error or "现有控制器拒绝该操作")

    def stop(self):
        process = self.process
        if process is not None and process.poll() is None:
            for sig, timeout in ((signal.SIGINT, 3), (signal.SIGTERM, 2), (signal.SIGKILL, 1)):
                try:
                    os.killpg(process.pid, sig)
                except ProcessLookupError:
                    break
                try:
                    process.wait(timeout=timeout)
                    break
                except subprocess.TimeoutExpired:
                    continue
        if self.reader is not None:
            self.reader.join(timeout=1)
        if self.task is not None:
            self.log("控制台", f"结束 {self.tasks[self.task][0]} 会话")
        self.process = self.reader = self.task = self.mode = self.exit_code = self.session = None

    def close(self):
        with self.lock:
            self.stop()
            try:
                self.stop_driver()
            except PanelError as exc:
                print(str(exc), file=sys.stderr, flush=True)
            for control in self.controls.values():
                control.done.set()
            if self.executor is not None:
                self.executor.shutdown(timeout_sec=2)
                self.worker.join(timeout=2)
                for control in self.controls.values():
                    control.node.destroy_node()
                self.rclpy.try_shutdown()


def make_handler(panel):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def reply(self, status, content, mime="application/json; charset=utf-8"):
            payload = content if isinstance(content, bytes) else json.dumps(content, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(payload)

        def check_host(self):
            host, _, local_port = self.headers.get("Host", "").partition(":")
            if host in {"127.0.0.1", "localhost"} and (local_port.isdecimal() or not local_port):
                return True
            self.reply(403, {"error": "请用本机地址或 SSH 端口转发打开控制台"})
            return False

        def do_GET(self):
            if not self.check_host():
                return
            if self.path == "/":
                self.reply(200, (DEPLOYMENT / "piper_prompt_web.html").read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/state":
                with panel.lock:
                    if panel.process is not None:
                        panel.exit_code = panel.process.poll()
                    self.reply(200, panel.state())
            else:
                self.reply(404, {"error": "页面不存在"})

        def do_POST(self):
            if not self.check_host():
                return
            if not secrets.compare_digest(self.headers.get("X-Piper-Token", "").encode(), panel.token.encode()):
                self.reply(403, {"error": "控制台会话失效，请刷新页面"})
                return
            if self.path not in {"/api/start", "/api/send", "/api/stop", "/api/driver"}:
                self.reply(404, {"error": "操作不存在"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= 2048:
                    raise ValueError
                self.connection.settimeout(3)
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise ValueError
            except (ValueError, TimeoutError):
                self.reply(400, {"error": "请求格式错误"})
                return

            with panel.lock:
                try:
                    if self.path == "/api/start":
                        panel.start(body.get("task"), body.get("mode"))
                    elif self.path == "/api/driver":
                        panel.switch_driver(body.get("mode"), body.get("confirmed"))
                    elif panel.session is None or body.get("session") != panel.session:
                        raise PanelError("任务会话已切换，请刷新页面")
                    elif self.path == "/api/send":
                        panel.send(body.get("key"))
                    else:
                        panel.stop()
                except (PanelError, OSError) as exc:
                    panel.log("控制台", str(exc))
                    self.reply(409, {"error": str(exc)})
                    return
            self.reply(200, {"ok": True})

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8780)
    parser.add_argument("--server-host", default="172.16.11.115")
    parser.add_argument("--server-port", type=int, default=5699)
    parser.add_argument("--demo", action="store_true", help="Start the panel without importing ROS or launching processes")
    parser.add_argument(
        "--left-only-temperature", action="store_true",
        help="Use the left-arm controller and VLA client for water temperature",
    )
    parser.add_argument("--manage-ph-driver", type=Path, metavar="ROS_WORKSPACE")
    args = parser.parse_args()
    if args.manage_ph_driver is not None:
        args.manage_ph_driver = args.manage_ph_driver.resolve()
        if args.demo or not (args.manage_ph_driver / "deployment/start_ros2_arm_feedback.bash").is_file():
            parser.error("--manage-ph-driver requires the live measurement-tools workspace")

    if not 1 <= args.port <= 65535 or not 1 <= args.server_port <= 65535:
        parser.error("ports must be between 1 and 65535")

    if args.demo:
        run(args)
        return
    if any(path.is_relative_to(Path("/home/kaiz")) for path in (ROOT, DEPLOYMENT)):
        parser.error("Run the web panel and its working copy outside /home/kaiz")
    state_dir = Path(os.environ.get("PIPER_WEB_STATE_DIR", DEPLOYMENT.parent / ".piper-state"))
    state_dir.mkdir(parents=True, exist_ok=True)
    lock_path = state_dir / "piper_prompt_web.lock"
    with lock_path.open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("a live Piper prompt panel is already running in this checkout")
        run(args)


def run(args):
    panel = Panel(args)
    try:
        with ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(panel)) as server:
            print(f"Piper Prompt Panel · http://127.0.0.1:{args.port}", flush=True)
            signal.signal(signal.SIGTERM, lambda *_: signal.raise_signal(signal.SIGINT))
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass
    finally:
        panel.close()


if __name__ == "__main__":
    main()
