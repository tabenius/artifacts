---
name: forge-resources
description: Show RAGBAZ Forge CPU, memory, process and bandwidth statistics with historical graphs. Use when investigating Forge resource usage, local runner load or network traffic.
---
# Forge resources

Read `../../ops/README.md` and `../../../doc/fleet-ontology.md`.
Run `forge --json metrics sample`, then `forge metrics history`.
Run `forge metrics graph` to write the container SVG, and
`forge metrics graph --scope processes --output /private/path/forge-processes.svg`
for per-process CPU/RSS. Return the actual graph paths.

The first sample has no rate. Use existing history, or take another sample
after doing useful work. For a requested recurring series use the automation
tool or the host scheduler with `forge metrics sample`; do not sleep/poll.

Identify coverage: the local Unix-socket engine's Compose project
`ragbaz-forge`, its visible PIDs, and explicitly recognized host helpers.
CPU is percent of one CPU; memory is bytes. Container memory includes cache;
PID RSS may count shared pages more than once.

Bandwidth is the container network namespace's RX/TX byte rate, not per-PID
traffic or Internet billing. Inter-container packets appear at both endpoints.
Do not sum RX and TX into a “WAN usage” claim. A restart, unavailable counter,
inaccessible PID, or first sample gives unknown rate, not zero.

Read another Linux user's rootless engine only through an explicitly configured
authorized local endpoint. Report coverage gaps. Never kill or restart a process
to measure it, and never dump container environments or token-bearing argv.

Return: time window, resource summary, busiest services/processes, graph links
and attribution limits. A graph with fewer than two samples is insufficient.
