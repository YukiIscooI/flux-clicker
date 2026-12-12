#!/usr/bin/env bash
# Gives your user access to /dev/uinput and /dev/input so Flux works on Wayland.
set -euo pipefail

echo 'KERNEL=="uinput", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"' \
    | sudo tee /etc/udev/rules.d/99-flux-uinput.rules >/dev/null
echo uinput | sudo tee /etc/modules-load.d/flux-uinput.conf >/dev/null
sudo modprobe uinput
sudo usermod -aG input "$USER"
sudo udevadm control --reload-rules
sudo udevadm trigger

echo "All set. Log out and back in, then start Flux."
