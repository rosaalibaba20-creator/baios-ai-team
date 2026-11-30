# Independent scheduler watchdog

GitHub native cron is best effort. Use an existing always-on Linux host, not a second GitHub cron, for an independent 15-minute watchdog. No new service purchase is required if a suitable host already exists. Do not treat this source tree or the included units as an installed scheduler.

## Observe-only installation

Copy the reviewed script to /opt/baios-watchdog/scheduler_watchdog.py, create the service account and install the included systemd units. The service runs without a token by default against the two public repositories. Inspect journalctl -u baios-watchdog.service and alert if native_stale is true, observation is unknown, or native_conclusion is failure. Store timestamps in UTC. The timer is not the native GitHub acceptance test.

## Optional continuity fallback (after acceptance-policy approval)

The service is read-only by default. For actual failover, supply BAIOS_WATCHDOG_TOKEN in a root-controlled 0600 environment file using a fine-grained token limited to the two repositories, Actions write only, and add --dispatch to ExecStart. Never commit a credential. The script checks for a 45-minute native gap, active runs, recent triggers and a durable cooldown before invoking workflow_dispatch. Do not enable this during a native-schedule-only acceptance window. Fallback requests may consume existing API credit and are not schedule events. A missed native event remains a failure of native acceptance even if the fallback succeeds.

## Acceptance

Record both native schedules separately for 24 hours on reviewed deployed revisions. Require successful operational cycles, no gap exceeding 45 minutes, durable task progression, exact-head PR CI, four successful role invocations and provider-side usage reconciliation. Exclude reruns, push, pull_request and workflow_dispatch. Report unknown evidence as unknown. A host outage, API outage or lack of eligible work must not be silently counted as demonstrated development.

Run the read-only native audit with explicit start/end UTC timestamps (exactly
24 hours) and the two deployed main SHAs:

    python3 orchestrator/acceptance_audit.py --start START_UTC --end END_UTC --team-sha TEAM_SHA --core-sha CORE_SHA

The audit reconstructs attempt 1 of rerun workflows, checks the operational job
as well as verification, includes both window edges when calculating gaps and
fails closed on API errors. It never issues the full operational certificate.

The watchdog exits with status 2 when a native schedule is stale, a completed run failed, a rerun needs original-attempt audit, or an observation fails. Thus systemd records a failed service rather than silently treating missing evidence as healthy. A recently started pending run is not itself an alert; its age is still checked. This is a heartbeat check, not proof of operational job completion or a delivered external alert. Configure a separate alert destination on the host if required.

### Explicit observe-only installer

From a reviewed checkout containing this PR, on an existing always-on Linux host:

    bash ops/watchdog/install-observe-only.sh --check
    sudo bash ops/watchdog/install-observe-only.sh --install
    systemctl list-timers baios-watchdog.timer
    journalctl -u baios-watchdog.service -n 20 --no-pager

The check mode makes no changes. Installation requires systemd and root; it
refuses existing conflicting units or overrides and enables only read-only
monitoring. The installer does not obtain or configure tokens, dispatch
workflows, or buy hosting. Inspect the journal for real observations after
installation; a running timer alone does not prove successful API access.
