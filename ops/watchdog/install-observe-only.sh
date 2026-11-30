#!/usr/bin/env bash
# Explicitly install the observe-only watchdog, never enable fallback dispatch.
set -euo pipefail
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)"
service=baios-watchdog.service
timer=baios-watchdog.timer
unit_dir=/etc/systemd/system
runtime_dir=/opt/baios-watchdog
usage() { printf 'Usage: bash %s --check | --install\n' "$0"; }
case "${1:-}" in
  --check|--install) ;;
  *) usage; exit 2 ;;
esac
[[ $# -eq 1 ]] || { usage; exit 2; }
for cmd in systemctl install getent python3 cmp useradd; do
  command -v "$cmd" >/dev/null || { echo "Missing command: $cmd" >&2; exit 1; }
done
for file in "$root/orchestrator/scheduler_watchdog.py" "$root/ops/watchdog/$service" "$root/ops/watchdog/$timer"; do
  [[ -f "$file" ]] || { echo "Missing source file" >&2; exit 1; }
done
# Refuse an existing nonstandard configuration or override instead of silently
# modifying an installation that might already have credentials or dispatch.
for unit in "$service" "$timer"; do
  [[ ! -L "$unit_dir/$unit" && ! -e "$unit_dir/$unit.d" && ! -e "/run/systemd/system/$unit.d" ]] ||
    { echo "Existing override: $unit; review manually" >&2; exit 1; }
  if [[ -e "$unit_dir/$unit" ]]; then
    cmp -s "$root/ops/watchdog/$unit" "$unit_dir/$unit" ||
      { echo "Existing different unit: $unit; review manually" >&2; exit 1; }
  fi
done
if [[ "$1" == --check ]]; then
  echo "Local prerequisite checks passed; no files or services changed."
  exit 0
fi
[[ "$(id -u)" == 0 ]] || { echo "Installation requires root" >&2; exit 1; }
[[ -d /run/systemd/system ]] || { echo "systemd is not running" >&2; exit 1; }
# Install only the reviewed no-dispatch systemd unit. Never read, write, or
# source a credential file. Do not follow existing symlink destinations.
[[ ! -L "$runtime_dir" && ! -L "$runtime_dir/scheduler_watchdog.py" ]] ||
  { echo "Unexpected runtime symlink" >&2; exit 1; }
if ! getent passwd baios-watchdog >/dev/null; then
  useradd --system --no-create-home --shell /usr/sbin/nologin baios-watchdog
fi
install -d -m 0755 -o root -g root "$runtime_dir"
install -m 0644 -o root -g root "$root/orchestrator/scheduler_watchdog.py" "$runtime_dir/scheduler_watchdog.py"
install -m 0644 -o root -g root "$root/ops/watchdog/$service" "$unit_dir/$service"
install -m 0644 -o root -g root "$root/ops/watchdog/$timer" "$unit_dir/$timer"
systemctl daemon-reload
# Assert that the effective configuration contains exactly the intended command
# and no environment file/drop-in before scheduling the read-only monitor.
[[ -z "$(systemctl show "$service" --property=DropInPaths --value)" ]] ||
  { echo "Unexpected service override; timer not enabled" >&2; exit 1; }
[[ -z "$(systemctl show "$service" --property=EnvironmentFiles --value)" ]] ||
  { echo "Unexpected environment file; timer not enabled" >&2; exit 1; }
systemctl enable --now "$timer"
systemctl is-enabled "$timer"
systemctl is-active "$timer"
echo "Observe-only timer enabled. Inspect: journalctl -u $service"
