#!/usr/bin/env bash
set -eo pipefail

launch_args=("$@")
set --
web_dir="$(cd "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
web_root="$(dirname -- "$web_dir")"
export PYTHONDONTWRITEBYTECODE=1
load_ros=true
for arg in "${launch_args[@]}"; do
    case "$arg" in
        --demo|--help|-h) load_ros=false ;;
    esac
done
if "$load_ros"; then
    project_root="${PIPER_MEASUREMENT_ROOT:-$web_root/measurement-tools}"
    if [[ ! -f "$project_root/deployment/ros2_task_control.py" || ! -r "$project_root/deployment/source_ros2_environment.bash" ]]; then
        printf 'Cannot find a measurement-tools copy under %s. Run deployment/copy_piper_project.py first.\n' "$project_root" >&2
        exit 1
    fi
    project_root="$(cd "$project_root" && pwd -P)"
    case "$project_root/" in
        /home/kaiz/*)
            printf 'Choose a working copy outside /home/kaiz.\n' >&2
            exit 1 ;;
    esac
    cd "$project_root"
    export PIPER_MEASUREMENT_ROOT="$project_root"
    export ROS_LOG_DIR="$web_root/.piper-state/ros-log"
    source deployment/source_ros2_environment.bash
    source /opt/ros/humble/setup.bash
fi
exec "${CONTROL_PYTHON:-/usr/bin/python3}" -u "$web_dir/piper_prompt_web.py" "${launch_args[@]}"
