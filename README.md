# Piper 测量网页控制台

一个给现场演示人员用的轻量网页。打开浏览器，选择水温、pH、TDS 或红外测温枪，查看现有任务 Prompt，按整段或逐步发送，也可以请求 Hold 和 Home。网页复用现场的 ROS 2 控制器和 VLA Client，负责显示连接状态、提交操作和汇集日志。实验室已有的机械臂、相机、执行代理和推理服务继续各自运行。当前网页没有接入仪表读数、相机画面或自动报告。

## 第一次打开

Ubuntu、WSL 或 macOS 的 Bash 终端，进入本目录后运行：

```bash
bash deployment/run_piper_prompt_web.bash --demo
```

打开 <http://127.0.0.1:8780>。选择任务，点击「打开会话」，再点击数字 Prompt 按钮。看到「离线演示」表示操作只会写示例日志。这一步在机械臂断电时也可以完成。若端口被占用，加 `--port 18780`，浏览器也改用相同端口。

## 从这里接手

| 目的 | 文档 |
| --- | --- |
| 从机械臂断电恢复，直到可以从网页操作 | [冷启动与操作手册](docs/COLD_START.md) |
| 了解 SSH、SCP、账号权限、复制和版本更新 | [登录与文件传输](docs/ACCESS_AND_TRANSFER.md) |
| 了解这次实际到了哪一步，下次从哪里接着做 | [交接状态与阻塞项](docs/HANDOFF.md) |
| 给下一位工程师或 AI 直接开工 | [接手任务和验收记录](docs/TAKEOVER_CHECK.md) |

2026-12-02，pH 左臂 feedback-only 现场复原到 **控制权 VLA、关节反馈就绪、Reset 订阅就绪、Prompt 订阅就绪**。在现有工位，按[操作手册](docs/COLD_START.md)登录后运行 `bash deployment/run_piper_ph_tmux.bash`。四项就绪确认了软件链路，实体 Prompt 执行和测量读数待验收。

## 任务与按钮

| 任务 | 现场控制链路 | 网页的 VLA 启动入口 | 按钮 |
| --- | --- | --- | --- |
| 水温 | 支持左臂，默认沿用旧双臂入口 | 左臂用 `--left-only-temperature`，旧入口用 `run_ros2_temperature_vla_client.bash` | 2 整段，3–6 子步骤 |
| pH | 左臂 | `run_ros2_vla_client.bash --left-only` | 2 整段，3–7 子步骤 |
| TDS | 左臂 | `run_ros2_vla_client.bash --left-only` | 2 整段，3–7 子步骤 |
| 红外测温枪 | 左臂 | `run_ros2_vla_client.bash --task infrared_temperature --left-only` | 2 整段，3–6 子步骤 |

`0` 是 Hold 请求，`1` 是 Home 请求。页面获得焦点时，直接按键盘 `0` 也可以请求保持。初次真机演示建议按现场已验收的子步骤逐个发送。「已发布」表示控制器已向 ROS 2 发布，不等于机械臂完成动作或仪表读数正确。TDS 和 pH 虽然复用左臂客户端入口，模型和仪表任务仍需分别实测。

## 目录

- `deployment/piper_prompt_web.html`  前端、连接状态、按钮和日志。
- `deployment/piper_prompt_web.py`  本机 HTTP 服务，正式模式加载现有 `TaskControl`，支持接入或启动 VLA Client。
- `deployment/run_piper_ph_tmux.bash`  现场 pH 反馈模式的一键启动。
- `deployment/run_piper_prompt_web.bash`  网页入口，正式模式先加载现场 ROS 2 环境。
- `deployment/copy_piper_project.py`  从可读的上游目录创建单独的工作副本。
- `docs/`  面向操作者和接手者的手册。
- `deployment/PIPER_PROMPT_WEB.md`  原网页包说明，保留作为版本记录，现场部署以新版手册为准。

## 放到 GitHub

解压后把 `piper-prompt-web/` **里面**的文件上传到一个私有仓库的根目录。仓库首页应直接看到本 README、`deployment/` 和 `docs/`。本包保留现场内网地址、路径和账号名，公开前需审查这些配置。现场生成的 `measurement-tools/`、`driver-deps*`、运行日志、模型、视频、密钥和 profile 留在获授权的环境中。本包不含完整上游项目或现场运行环境。
