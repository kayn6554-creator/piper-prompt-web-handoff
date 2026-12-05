# Piper 从断电到网页就绪

2026-12-02 在机器人主机 `192.168.1.60` 上复原了 **pH 左臂反馈模式**。操作者确认网页四项均就绪。复原记录覆盖软件链路，电控柜上电顺序、真机 Prompt 执行和读数还需现场验收。

## 1. 登录和准备

由现场人员按工位规程上电，确认左臂、CAN、头部和左腕相机的连接，并确认硬件急停位置。工作区需具备现场操作条件。反馈模式用于先测通软件链路。

在 Windows PowerShell 登录机器人主机。

```powershell
ssh ubuntu@192.168.1.60
```

在主机确认已部署网页代码和工作副本。首次部署或更新按[登录与文件传输](ACCESS_AND_TRANSFER.md)操作。

```bash
cd /home/panhe/piper-prompt-web
ls deployment/run_piper_ph_tmux.bash \
   measurement-tools/deployment/ros2_task_control.py \
   measurement-tools/tmp/ph_profiles/ph_meter.json
sudo -H -u kaiz bash -c 'id -un; cd /home/kaiz/ros2_ws/measurement-tools && pwd'
ss -ltnp '( sport = :8780 or sport = :8765 )'
tmux ls
```

sudo 询问 `[sudo] password for ubuntu:` 时输入 `ubuntu` 的密码。预期输出用户 `kaiz` 和原项目目录。若已有进程，先确认所属会话和工位状态。空闲时从原终端按 Ctrl+C 正常结束需替换的进程，再启动对应服务。

| 路径或端口 | 现场用途 |
| --- | --- |
| `/home/kaiz/ros2_ws/measurement-tools` | 原现场 ROS 2 工程，按三份任务手册启动底层 |
| `/home/panhe/piper-prompt-web` | 网页发布目录，包含可读的 `measurement-tools/` 工作副本 |
| `127.0.0.1:8765` | 观测中继 |
| `127.0.0.1:8780` | Prompt 网页，浏览器通过 SSH 隧道访问 |
| `172.16.11.115:5699` | 既有 VLA 推理地址，权重以服务端实际启动记录为准 |
| `8766`、`8770` | 完整验表流程的 recovery executor 与 Verifier 页面，基本 Prompt 链路可省略 |

## 2. 在 tmux 启动 pH 现场链路

在主机的 `ubuntu` 登录终端运行：

```bash
cd /home/panhe/piper-prompt-web &&
bash deployment/run_piper_ph_tmux.bash
```

新会话叫 `piper`。左侧运行 `kaiz` 的五个底层进程，右侧也以 `kaiz` 启动网页。两个分屏可能分别提示 sudo 密码。按 `Ctrl+b`、松开后按 `o` 切换分屏。

左侧按 pH 手册复用以下入口。它们已经由脚本启动。手工排查时可分别在 `kaiz` 的独立终端运行对应一条，每个终端先进入原项目目录。

```bash
cd /home/kaiz/ros2_ws/measurement-tools
# 以下是五个独立的前台进程
bash deployment/start_ros2_arm_feedback.bash --left-only
bash deployment/start_ros2_cameras.bash --left-only
bash deployment/run_ros2_recovery_proxy.bash --left-only
bash deployment/run_ros2_observation_relay.bash --left-only
bash deployment/run_ros2_vla_client.bash --left-only \
  --server-host 172.16.11.115 --server-port 5699
```

左臂启动命令省略 `--motion`，按手册选择 feedback-only。`--dry-run` 只显示启动计划。相机模式使用头部和左腕。VLA 日志可能打印 `VLA gripper: task=water_temperature`，这是共享客户端打印的夹爪配置项，网页 pH 会话通过 `water_ph` 选择实际 Prompt。

右侧脚本采用现场验证过的运行方式：以 `kaiz` 进入原项目、加载 `source_ros2_drivers.bash`，用网页工作副本加载任务控制器和 profile。新版入口可直接从网页发布目录运行，运行状态默认写进 `kaiz` 自己的目录。需要单独启动网页时，在主机另开窗口：

```bash
sudo -H -u kaiz bash -c '
  export PIPER_ROS2_DRIVER_ROOT=/home/kaiz/ros2_ws/measurement-tools
  export PIPER_WEB_STATE_DIR="$HOME/.local/state/piper-prompt-web"
  cd /home/panhe/piper-prompt-web || exit 1
  exec bash deployment/run_piper_prompt_web.bash --server-host 172.16.11.115 --server-port 5699
'
```

