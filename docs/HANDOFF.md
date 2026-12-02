# 交接状态与阻塞项

记录日期 2026-12-02。用户要求暂缓真机排查，保留当前现场状态。本交接保留新版网页包的四个源码文件和原说明，新增 README 与交接手册。

## 当前证据

| 环节 | 做过的事 | 可以确认的结论 |
| --- | --- | --- |
| 登录 | 从本机连接 `ubuntu@192.168.1.60`，在 `/home/panhe/piper-prompt-web/measurement-tools` 操作 | `ubuntu` 是已验证入口，工作副本已存在 |
| 权限 | `ubuntu` 直接检查 `/home/kaiz/ros2_ws/measurement-drivers` 下三个依赖路径均报缺失或不可读 | 用 `sudo -n -u kaiz` 只读导出已有成功先例，直接 `kaiz` 登录、通用 sudo 权限仍未验证 |
| 左 CAN | `--left-only` 产出 `Left: can_left, USB serial 002E002D5547570120303135` | USB 到 CAN 映射已识别。打印下一条 Driver command 没有证明节点或反馈已启动 |
| 临时依赖 | 以 `kaiz` 身份导出驱动根下的 `python/`，解到 `/home/panhe/piper-prompt-web/driver-deps.mlNKZA` | `python/can` 和 `python/pyAgxArm` 可读，`find_spec` 两者都解析到这里。运行时 import 和 CAN 通信仍待验证 |
| 两次失败 | `driver-deps.mlNKZA` 报缺少 `realsense_ros2_ws/install-kaiz/local_setup.bash`。换到固定名 `driver-deps` 后报缺 `python/` | 两次都在环境脚本内退出，尚未看到任何左臂反馈 |
| ROS 包 | 手动依次加载项目 ROS 环境、Humble 和 `ubuntu` 的 Piper setup | `ros2 pkg prefix --share piper` 返回 `/home/ubuntu/workspace/wzh_workspace/piper_ros2_ws/install/piper/share/piper` |
| RealSense | 以 `kaiz` 身份查原驱动根，找到 RealSense 的 setup 和 `wzh_realsense/package.xml` | 这份安装存在，尚未确认 `ubuntu` 可用的完整安装前缀及相机出流 |
| Piper launch | `left_piper.launch.py` 把已安装单臂 launch 放在 `left` 命名空间。所解析到的原 launch 只构造 `piper_mit_ctrl_single_node_v2`，并使用 `piper_description` URDF | 相机耦合来自共用环境加载。所查 `ubuntu` 版原 launch 的 `DEFAULTS` 有 `auto_enable`，缺少 `feedback_only`、`arm_type` 和 `fw_version`。它只把 `DEFAULTS` 里的条目转成节点参数 |
| 网页 | 早前主机日志已报告本机 `8780` 监听。当前交接包可单独运行离线演示 | 正式链路的浏览器发送、代理执行和实物结果都待验 |

上游默认反馈入口准备传 `auto_enable:=false feedback_only:=true`。参数出现在打印的命令里，仍需确认进入了节点，并被节点实现用于控制模式。另有 `--status` 调用查询 `feedback_onl`，需比对节点真实声明后再决定如何修。尚未核查完 `kaiz` 版 Piper 驱动、尚未修改 launch 或脚本、尚未验证电机不使能及持续反馈。

## 下一步只读核查

