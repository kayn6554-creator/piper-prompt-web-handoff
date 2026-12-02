# 现场复原记录

## 2026-12-02 已验证

| 环节 | 现场操作与结果 |
| --- | --- |
| 登录 | Windows 用 `ssh ubuntu@192.168.1.60` 成功。直接 `cd /home/kaiz/ros2_ws/measurement-tools` 报权限错误。`sudo -n -H -u kaiz bash` 提示需要密码，采用交互式 `sudo -H -u kaiz bash` 后进入原项目。 |
| 启动 | 在原项目按 pH 手册启动相机、执行代理和中继，确认中继监听 `127.0.0.1:8765`。手动启动通用客户端并带 `--left-only` 后，Prompt 订阅变为就绪。 |
| 左臂 | 早期 `/left/joint_states_single` 发布者为 0。以 `kaiz` 运行左臂 feedback-only 启动脚本后，驱动识别 `can_left`，ROS 有 1 个反馈发布者，频率约 200 Hz。 |
| 控制权 | 在 `kaiz` 环境读到唯一的代理发布者和 `owner=vla`。状态里夹爪命令缓存为空，网页检查 owner 使用的是 `owner` 字段。 |
| 网页重启 | 旧网页仍在运行，tmux 新网页报运行锁占用。SSH 回环诊断也遇到代理返回的 HTTP 500，改为直接访问 `127.0.0.1:8780`。 |
| 会话 | 一次后台查询返回旧水温会话。明确核对 `/api/state` 为 `water_ph attach` 后，owner 和 feedback 仍是 false。 |
| 收发对比 | 网页订阅 QoS 与发布端兼容。两边都是 ROS 域 60。`ubuntu` 可看到端点，但读不到控制权和关节样本。`kaiz` 加载原工程驱动环境后收到 owner 和七个有限的关节值，夹爪反馈为 0.0021 m。 |
| 同环境恢复 | 左侧底层保持运行；右侧用 `kaiz` 加载原驱动环境，从可读工作副本启动网页。当天的临时方案把 Python 和 HTML 拷入 `kaiz` 的临时可写目录。新版 launcher 支持独立的运行状态目录，可以保留网页代码在原发布目录。 |
| 成功结果 | 操作者在正式 pH 页面确认 **控制权 VLA、关节反馈就绪、Reset 订阅就绪、Prompt 订阅就绪**。 |

日志证明了账号和启动环境组合的差异。具体 DDS 配置差异尚未定位。仓库新增的整套 tmux 脚本将同一做法固化，仍需在下次现场冷启动复验。此前 `ubuntu` 副本的依赖复制、Piper/RealSense 安装前缀排查属于迁移历史；本次使用 `kaiz` 原环境恢复。

## 接下来可直接做的事

- 现存会话先按[操作手册](COLD_START.md)做只读检查。保留已运行进程和网页会话，除非操作者明确需要重启。
- 若要验收 pH 实体执行，由现场人员按工位规程确认并启用动作模式，审核首条 Prompt，再记录客户端、代理和实物结果。网页四项就绪无需依赖 Verifier。
- 单臂水温现场先核对服务端实际 checkpoint，选择 `--left-only-temperature` 并验证左臂状态；TDS 按任务独立验收。
- 新主机迁移仍需能访问现场 ROS 工程、驱动安装、profile、硬件和模型服务。路径权限和数据传输见[登录与文件传输](ACCESS_AND_TRANSFER.md)。

早期尝试迁移到 `ubuntu` 工作副本的驱动和依赖证据保留在[原交接版本](https://github.com/kayn6554-creator/piper-prompt-web-handoff/blob/e62f442121799ad59d51db5c7e867bcf8eb9099f/docs/HANDOFF.md)。
