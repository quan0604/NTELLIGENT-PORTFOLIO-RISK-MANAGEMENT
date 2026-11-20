#!/bin/sh
# Chờ mọi dịch vụ của một project Compose đạt trạng thái sẵn sàng và in thời gian đã chờ.
#
#   sh wait-healthy.sh                 # project lấy từ COMPOSE_PROJECT_NAME, mặc định iprm-demo
#   sh wait-healthy.sh iprm-demo-b     # chỉ rõ project
#
# Quy tắc: dịch vụ có healthcheck phải "healthy"; dịch vụ không có healthcheck phải đang chạy; dịch vụ
# một lần (migrate) phải thoát mã 0. Quá thời gian thì in trạng thái còn thiếu và thoát mã 1.
# Thời gian chờ tối đa đặt bằng WAIT_HEALTHY_TIMEOUT_SECONDS (mặc định 300).
set -eu

project="${1:-${COMPOSE_PROJECT_NAME:-iprm-demo}}"
timeout="${WAIT_HEALTHY_TIMEOUT_SECONDS:-300}"

case "$project" in
    ""|*[!a-z0-9_-]*)
        echo "Tên project không hợp lệ: '$project' (chỉ chữ thường, số, dấu - và _)." >&2
        exit 2
        ;;
esac

start=$(date +%s)
while :; do
    ids=$(docker ps -a --filter "label=com.docker.compose.project=$project" --format '{{.ID}}')
    ready=1
    count=0
    pending=""
    if [ -n "$ids" ]; then
        rows=$(printf '%s\n' "$ids" | xargs -r docker inspect --format \
            '{{.Name}}|{{index .Config.Labels "com.docker.compose.service"}}|{{.State.Status}}|{{if .State.Health}}{{.State.Health.Status}}{{else}}-{{end}}|{{.State.ExitCode}}')
        for row in $rows; do
            count=$((count + 1))
            name=${row%%|*}
            rest=${row#*|}
            service=${rest%%|*}
            rest=${rest#*|}
            status=${rest%%|*}
            rest=${rest#*|}
            health=${rest%%|*}
            exitcode=${rest##*|}
            if [ "$service" = "migrate" ]; then
                if [ "$status" != "exited" ] || [ "$exitcode" != "0" ]; then
                    ready=0
                    pending="$pending $name:${status}/${health}(mã $exitcode)"
                fi
            elif [ "$status" = "running" ]; then
                if [ "$health" != "-" ] && [ "$health" != "healthy" ]; then
                    ready=0
                    pending="$pending $name:${status}/${health}"
                fi
            else
                ready=0
                pending="$pending $name:${status}"
            fi
        done
    fi

    if [ "$count" -gt 0 ] && [ "$ready" -eq 1 ]; then
        elapsed=$(( $(date +%s) - start ))
        echo "Mọi dịch vụ của project $project đã sẵn sàng sau ${elapsed} giây."
        exit 0
    fi

    if [ $(( $(date +%s) - start )) -ge "$timeout" ]; then
        echo "Quá hạn ${timeout} giây: project $project chưa sẵn sàng. Còn:$pending" >&2
        docker ps -a --filter "label=com.docker.compose.project=$project" \
            --format 'table {{.Names}}\t{{.Status}}' >&2 || true
        exit 1
    fi
    sleep 1
done
