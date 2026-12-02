#!/usr/bin/env bash
set -euo pipefail

if [[ ${1:-} == --backend || ${1:-} == --backend-managed ]]; then
    cd /home/kaiz/ros2_ws/measurement-tools
    backend_pids=()
    stop_backend() {
        local pid
        for pid in "${backend_pids[@]}"; do
            kill -INT -- "-$pid" 2>/dev/null || true
        done
        wait || true
    }
    trap stop_backend EXIT
    trap 'exit 130' INT
    trap 'exit 143' HUP TERM

    start_backend() {
        printf '\n--- %s ---\n' "$1"
        env --default-signal=INT,QUIT setsid bash "$@" </dev/null &
        backend_pids+=("$!")
    }
    if [[ "$1" == --backend ]]; then
        start_backend deployment/start_ros2_arm_feedback.bash --left-only
    fi
    start_backend deployment/start_ros2_cameras.bash --left-only
    start_backend deployment/run_ros2_recovery_proxy.bash --left-only
    start_backend deployment/run_ros2_observation_relay.bash --left-only
    if [[ "$1" == --backend ]]; then
        start_backend deployment/run_ros2_vla_client.bash --left-only \
            --server-host 172.16.11.115 --server-port 5699
    fi

    status=0
    wait -n || status=$?
    printf '\n有底层进程退出（状态 %s），请查看上方日志。\n' "$status"
    exit "$status"
fi

backend_mode=--backend
web_args=()
if [[ $# -eq 1 && "$1" == --web-driver ]]; then
    backend_mode=--backend-managed
    web_args=(--manage-ph-driver /home/kaiz/ros2_ws/measurement-tools)
elif [[ $# -ne 0 ]]; then
    printf '用法: bash %s [--web-driver]\n' "$0" >&2
    exit 2
fi

session=piper
if tmux has-session -t "=$session" 2>/dev/null; then
    if [[ -n ${TMUX:-} ]]; then
        exec tmux switch-client -t "$session"
    fi
    exec tmux attach-session -t "$session"
fi

if [[ -n "$(ss -H -ltn '( sport = :8780 )')" ]]; then
    printf '8780 已被占用。确认并正常停止旧网页后重试。\n' >&2
    exit 1
fi

script_dir="$(cd "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
printf -v web_command 'sudo -H -u kaiz bash -c %q bash %q' '
    set -e
    export PIPER_ROS2_DRIVER_ROOT=/home/kaiz/ros2_ws/measurement-tools
    export PIPER_WEB_STATE_DIR="$HOME/.local/state/piper-prompt-web"
    script_dir=$1
    shift
    exec bash "$script_dir/run_piper_prompt_web.bash" --server-host 172.16.11.115 --server-port 5699 "$@"
' "$script_dir"
if (( ${#web_args[@]} )); then
    printf -v extra_args ' %q' "${web_args[@]}"
    web_command+="$extra_args"
fi
printf -v backend_command 'sudo -H -u kaiz bash %q %q' "$script_dir/run_piper_ph_tmux.bash" "$backend_mode"

left_pane=$(tmux new-session -d -P -F '#{pane_id}' -s "$session")
tmux set-option -w -t "$left_pane" remain-on-exit on
tmux split-window -h -d -t "$left_pane" "$web_command"
tmux respawn-pane -k -t "$left_pane" "$backend_command"
tmux select-pane -t "$left_pane"
if [[ -n ${TMUX:-} ]]; then
    exec tmux switch-client -t "$session"
fi
exec tmux attach-session -t "$session"
