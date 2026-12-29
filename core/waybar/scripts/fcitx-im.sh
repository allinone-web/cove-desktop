#!/usr/bin/env bash
set -u

trap 'kill $(jobs -p) 2>/dev/null || true' EXIT INT TERM

last=""

print_im() {
    local im state
    im="$(fcitx5-remote -n 2>/dev/null || true)"
    if [[ "$im" == "pinyin" ]]; then
        state="CN"
    else
        state="EN"
    fi

    if [[ "$state" != "$last" ]]; then
        last="$state"
        if [[ "$state" == "CN" ]]; then
            printf '{"text":"CN","class":"cn","tooltip":"中文拼音"}\n'
        else
            printf '{"text":"EN","class":"en","tooltip":"English"}\n'
        fi
    fi
}

# 等待 fcitx5 就绪（开机并行启动防竞态）
for _ in 1 2 3 4 5; do
    [[ -n "$(fcitx5-remote -n 2>/dev/null || true)" ]] && break
    sleep 0.2
done

print_im

# 零轮询事件驱动：仅在输入法切换触发 NewIcon 信号时更新（闲置 0% CPU / 0 唤醒）
while IFS= read -r line; do
    if [[ "$line" == *"path=/StatusNotifierItem"* ]]; then
        print_im
    fi
done < <(dbus-monitor --session "type='signal',interface='org.kde.StatusNotifierItem',member='NewIcon'" 2>/dev/null)
