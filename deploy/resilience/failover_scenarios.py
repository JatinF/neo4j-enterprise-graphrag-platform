"""Repeated failover trials against the three-primary cluster, under continuous write load.

    python deploy/resilience/failover_scenarios.py SCENARIO TRIALS

For each trial one fault is injected while four threads write. Recorded per trial:
  * recovery: fault to the first acknowledged write from a new client that connected after the fault
    had taken effect (so it measures the cluster, not connections left hanging on the victim)
  * stall: longest gap between acknowledgements seen by the already-connected writer threads, from
    the fault until the cluster is healthy again (includes the victim rejoining)
After all trials every acknowledged write is read back.
"""

from __future__ import annotations

import itertools
import statistics
import subprocess
import sys
import threading
import time

from cluster_test import PORTS, all_online, compose, driver, members, stored, writer
from neo4j import GraphDatabase
from report import Report, wait_for

SCENARIOS = {
    "kill-writer": "writer process killed (SIGKILL)",
    "stop-writer": "writer shut down cleanly",
    "pause-writer": "writer frozen (SIGSTOP): connections stay open but nothing answers",
    "partition-writer": "writer disconnected from the network",
    "kill-follower": "one follower killed (SIGKILL)",
}


def docker(*args: str) -> str:
    return subprocess.run(["docker", *args], check=True, capture_output=True, text=True).stdout.strip()


def container(server: str) -> str:
    cmd = ["docker", "compose", *compose_args(), "ps", "-q", "-a", server]
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.strip()


def compose_args() -> list[str]:
    from cluster_test import COMPOSE

    return COMPOSE[2:]


class Load:
    """Writer threads; each acknowledged write is recorded as (started, acknowledged, seq)."""

    def __init__(self, d, threads: int = 4):
        self.d, self.acks, self.errors, self.last_error = d, [], 0, ""
        self.stop = threading.Event()
        self.seq = itertools.count()
        self.threads = [threading.Thread(target=self.run, daemon=True) for _ in range(threads)]
        for t in self.threads:
            t.start()

    def run(self) -> None:
        while not self.stop.is_set():
            seq, started = next(self.seq), time.monotonic()
            try:
                with self.d.session(database="neo4j") as s:
                    s.execute_write(lambda tx, n=seq: tx.run("MERGE (:FailoverProbe {seq: $seq})", seq=n).consume())
                self.acks.append((started, time.monotonic(), seq))
            except Exception as e:
                self.errors += 1
                self.last_error = f"{type(e).__name__}: {e}"[:200]
            time.sleep(0.05)

    def close(self) -> None:
        self.stop.set()
        for t in self.threads:
            t.join(200)


def inject(scenario: str, victim: str, cid: str, network: str):
    """Apply the fault and return the function that undoes it."""
    if scenario in ("kill-writer", "kill-follower"):
        compose("kill", victim)
        return lambda: compose("start", victim)
    if scenario == "stop-writer":
        compose("stop", victim)
        return lambda: compose("start", victim)
    if scenario == "pause-writer":
        compose("pause", victim)
        return lambda: compose("unpause", victim)
    docker("network", "disconnect", network, cid)
    return lambda: docker("network", "connect", "--alias", victim, network, cid)


def probe_recovery(avoid: str, timeout: float = 300) -> float:
    """Start a new client every half second until one of them gets a write acknowledged.

    New clients are not given the victim as a starting address: a frozen server accepts the TCP
    connection and never answers, which would hang the client before it reaches the cluster.
    """
    done: list[float] = []

    def attempt() -> None:
        d = GraphDatabase.driver(
            "neo4j://cluster:7687", auth=("neo4j", "ci-password"), connection_timeout=5,
            max_transaction_retry_time=5,
            resolver=lambda _: [("localhost", p) for n, p in PORTS.items() if n != avoid])
        try:
            with d.session(database="neo4j") as s:
                s.execute_write(lambda tx: tx.run("CREATE (:RecoveryProbe)").consume())
            done.append(time.monotonic())
        except Exception:  # not available yet
            pass
        finally:
            d.close()

    end = time.monotonic() + timeout
    while time.monotonic() < end:
        threading.Thread(target=attempt, daemon=True).start()
        time.sleep(0.5)
        if done:
            return min(done)
    raise TimeoutError(f"no new client could write within {timeout}s of the fault")


def spread(values: list[float]) -> str:
    return f"min {min(values):.1f} · median {statistics.median(values):.1f} · max {max(values):.1f}"


def main(scenario: str, trials: int) -> int:
    rep = Report(f"failover-{scenario}", f"Cluster failover: {SCENARIOS[scenario]}",
                 f"Three Enterprise primaries in containers on one CI runner; {trials} trials under 4 writer "
                 "threads. Not a multi-host or multi-zone deployment; no TLS.")
    d = driver(retry_s=180)
    load = None
    recoveries: list[float] = []
    gaps: list[float] = []
    injections: list[float] = []
    try:
        wait_for(lambda: all_online(d), 420, what="three-primary cluster")
        network = docker("inspect", "-f", "{{range $k, $v := .NetworkSettings.Networks}}{{$k}}{{end}}",
                         container("server1"))
        load = Load(d)
        try:
            wait_for(lambda: len(load.acks) > 50, 60, what="write load")
        except TimeoutError as e:
            raise TimeoutError(f"{e} last write error: {load.last_error}") from e
        for trial in range(trials):
            leader = writer(d)
            victim = next(n for n in PORTS if n != leader) if scenario == "kill-follower" else leader
            cid = container(victim)
            fault = time.monotonic()
            undo = inject(scenario, victim, cid, network)
            try:
                injections.append(time.monotonic() - fault)
                recoveries.append(probe_recovery(victim) - fault)
                time.sleep(5)
            finally:
                undo()
            wait_for(lambda: all_online(d), 420, what="cluster healthy again")
            times = [fault] + sorted(a for _, a, _ in list(load.acks) if a >= fault) + [time.monotonic()]
            gaps.append(max(b - a for a, b in itertools.pairwise(times)))
            roles = ", ".join(f"{m['address']}={m['role']}" for m in members(d))
            print(f"trial {trial + 1}: {victim} recovery {recoveries[-1]:.1f}s gap {gaps[-1]:.1f}s ({roles})",
                  flush=True)
        load.close()
        lost = {seq for _, _, seq in load.acks} - stored(d)
        rep.check("all trials recovered", len(recoveries) == trials, f"{len(recoveries)} of {trials}")
        rep.check("no acknowledged write lost", not lost, f"{len(load.acks)} acknowledged, {len(lost)} missing")
        rep.metrics["writes that failed after driver retries"] = load.errors
    except Exception as e:
        rep.check("test run completed", False, f"after {len(recoveries)} trials: {type(e).__name__}: {e}"[:300])
    finally:
        if load:
            load.stop.set()
        if recoveries:
            rep.metrics["fault to first write from a new client (s)"] = spread(recoveries)
        if gaps:
            rep.metrics["longest stall for connected writers per trial (s)"] = spread(gaps)
        if injections:
            rep.metrics["of which: time to apply the fault (s)"] = spread(injections)
        rep.write()
        d.close()
    return 0 if rep.passed else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2])))
