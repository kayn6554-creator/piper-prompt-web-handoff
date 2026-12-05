# 登录、账号和文件传输

## 先分清三台终端和三种权限

| 标记 | 在哪里操作 | 用途 |
| --- | --- | --- |
| 本机 | Windows PowerShell、macOS 或 Linux 终端 | SSH、上传下载、启动隧道。浏览器也在这里。 |
| Piper 主机 | SSH 进入 `ubuntu@192.168.1.60` 后 | 读取现场配置，在 `/home/panhe/piper-prompt-web` 运行网页和工作副本。 |
| 现场管理员 | 持有已授权的 `kaiz` 权限或能导出所需文件的同事 | 协助只读导出和确认硬件环境。推理机的授权也由现场确认。 |

已验证的 SSH 入口是 `ubuntu@192.168.1.60`。该账号可维护 `/home/panhe/piper-prompt-web`，直接进入原项目时报权限错误。用交互式 `sudo -H -u kaiz bash` 可进入原项目并运行现场脚本。本次通过同一方式让网页以 `kaiz` 加载原工程驱动环境。

发布文件和工作副本留在 `/home/panhe/piper-prompt-web`，需对 `kaiz` 可读，父目录需可遍历。原工程用于按上游手册运行设备。按[操作手册](COLD_START.md)运行。

## 1. 从本机登录

处在能访问机器人内网的网络上。在本机终端执行：

```bash
ssh ubuntu@192.168.1.60
```

按已有授权方式进行登录。第一次见到主机指纹或已有指纹发生变化时，和管理员核对。登录后运行：

```bash
id -un
hostname
ls -ld /home/panhe /home/kaiz/ros2_ws/measurement-tools
test -w /home/panhe && printf '可在 /home/panhe 写入\n'
test -r /home/kaiz/ros2_ws/measurement-tools/deployment/ros2_task_control.py \
  && printf '当前账号可读取原版 TaskControl\n'
```

预期用户名是 `ubuntu`。如果 `/home/panhe` 不可写，由管理员提供可写目录或授权，随后同步修改下文路径。

## 2. 上传并解压

GitHub 下载的 ZIP 可以先在本机解压，保留其版本目录。新安装可以把该目录下的 `deployment/`、`docs/` 和 `README.md` 放进部署根目录。已有部署时，更新仓库跟踪的文件，保留主机上的 `measurement-tools/`、profile 和运行目录。

已有部署且拿到本版仓库后，可在 Windows PowerShell 从该版本目录更新本次改动的文件：

```powershell
scp .\README.md ubuntu@192.168.1.60:/home/panhe/piper-prompt-web/
scp .\deployment\run_piper_ph_tmux.bash .\deployment\run_piper_prompt_web.bash .\deployment\piper_prompt_web.py .\deployment\piper_prompt_web.html .\deployment\PIPER_PROMPT_WEB.md ubuntu@192.168.1.60:/home/panhe/piper-prompt-web/deployment/
scp .\docs\COLD_START.md .\docs\HANDOFF.md .\docs\TAKEOVER_CHECK.md .\docs\ACCESS_AND_TRANSFER.md ubuntu@192.168.1.60:/home/panhe/piper-prompt-web/docs/
```

下面的解压命令适用于旧交接 ZIP，文件名和顶层目录与 GitHub ZIP 可能不同。

在本机 PowerShell 打开 ZIP 所在目录，然后执行：

```powershell
Get-Item .\piper-prompt-web-handoff.zip
Get-FileHash .\piper-prompt-web-handoff.zip -Algorithm SHA256
scp .\piper-prompt-web-handoff.zip ubuntu@192.168.1.60:/tmp/piper-prompt-web-handoff.zip
```

在 macOS/Linux 本机终端，同一条上传命令写成：

```bash
scp ./piper-prompt-web-handoff.zip ubuntu@192.168.1.60:/tmp/piper-prompt-web-handoff.zip
```

在 **Piper 主机的 SSH 终端**执行：

```bash
sha256sum /tmp/piper-prompt-web-handoff.zip
unzip -t /tmp/piper-prompt-web-handoff.zip
unzip -n /tmp/piper-prompt-web-handoff.zip -d /home/panhe
cd /home/panhe/piper-prompt-web || exit 1
ls -l README.md deployment/run_piper_prompt_web.bash docs/COLD_START.md
```

ZIP 自带顶层 `piper-prompt-web/` 目录。用 `-n` 保留同名旧文件。已有安装可以用下列命令对比网页源码与包内源码，避免把旧代码当成新包验证：

