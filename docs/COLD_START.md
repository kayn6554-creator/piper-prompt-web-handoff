# Piper 冷启动与网页操作手册

起点是机械臂断电，网页、驱动、相机、代理和客户端都可能没启动。终点是现场人员在浏览器选定一个任务，经过逐层检查，在真机上确认网页发出的第一条受控操作，并记录完整结果。每次重启都从确认现有进程开始。**当前交接版在第 4 节的左臂反馈前置检查处暂停。第 5–10 节记录原项目命令和恢复后的操作顺序，尚未在此次 `ubuntu` 环境完成联调。**

## 1. 断电时完成软件准备

1. 在本机用 `ssh ubuntu@192.168.1.60` 登录，按[登录与文件传输](ACCESS_AND_TRANSFER.md)上传、解压、确认工作副本和相机位置。
2. 先打开离线演示页，确认三项任务能选、按钮和日志可见。到正式联调前退出演示进程，避免把演示状态误看成真机状态。

**主机网页终端：**

```bash
cd /home/panhe/piper-prompt-web || exit 1
bash deployment/run_piper_prompt_web.bash --demo
```

**本机另一个终端：**

```bash
ssh -N -o ExitOnForwardFailure=yes -L 8780:127.0.0.1:8780 ubuntu@192.168.1.60
```

打开 <http://127.0.0.1:8780>，看到「离线演示」。完成后回到主机网页终端按 Ctrl+C。隧道可继续留着。

## 2. 现场上电前的准备

