# Piper 测量控制台

现场操作以[复原手册](../docs/COLD_START.md)为准。pH 网页使用 `kaiz` 驱动环境，水温单臂通过 `--left-only-temperature` 选择。

Piper 轻量网页控制台，支持接触式水温、pH 和 TDS。网页从独立的 `measurement-tools` 副本加载 `TaskControl`、任务 profile 和 VLA 启动脚本。

## 安装并打开

用你已能登录 Piper 主机的账号操作。检查该账号能否在 `/home/panhe` 写入，以及能否读取原项目。

```bash
id -un
ls -ld /home/panhe /home/kaiz/ros2_ws/measurement-tools
test -w /home/panhe && test -r /home/kaiz/ros2_ws/measurement-tools/deployment/ros2_task_control.py && echo '目录权限检查通过'
mkdir -p /home/panhe/piper-prompt-web
```

通过你自己的 SSH 账号将压缩包上传到 `/home/panhe/piper-prompt-web/`。在主机终端解压、复制并启动。

```bash
cd /home/panhe/piper-prompt-web
unzip -o piper-prompt-web.zip
python3 deployment/copy_piper_project.py
bash deployment/run_piper_prompt_web.bash
```

复制脚本读取 `/home/kaiz/ros2_ws/measurement-tools` 并在网页目录下生成独立的 `measurement-tools/` 副本。它跳过 Git 元数据、虚拟环境、常见密钥文件和实验输出，并从原 `tmp` 单独复制两份测量 profile。已有副本可直接运行，也可用 `PIPER_MEASUREMENT_ROOT=/你的副本路径` 指向另一份现有副本。网页锁和 ROS 日志配置位于 `.piper-state/`。

如果当前账号读不到原项目，请由有读取权限的同事导出项目副本到你有权访问的位置，或授权你的账号读取。如果 `/home/panhe` 尚未建立或不可写，请让管理员创建并授权这个目录。主机已安装的 ROS 2 Humble 和项目环境所引用的共享驱动仍需对运行账号可读。

如果浏览器在另一台电脑，在那台电脑开一个终端并保持连接。

```bash
ssh -N -L 8780:127.0.0.1:8780 你的主机用户名@192.168.1.60
```

打开 [http://127.0.0.1:8780](http://127.0.0.1:8780)。若浏览器所在电脑的 8780 已被占用，将转发命令的第一个 8780 改为一个空闲端口，并用对应端口打开网页。若主机端口也有冲突，可在启动脚本后添加 `--port`，SSH 转发的最后一个端口需相应修改。

## 开始任务

1. 沿用项目既有命令启动所选任务需要的机械臂驱动、相机和执行代理。观测 relay 按对应任务原有流程启动。pH 和 TDS 用左臂链路。水温按实际工位选择单臂选项或旧双臂链路。
2. 选择测量任务。如果同一模式的 VLA 客户端已启动，选「接入现有 VLA 客户端」。否则选「启动 VLA 客户端」。网页启动的客户端日志会出现在右侧。接入已有进程时，客户端日志仍在它的启动终端。
3. 等待控制权、关节反馈和订阅状态就绪。键 `2` 请求整段任务，键 `3` 起逐步发送实际 Prompt。每步发出后观察机械臂，再选择下一步。日志中的「已发布」只确认 ROS 2 发布调用。
4. 键 `0` 走现有 Hold 路径，键 `1` 请求当前模式的 Home。「结束会话」会关闭该会话和由它启动的客户端。若要保持当前位置，先发 `0` 并观察机械臂状态。

只有在现场人员确认动作区和设备状态后，才发送实体设备指令。会话按钮用于管理网页和客户端。现场的物理急停仍由操作人员掌握。

| 任务 | 现有 Prompt 来源 | 网页启动 VLA 时使用 |
| --- | --- | --- |
| 水温 | `TaskControl` 水温指令，键 `2–6` | `run_ros2_temperature_vla_client.bash` |
| pH | `recording_tasks` 的 pH 指令，键 `2–7` | `run_ros2_vla_client.bash --left-only` |
| TDS | `recording_tasks` 的 TDS 指令，键 `2–7` | `run_ros2_vla_client.bash --left-only` |

pH 和 TDS 的 profile 分别使用 `tmp/ph_profiles/ph_meter.json` 和 `tmp/tds_profiles/tds_meter.json`。缺少 profile 时，对应会话会显示加载错误。推理端默认 `172.16.11.115:5699`，可以用 `--server-host` 和 `--server-port` 覆盖。TDS 复用通用左臂客户端，主机上的实际组合需在联调时确认。

## 离线试用

```bash
bash deployment/run_piper_prompt_web.bash --demo
```

演示模式使用本地示例日志和指令标签，无需 ROS 2。正式模式会直接从现有控制器读取 Prompt。网页后端和静态界面无需额外安装 Web 框架。