从 `ubuntu` 登录后执行。它只定位文件并打印参数相关行。若 `sudo -n` 拒绝，由管理员按[只读导出](ACCESS_AND_TRANSFER.md#只带出一个脚本供审阅)提供相同内容。节点入口可能是 Python console script，找到入口后沿其 import 定位安装包内实际实现。若是二进制，向维护者要同版本源码或可追溯的构建信息。

```bash
piper_ubuntu_ws=/home/ubuntu/workspace/wzh_workspace/piper_ros2_ws/install
piper_kaiz_ws=/home/kaiz/ros2_ws/measurement-drivers/piper_ros2_ws/install-kaiz

inspect_piper='
  root=$1
  printf "\n--- %s ---\n" "$root"
  if [ ! -d "$root" ]; then
    printf "安装目录不存在或不可访问\n"
    exit 0
  fi
  find -L "$root" -type f \( \
    -name "start_single_piper_mit_control_v2.launch.py" -o \
    -name "piper_mit_ctrl_single_node_v2*" -o \
    -name "entry_points.txt" \) -print0 |
  while IFS= read -r -d "" file; do
    if [ "${file##*/}" = entry_points.txt ] &&
       ! grep -q "piper_mit_ctrl_single_node_v2" "$file"; then
      continue
    fi
    printf "\n%s\n" "$file"
    grep -InE -o "feedback_only|feedback_onl|auto_enable|fw_version|arm_type|piper_mit_ctrl_single_node_v2" "$file" |
      awk -F: "!seen[\$2]++"
    grep -InE "declare_parameter.*(feedback_onl|auto_enable)|^[[:space:]]*(if|elif).*feedback_onl|piper_mit_ctrl_single_node_v2[[:space:]]*=|^[[:space:]]*from .* import |load_entry_point" "$file" |
      head -n 30
  done
'

bash -c "$inspect_piper" _ "$piper_ubuntu_ws"
sudo -n -u kaiz bash -c "$inspect_piper" _ "$piper_kaiz_ws"
```

发给接手者时要同时带上 ① launch 实际转发的参数 ② 节点第一次连接 CAN 后如何使用这些参数 ③ 当前 setup 的安装前缀和实际 `ros2 pkg prefix --share piper` 结果。若发现匹配 `feedback_only` 的候选版本，先在获授权的环境核查完整 prefix 和共享库，再只在工作副本适配。若候选都不匹配，保留现场状态，由维护者提供已验证的同版本构建或审查节点和 launch 的修复。不能因为 `auto_enable=false` 就跳过这一步。

## 真机待办与交付证据

| 优先级 | 待处理 | 算完成的证据 |
| --- | --- | --- |
| 1 | 确定 Piper 版本和反馈模式，确认 RealSense 能否只从臂入口解耦 | 记录有效参数、驱动 provenance、单一节点和持续反馈，确认现场无非预期动作 |
| 2 | 复用或重建相机安装并处理设备权限 | 以 `ubuntu` 解析包，头/腕指定设备出流，同工位挂载和标定已核实 |
| 3 | 启动 relay、执行代理，核对 ROS 域、端口和 owner | 日志与话题同时证明新鲜观测、唯一 owner、reset 订阅匹配 |
| 4 | 核定推理端与任务 | 实测 pH 模型，分别确认 TDS 的任务和模型、双臂水温物理条件 |
| 5 | 用正式网页跑出一个受控步骤并冷启动复验 | 从断电按手册再走一次，同步保存前后端状态、各进程日志和现场动作结果 |
| 6 | 填实现场缺失的站点专有信息 | 由负责人确认上电/断电规程、急停位置、授权方式以及能否重建现场依赖 |

## 网页常见等待状态

| 现象 | 先核对 |
| --- | --- |
| 本机开不了网页 | 主机上网页进程及实际端口、本机隧道是否在运行、URL 是否为本机回环地址 |
| 页面显示「离线演示」 | 启动命令是否带 `--demo`。演示页状态使用本地模拟值 |
| 任务显示 profile 加载错误 | `tmp/ph_profiles/ph_meter.json` 或 `tmp/tds_profiles/tds_meter.json` 是否对当前账号可读、内容是否符合上游 schema |
| 控制权等待 | 正确 ROS 域中 `recovery_state` 是否有且仅有一个发布者，状态里的 owner 是否为 `vla` |
| 反馈等待 | `joint_states_single` 是否实时发布，消息是否符合上游控制器要求。网页按每只参与臂的最近反馈是否在 0.5 秒内判断 |
| 执行代理等待 | `/starvla_dual/reset` 是否存在匹配订阅 |
| VLA 客户端等待/退出 | Prompt 订阅、正确客户端的 stdout、ROS 域、服务地址和端口 |
| 接入后显示就绪但不动作 | 接入仅检查话题和反馈状态。核对模型、任务、客户端真实读到的观测与代理日志 |
| 有其他人正在测量 | 停在现状调查，使用原进程的所有者和启动终端协调，避免重复驱动或操作同一工位 |