请现场负责人确认机械臂型号、两臂/左臂配置、实验台电气规程及现场急停方式。确认荷载、夹具和仪表固定，工作区内没有人员，左臂、工装、线缆、相机和 CAN 设备连接符合工位标记。液体容器和电气设备按现场操作规程摆放。电控柜开关、使能和掉电后的设备恢复顺序需要现场负责人提供，项目没有记录该工位的接线和急停细节。然后由现场人员按批准的流程上电。涉及真机动作时，请有人在现场能看清工作区并掌握物理急停。参阅 [AgileX PiPER 快速入门安全章节](https://cdn.robotshop.com/rbm/815d1a40-62cd-43a6-8dad-e05323e8953a/8/8c19397c-f1ab-4891-97e7-50fc64a8ef24/ac127c74_piper-quick-start-user-manual-en%281%29.pdf#page=2)。

不要因连接失败反复执行可能重新配置 CAN 或使能电机的启动命令。网页的 Hold、Home 和结束会话各自是应用层操作，现场急停走硬件流程。

## 3. 检查现场、选任务和开终端

建议先接手 **左臂 pH 链路**，因为终端已用 `--left-only` 识别到左 CAN 适配器，右适配器在这个流程中被忽略。TDS 共用左臂管线但模型任务待验，双臂水温需要单独确认右臂及右腕相机。整次操作只运行一种模式。切换模式时清理上一组客户端、代理和对应的底层节点。

为驱动、相机、relay、代理、网页和只读诊断各开一个主机终端，使用独立 VLA Client 时再开一个。长时间运行的命令保持前台，在各窗口记录日志和退出状态。每个新的主机终端先执行：

```bash
ssh ubuntu@192.168.1.60
```

登录后的 **驱动、相机、relay、代理、客户端、诊断终端**统一进入：

```bash
cd /home/panhe/piper-prompt-web/measurement-tools || exit 1
```

**网页终端**进入：

```bash
cd /home/panhe/piper-prompt-web || exit 1
```

只读诊断终端：

```bash
source deployment/source_ros2_environment.bash
source /opt/ros/humble/setup.bash
printf 'user=%s domain=%s localhost_only=%s\n' \
  "$(id -un)" "${ROS_DOMAIN_ID:-unset}" "${ROS_LOCALHOST_ONLY:-unset}"
lsusb
ip -brief link
ss -ltnp | grep -E ':(8765|8766|8767|8770|8780)([[:space:]]|$)' || true
ros2 node list
ros2 topic list -t
```

上游环境手册记录项目 ROS domain 为 `60`。以本机脚本实际打印为准，网页、代理、VLA 和诊断须在同域，继承的 DDS 配置也应相容。已有同名节点或设备占用时，先确定启动终端、所属账号和任务，再复用或由对应操作者正常结束。端口可能被原有的仪表展示、数据页面或其他任务使用，按进程身份核对。参考 [ROS 2 Humble 环境配置](https://repo.test.ros2.org/en/humble/Tutorials/Beginner-CLI-Tools/Configuring-ROS2-Environment.html)。

| 地址或话题 | 用途 |
| --- | --- |
| 主机 `127.0.0.1:8780` | 本项目网页，通过 SSH 隧道访问 |
| `172.16.11.115:5699` | 既有 VLA 推理端，网页默认值。模型与连接可用性需现场确认 |
| `127.0.0.1:8765` | 默认观测 relay |
| `8767` | 上游左臂 relay 的备用端口。使用前确认占用和观测消费者的配置 |
| `8766`、`8770` | 原验表流程的 recovery executor 和 verifier 显示端口。简单 Prompt 网页没有启动它们 |
| `/left/joint_states_single`、`/right/joint_states_single` | 左右臂反馈 |
| `/starvla_dual/recovery_state`、`/starvla_dual/reset`、`/starvla_dual/prompt` | 所有者状态、控制请求、VLA Prompt |

## 4. 先验证只读驱动，再决定是否切换到可动作

**当前停在本节。** 这次已找到 CAN 接口 `can_left`，并证明 Python 模块路径与 `ubuntu` 的 Piper ROS 安装包可解析。驱动还未起来，尚未收到关节反馈。上游脚本共用环境还强制加载 RealSense；这次实际解析到的单臂 Piper launch 未将 `feedback_only` 转给节点。

1. 执行 [交接状态中的只读核查](HANDOFF.md#下一步只读核查)，比对候选 Piper 安装包的 launch 与节点，找到确实声明、传参并执行反馈模式的组合。顺手核对 `--status` 里的 `feedback_onl` 与节点参数实际名称。记录选中的 `PIPER_ROS2_SETUP` 和所需的 Python/ROS 前缀。
2. 把确认为臂启动可用的环境接到 **`panhe` 副本**。可保留一个经检查的完整环境，或仅对臂入口实现可选跳过 RealSense。相机入口仍需可用的 RealSense 包。这个适配没有在本次交接中修改。
3. 确认没有占用同一 CAN 的旧节点，并确认模式后，才在驱动终端运行下面的**上游参考命令**。当前只适合用 `--dry-run` 查看计划，真实启动仍要等前两步完成。

```bash
bash deployment/start_ros2_arm_feedback.bash --left-only --dry-run
```

等前两步做完且现场可以验证后，使用同一终端已经确认的 `MEASUREMENT_DRIVER_ROOT` 和必要的 `PIPER_ROS2_SETUP`，先启动默认反馈模式：

```bash
bash deployment/start_ros2_arm_feedback.bash --left-only
```

只读诊断终端检查：

```bash
ros2 node list
ros2 param list /left/piper_mit_ctrl_single_node_v2
ros2 param get /left/piper_mit_ctrl_single_node_v2 auto_enable
ros2 topic info -v /left/joint_states_single
timeout 8 ros2 topic hz /left/joint_states_single
```

验收需记录实际节点名、实际反馈参数和值、持续的新鲜消息和现场观察。超时仅表示这次窗口内未观测到可用反馈。区分没有节点、没有发布者、QoS/ROS 域不匹配和有节点却无数据。双臂水温按同样的方法查左、右两侧。

**现场验收反馈模式通过后**，由现场负责人确认动作区及许可，停止原反馈进程，确认旧节点已退出，再按任务用原项目命令切换模式。左臂与双臂的命令分别如下，选其中一个：

```bash
# pH / TDS：左臂
bash deployment/start_ros2_arm_feedback.bash --left-only --motion
```

```bash
# 水温：双臂
bash deployment/start_ros2_arm_feedback.bash --motion
```

这一步会启用对应机械臂。上游水温手册还有针对特定版本的 CAN 配置流程，只有在现场负责人确认该预配置与当前设备对应时才采用。不要把不同驱动版本或双/单臂命令混在一起。

## 5. 启动相机

先解决并验证 RealSense 安装前缀。同一目录中的 `local_setup.bash` 只是入口，只有 `ros2 pkg prefix wzh_realsense`、包依赖及实际相机流都通过，才算可用。确认所用安装前缀能被 `ubuntu` 读取。

相机终端运行对应命令：

```bash
# pH / TDS：头部和左腕
bash deployment/start_ros2_cameras.bash --left-only
```

```bash
# 水温：头部、左腕和右腕
bash deployment/start_ros2_cameras.bash
```

诊断终端：

```bash
ros2 topic list -t | grep -E '/cam_(head|left|right)/'
timeout 10 ros2 topic hz /cam_head/color/image_raw
timeout 10 ros2 topic hz /cam_left/color/image_raw
# 双臂水温时再检查右腕
timeout 10 ros2 topic hz /cam_right/color/image_raw
```

如任务用深度，也检查头部和左腕的 `aligned_depth_to_color/image_raw`。上游水温手册记录的是头部 `244622070516`、左腕 `317622071651`、右腕 `332322072869`，这是 RealSense 设备序列号，用于核对既有配置。设备 busy 时先用 `fuser -v /dev/video*` 与进程清单定位占用。

## 6. 启动观测 relay

Relay 终端按任务执行：

```bash
# pH / TDS
bash deployment/run_ros2_observation_relay.bash --left-only
```

```bash
# 水温
bash deployment/start_ros2_observations.bash
```

左臂默认端口冲突时，上游提供：

```bash
bash deployment/run_ros2_observation_relay.bash --left-only --port 8767
```

`ss -ltnp` 可核对实际端口。也要查看 relay 是否获得新鲜相机/关节观测及标定加载是否成功。更换端口时，读取实际 wrapper 和消费者参数，确认读取这个 socket 的组件同步修改。旧手册明确要求 verifier 随之修改，网页当前没有 relay 端口设置。不要因为开了端口就判定观测内容正确。

## 7. 启动 ROS 2 执行代理

执行代理终端：

```bash
# pH / TDS
bash deployment/run_ros2_recovery_proxy.bash --left-only
```

```bash
# 水温
bash deployment/run_ros2_recovery_proxy.bash
```

诊断终端：

```bash
ros2 topic info -v /starvla_dual/recovery_state
timeout 8 ros2 topic echo --once /starvla_dual/recovery_state
ros2 topic info -v /starvla_dual/reset
ros2 topic info -v /left/joint_states
```

期望控制权发布者恰好一个，状态消息中的 owner 在可以接收 VLA 请求时为 `vla`，reset 有匹配的订阅者，左臂命令有对应驱动订阅者。双臂还查 `/right/joint_states`。这里启动的是 ROS 代理。自动 verifier 与 HTTP recovery executor 属于上游完整验表流程，基本网页 Prompt 管线没有代替它们。

## 8. 启动正式网页和 VLA

网页终端：

```bash
cd /home/panhe/piper-prompt-web || exit 1
bash deployment/run_piper_prompt_web.bash --server-host 172.16.11.115 --server-port 5699
```

通过 [SSH 隧道](ACCESS_AND_TRANSFER.md#4-打开网页隧道)打开网页。若网页使用的是新的独立部署目录，用 `PIPER_MEASUREMENT_ROOT=/home/panhe/piper-prompt-web/measurement-tools` 指向已验证副本。正式网页继承它启动时的环境。若 wrapper 需要经验证过的驱动根或 Python 环境，给网页终端同样配置，再启动。

VLA 只选一种方式：

| 方式 | 操作 |
| --- | --- |
| 网页启动 | 选任务，选「启动 VLA 客户端」，点击「打开会话」。网页启动客户端并读它的日志。 |
| 接入已启动的客户端 | 确认一个正确任务/模式的客户端已运行，选「接入现有 VLA 客户端」，点击「打开会话」。客户端日志留在原终端。 |

手动启动 VLA 的对应命令如下。用于第二种方式，或用于隔离网页和推理端的故障：

```bash
# pH；TDS 使用同一入口是本网页的映射，TDS 组合需独立验证
bash deployment/run_ros2_vla_client.bash --left-only \
  --server-host 172.16.11.115 --server-port 5699
```

```bash
# 水温
bash deployment/run_ros2_temperature_vla_client.bash \
  --server-host 172.16.11.115 --server-port 5699
```

可在主机运行 `ros2 topic info -v /starvla_dual/prompt` 核对订阅方。网页检查的是订阅者存在，接入方式无法自动识别客户端任务、模型权重或推理服务健康。需结合进程命令和客户端日志核对。上游温度、pH、TDS 的键盘控制脚本可用于对照 Prompt 和动作约定；现场用网页发送时，收起同任务的旧手动控制入口，避免两端人员同时发指令。

## 9. 第一次网页操作和验收

1. 在目标任务会话中确认控制权是 VLA、反馈与执行代理就绪、Prompt 订阅就绪、没有客户端退出码。双臂模式必须两边都有新鲜反馈。
2. 请现场操作者确认任务姿态、仪器和容器位置。Home 会移动机械臂，首次动作应按现场负责人批准的顺序，不能把 Home 当复位网页的操作。
3. 用鼠标点已审核的第一条子步骤，例如 pH 的 `3`。从网页「已发布」、客户端是否接收/是否出错、执行代理是否接受、实际动作是否完成依次核对。等现场确认完成再点下一步。按钮 `2` 是整段任务请求。
4. 测量结果和显示值由现场人员读表或使用独立 verifier 验证。特别记录左臂 pH 和 TDS 的模型版本、成功或失败步骤。网页只显示请求和日志。
5. 真机复原验收要从完整的断电状态按本手册再走一遍，记录 [验收表](TAKEOVER_CHECK.md)。一次手动接入成功只证明该次链路有效。

## 10. 正常收尾和异常处理

正常结束时由现场操作者观察动作，按上游控制语义请求 Hold，确认实物状态后结束网页会话。网页只管理它自己启动的 VLA 进程，接入型会话仍需去原终端收尾。停止进程前确认现场已处于允许停机的状态，再按管理者要求结束 VLA、relay、相机、代理和驱动，最后由现场人员执行该工位的断电流程。不要在未知机械姿态时把关闭 SSH、结束网页或杀进程当作停机步骤。

出现异常运动或有即时危险时，直接按现场硬件急停流程处置。出现「已发布」但机械臂无预期动作时，先看 VLA 与代理日志、控制权和反馈；避免连续重发同一动作。出现端口冲突、模块找不到或 profile 缺失时，查 [交接状态](HANDOFF.md) 和 [权限说明](ACCESS_AND_TRANSFER.md)。

## 上游现场资料

本手册根据三份原现场手册整理，`ubuntu` 版本的差异见交接记录。[水温手册](https://chatgpt.com/library?file_id=libfile_3cf22cbfbdbc8191a905da5a8336ff30&account_id=personal) · [pH 手册](https://chatgpt.com/library?file_id=libfile_dae0023424388191b6bf2841a5c8ca46&account_id=personal) · [TDS 手册](https://chatgpt.com/library?file_id=libfile_24908111f9d48191a652d6bb252d0162&account_id=personal)