```bash
cd /home/panhe/piper-prompt-web || exit 1
for file in deployment/{copy_piper_project.py,piper_prompt_web.py,piper_prompt_web.html,run_piper_prompt_web.bash}; do
  if cmp -s "$file" <(unzip -p /tmp/piper-prompt-web-handoff.zip "piper-prompt-web/$file"); then
    printf '一致  %s\n' "$file"
  else
    printf '需核对  %s\n' "$file"
  fi
done
```

如果需要保留旧版并完整试用新包，另建目录解压：

```bash
unzip_root="$(mktemp -d /home/panhe/piper-handoff.XXXXXX)" || exit 1
unzip /tmp/piper-prompt-web-handoff.zip -d "$unzip_root"
cd "$unzip_root/piper-prompt-web" || exit 1
bash deployment/run_piper_prompt_web.bash --demo --port 18780
```

## 3. 复用或建立 measurement-tools 工作副本

在 `/home/panhe/piper-prompt-web` 下先检查：

```bash
cd /home/panhe/piper-prompt-web || exit 1
ls -ld measurement-tools
ls -l measurement-tools/deployment/ros2_task_control.py \
      measurement-tools/tmp/ph_profiles/ph_meter.json \
      measurement-tools/tmp/tds_profiles/tds_meter.json
```

项目首次部署且原目录对当前账号可读时，从网页根目录运行：

```bash
python3 deployment/copy_piper_project.py
```

原目录不可全量读取时，使用已在 `/home/panhe` 的现有副本，或让维护者审查后导出干净的项目目录。用下面的形式从**已可读的导出目录**初始化，路径替换成实际位置。复制工具要求工作副本尚未存在，会检查控制器和环境脚本，并单独复制 pH/TDS profile。

```bash
read -r -p '输入可读的 measurement-tools 导出目录绝对路径: ' piper_source
python3 deployment/copy_piper_project.py --source "$piper_source"
```

### 只带出一个脚本供审阅

先选择与任务明确相关的文件。下面以当前最需要审查的文件为例，用已验证的 tar 形式将文件读到 `ubuntu` 可处理的目录。归档只包含列出的三个文件，不会收录仓库、数据和凭据。

```bash
(
  set -euo pipefail
  evidence="$(mktemp -d /home/panhe/piper-script-export.XXXXXX)"
  sudo -n -u kaiz tar -C /home/kaiz/ros2_ws/measurement-tools -cf - \
    deployment/source_ros2_drivers.bash \
    deployment/start_ros2_arm_feedback.bash \
    deployment/left_piper.launch.py > "$evidence/arm-launch-sources.tar"
  tar -tf "$evidence/arm-launch-sources.tar"
  printf 'SCP 路径: %s\n' "$evidence/arm-launch-sources.tar"
)
```

若 sudo 拒绝，停止在权限检查，由管理员执行只读导出。在 **本机 PowerShell** 粘贴输出里的完整路径后下载；审阅后也可通过同一 `ubuntu` 账号上传经授权的文件或补丁到 `/tmp`，再在工作副本中应用。

```powershell
$remotePath = Read-Host "粘贴上一步的 SCP 路径"
scp "ubuntu@192.168.1.60:${remotePath}" .
# 上传示例。待上传文件放在当前 PowerShell 目录。
scp .\arm-launch-sources.tar ubuntu@192.168.1.60:/tmp/arm-launch-sources.tar
```

RealSense 和 Piper 的 `local_setup.bash` 都只是安装环境入口。迁移时由管理员检查包目录、软链接、绝对前缀和 ABI，再决定复用现场安装或正式重建。先保留已有 `driver-deps.mlNKZA` 这次的实测副本。

## 4. 打开网页隧道

另开一个 **本机终端**，保持该窗口开着：

```bash
ssh -N -o ExitOnForwardFailure=yes -L 8780:127.0.0.1:8780 ubuntu@192.168.1.60
```

在**本机浏览器**打开 <http://127.0.0.1:8780>。命令静默等待是正常的。若只有本机的 8780 被占用：

```bash
ssh -N -o ExitOnForwardFailure=yes -L 18780:127.0.0.1:8780 ubuntu@192.168.1.60
```

此时浏览器打开 <http://127.0.0.1:18780>。若主机端口也改了，最后一个端口要等于主机网页命令的 `--port`。实机控制台保持监听主机的 `127.0.0.1`，用 SSH 隧道访问。