右侧看到 `Piper Prompt Panel · http://127.0.0.1:8780` 后，在 Windows 另开一个 PowerShell。以下终端保持开着：

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 8780:127.0.0.1:8780 ubuntu@192.168.1.60
```

浏览器打开 <http://127.0.0.1:8780>，选择 **pH → 接入现有 VLA 客户端 → 打开会话**。确认以下四项：

| 页面 | 就绪条件 |
| --- | --- |
| 控制权 **VLA** | 网页收到 `owner=vla`，该话题只有一个发布者 |
| 关节反馈 **就绪** | 左臂收到可用关节反馈，最近一条在 0.5 秒以内 |
| Reset 订阅 **就绪** | 网页发现执行代理的 Reset 订阅 |
| Prompt 订阅 **就绪** | 网页发现 Prompt 订阅，客户端应与当前现场模式匹配 |

## 3. 用现场读数排查等待

在机器人主机另外打开一个诊断终端。用 `kaiz` 加载跟现场一致的驱动环境后检查。

```bash
sudo -H -u kaiz bash -c '
  cd /home/kaiz/ros2_ws/measurement-tools || exit 1
  source deployment/source_ros2_drivers.bash || exit 1
  printf "ROS_DOMAIN_ID=%s\n" "${ROS_DOMAIN_ID:-未设置}"
  ros2 topic info /starvla_dual/recovery_state
  timeout 5 ros2 topic echo --once --full-length /starvla_dual/recovery_state
  ros2 topic info /left/joint_states_single
  timeout -s INT 8 ros2 topic hz /left/joint_states_single
  ros2 topic info /starvla_dual/prompt
'
```

现场预期是域 `60`、owner `vla`、单个左臂反馈发布者、约 200 Hz、至少一个 Prompt 订阅者。初次发现话题可能短暂提示尚未发布，以随后的连续采样为准。若反馈发布者为 0，先查看驱动窗口的第一条错误。Prompt 订阅为 0 时，查看 VLA 是否持续运行。若代理有多个发布者，先确认各进程来源。

网页仍等待时，从主机直连后端读取会话和四项状态。该命令不打印会话令牌：

```bash
curl --noproxy '*' -fsS http://127.0.0.1:8780/api/state | python3 -c '
import json, sys
s = json.load(sys.stdin)
for key in ("demo", "task", "mode", "connection", "client_exit"):
    print(key, s.get(key))
