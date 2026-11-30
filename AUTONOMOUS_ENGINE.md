# BAIOS autonomous development

The GitHub Actions engine checks the approved queue every 15 minutes and after
the workflow or queue is merged. An empty or fully processed queue is idle.
The first two missions add regression coverage for Customer Club input boundaries.

- Edit `state/scheduled-missions.json` through a reviewed PR. Use a new mission
  ID for a new execution. The current profiles generate declarative test cases
  for the accepted mobile-number contract.
- The architect, developer, tester and reviewer roles call SOL in parallel
  using synthetic prompts. The fixed renderer creates a single new Core test
  file. The workflow runs that test against the checked-out Core commit.
- `baios-agent-state` stores checkpoints across GitHub-hosted runners. A
  completed candidate is reused after an interruption. A stopped generation
  with no saved candidate is marked interrupted. A new queue entry can
  authorize another attempt. Keep the state branch available to the workflow.
- The team workflow uses the existing read credential for the Core checkout
  and the environment's Core credential for Draft PRs and CI inspection.
  Core's staging workflow revalidates the saved data and creates candidate
  branches with its own repository token. Provider access uses the existing
  SOL credential in the team workflow.
- Exact-head memory and PostgreSQL jobs control succession. PostgreSQL CI
  also runs the Chromium rehearsal. The engine publishes drafts and records
  CI. A maintainer reviews and merges changes.
- Check the team Actions summary, the state branch and the candidate Core PR
  to verify the first delivery and continued scheduled runs. A red run with
  a generated checkpoint is replayable without starting generation again.

No customer data or private source is included in the SOL briefs. The
owner-authorized throughput policy applies to paid calls for approved queue
items. Actual provider charges are reported by the provider.

## Scheduler recovery and acceptance

Native cron is best effort; a successful check is not evidence of a continuous
service. The team cron is offset to minutes 7, 22, 37 and 52 UTC. The paired
Core staging schedule should run at minutes 12, 27, 42 and 57 UTC. A schedule
change must land on the default branch to take effect. Record event, run ID,
attempt and exact commit, and exclude manual, push and rerun events from the
native schedule acceptance evidence. Escalate schedule gaps longer than 45
minutes; do not treat an absent invocation as a successful or idle cycle.
CI observation is bounded and does not rerun the model. SOL token counters are
CLI-reported telemetry, not verified provider billing; missing usage is unknown.