'
```

- pH 值为 `water_ph attach`。若服务器返回 `water_temperature`，核对旧会话和 SSH 隧道所指实例。当次切到 pH 后两项仍等待，说明任务切换只修正了反馈检测所针对的手臂。
- 两边 `ROS_DOMAIN_ID=60` 并且 QoS 兼容时，也要检查是否真实收到消息。当次 `ubuntu` 能发现 ROS 端点，但两条 echo 都超时。相同诊断在 `kaiz` 下能收到状态和关节位置。将网页放进 `kaiz` 的驱动环境后四项都就绪。底层进程可以保留。
- 网页出现 `a live Piper prompt panel is already running` 时，使用 `ss -ltnp '( sport = :8780 )'` 和 `ps -eo user,pid,args | grep '[p]iper_prompt_web.py'` 查原进程。让操作者在旧窗口正常结束服务，等锁自动释放。保留锁文件。使用 `curl --noproxy '*'` 可以绕开系统代理对回环地址的干扰。
- `Pane is dead` 指当前分屏已退出。查看左右分屏各自的状态和日志。

```bash
tmux list-panes -t piper -F '#{pane_id} x=#{pane_left} dead=#{pane_dead}'
tmux capture-pane -p -S -80 -t piper:0.0
tmux capture-pane -p -S -80 -t piper:0.1
```

## 4. 重启和收尾

Ctrl+b、松开后按 d 会退出显示，服务继续运行。回到窗口用 `tmux attach -t piper`。如快捷键被终端当成普通字符，可从另一个 SSH 窗口按明确分屏 ID 操作。

只重启一侧时，从 `tmux list-panes` 取该侧的 `%数字`。在机械臂空闲、操作者确认停止服务后，向该分屏发送 Ctrl+C，确认 `pane_dead=1` 再运行 `tmux respawn-pane -t %数字`。已有会话重复运行启动脚本只会接回原会话。要加载更新后的会话布局，先让两个分屏各自退出，再清理空的 tmux 会话并重建。浏览器隧道可保留。

若需验收实体执行，由现场人员确认动作模式和工作区，先发送一条已审核的子步骤，再核对网页发布、VLA 接收、代理执行和实物结果。页面四项就绪对应软件链路，feedback-only 下只做反馈和状态检查。仪表读数使用现场读表或单独的 Verifier 流程。

## 5. 水温和 TDS

水温手册的测量 Prompt 由左臂执行，旧温度控制器的 Hold/Home 和反馈检查覆盖双臂。现场说明水温也使用单臂模型。pH 和旧水温手册指向同一地址 `172.16.11.115:5699`，pH 手册第 16 节给出 Piper-left 权重目录，推理服务当前加载的确切权重还需从服务端日志核对。

新版网页增加 `--left-only-temperature`。在上面 **单独启动网页** 的命令末尾加该参数，配合同一左臂底层链路。选择 **水温 → 接入现有 VLA 客户端**，页面应显示「左臂模式」。按钮仍使用水温 Prompt，Hold/Home 和反馈按左臂处理。网页自行启动客户端时会选择通用左臂入口。该选项已做本地验证，真机水温运行需单独验收。省略参数时，继续按旧测温手册走双臂。

TDS 与 pH 共用左臂启动方式，使用 `measurement-tools/tmp/tds_profiles/tds_meter.json`。TDS 端到端动作需要单独验收。

## 上游现场手册

[水温手册](https://chatgpt.com/library?file_id=libfile_68e15c913f8881919d9f397491b5e128&account_id=personal) · [pH 手册](https://chatgpt.com/library?file_id=libfile_a254ea95ed508191833143cd6b58440c&account_id=personal) · [TDS 手册](https://chatgpt.com/library?file_id=libfile_407383fddd54819180b6e6d52668c01c&account_id=personal)

## 6. 从网页切换 pH 左臂动作模式

新版网页可以为水温、pH、TDS 和红外测温枪启动和切换同一台左臂驱动。旧 tmux 启动方式由左侧管理驱动和 VLA。迁移前先结束网页会话，在机械臂空闲时用 Ctrl+C 分别结束旧会话的左右两侧，确认都已退出，再清理这个空会话：

```bash
tmux list-panes -t piper -F '#{pane_id} x=#{pane_left} dead=#{pane_dead}'
# 确认两个 pane 都显示 dead=1 后执行
tmux kill-session -t piper
```

把本分支更新后的 Python、HTML、两个启动脚本部署到同一个网页目录。Windows 的 SSH 隧道可留着。在主机执行：

```bash
cd /home/panhe/piper-prompt-web
bash deployment/run_piper_ph_tmux.bash --web-driver
```

新会话左侧运行相机、执行代理和中继；网页运行在右侧。刷新网页后可以进行第一次试验：

1. 先点 **反馈模式**，确认控制权为 VLA、关节反馈和 Reset 订阅就绪。此时还没有任务客户端。
2. 确认现场工作区清空并能接触物理急停，再点 **动作模式** 并确认。网页按 pH 手册，以 `--left-only --motion` 重启自己管理的驱动。若提示仍发现旧反馈发布者，等其退出后再点一次。保持右侧终端可见，用它查看驱动日志。
3. 等控制权、关节反馈和 Reset 都就绪，点 **打开会话**。网页从 `kaiz` 原项目目录启动新的左臂 VLA 客户端；Prompt 订阅就绪后，首测选一条经现场核准的子步骤。记录网页发布、VLA 日志、执行代理和实际动作。
4. 返回反馈前，等当前动作结束，结束网页会话，然后点 **反馈模式**。网页切换前要求任务会话已结束、旧客户端不再订阅 Prompt。遇到非预期运动按现场硬件急停流程处置。

本次已验证的是软件行为。网页管理的驱动启停和 pH 实体动作需要现场首次验收。

### 在同一页面依次操作四项任务

用 `--web-driver` 启动后，任务下拉框按水温、pH、TDS、红外测温枪排列，四项都用左臂。完成当前任务，结束会话，再选下一项并打开会话。网页关闭当前任务的 VLA 客户端，再按新任务启动客户端。左臂驱动、相机、代理和中继继续运行。每次等待 Prompt 订阅就绪后，由现场人员手动发送该项 Prompt。

红外测温枪使用现有控制器的 `infrared_temperature` Prompt，客户端带 `--task infrared_temperature --left-only`，按钮 `2` 请求整段，`3–6` 按手册发送子步骤。确认当前 VLA 服务支持红外任务。网页负责发 Prompt，目标框、校准和读数仍使用[测温枪手册](https://chatgpt.com/library?file_id=libfile_534b0cddf200819195edadc4bfd2cb52&account_id=personal)的单独流程。测温枪真实动作和读数需要现场验收。

### 保持与现场急停

网页按钮「请求保持当前位置」调用现有 Hold。网页获得焦点且按钮可用时，键盘 `0` 和小键盘 `0` 调用同一个请求。按住重复触发、组合键以及在输入框或下拉框输入时不会发送。控制器需要 VLA 持有控制权、新鲜关节反馈和 Reset 订阅端。它用最近的关节位置向 `/starvla_dual/reset` 发布保持请求，网页「已发布」只确认发布调用，后续停住和保持须从代理日志和实体动作确认。再发送任务 Prompt 时，控制器会先解除 Reset。若有紧急情况，按现场流程操作物理急停。
