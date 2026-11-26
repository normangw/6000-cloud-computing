# Cluster setup (Spark standalone, Milestone 2)

Written 2026-11-26. Plan: 1 master (the manager, this machine) plus up to 3 workers, all t3.large (2 vCPU, about 8 GB), us-east-1.
The owner launches, sets up, starts and terminates the workers. Workers were set up manually by the owner; the exact setup steps were not recorded by Claude Code. Nothing in this file creates,
stops or terminates an instance, and nothing changes IAM, security groups or key pairs.

## What is installed on the manager (this machine; recorded 2026-11-26)

| Item | Value |
|---|---|
| Java | OpenJDK 21.0.13 (`/usr/lib/jvm/java-21-openjdk-amd64`) |
| Python | 3.12.3, virtual environment `/home/ubuntu/6000-cloud-computing/.venv` |
| pyspark (pip, used by the job script as the driver) | 4.3.0 |
| Standalone Spark (used for the master and worker daemons) | `/home/ubuntu/spark-4.3.0-bin-hadoop3`, Spark 4.3.0, Scala 2.13.18, Hadoop client 3.5.0 |
| S3 jars (downloaded from Maven Central, SHA-1 checked against the published `.sha1`) | `jars/hadoop-aws-3.5.0.jar` (938,071 B), `jars/bundle-2.35.4.jar` (AWS SDK v2 bundle, 686,119,507 B), `jars/analyticsaccelerator-s3-1.3.1.jar` (2,473,459 B) |
| Spark config files | none: `conf/` holds only templates. All settings are passed as arguments by the job script (below). |
| Job script | `/home/ubuntu/6000-cloud-computing/scripts/34_op_aggregation_job.py` |
| Correctness script | `/home/ubuntu/6000-cloud-computing/scripts/35_compare_runs.py` |
| Helper scripts | `scripts/cluster_start_master.sh`, `scripts/cluster_stop.sh`, `scripts/cluster_workers_registered.sh` (all three run on the master) |

Credentials for S3 on the manager come from the instance role only (LabRole through the instance metadata service). No access key is stored anywhere.
The executors on the workers read and wrote S3 successfully in all 9 cluster runs, so the workers had S3 credentials; how they got them was not recorded.

## Job settings (all in the command line, so the same script runs everywhere)

| Setting | Value |
|---|---|
| Shuffle partitions | 16 (same in every configuration) |
| Driver | on the master, client mode, 3 GB, ports 40000 (driver) and 40001 (block manager) |
| Workers (as registered in the master UI) | 2 cores and 6.8 GB each; the job asked for one 2-core, 5 GB executor per worker |
| Executors | `--executor-memory 5g --executor-cores 2` (one executor per worker) |
| S3 | `s3a://`, region us-east-1, jars given with `--jars` (the driver ships them to the executors) |
| Output | `s3a://<bucket>/analysis/op_payments_cluster_<run-id>/` (new prefix each run, never overwritten) |

## Ports

| Port | Used by | Who must reach it |
|---|---|---|
| 7077 | Spark master (workers and driver register here) | workers and the driver (the master machine) |
| 8080 | master web UI | the master machine itself (the scripts query it) and the owner's browser if wanted |
| 8081 | worker web UI | optional |
| 40000, 40001 | driver and driver block manager | all workers (they connect back to the driver) |
| random high ports | executor and worker block managers | all instances of the cluster |

The simplest security-group rule is one that allows all TCP between the instances of the cluster (a rule whose source is the group itself).
I do not change security groups.

## Commands

On the master (this machine):

```bash
cd ~/6000-cloud-computing && . ./env.sh
scripts/cluster_start_master.sh              # prints the private IP; master on 7077, UI on 8080
scripts/cluster_workers_registered.sh        # how many workers have registered
```

Workers: set up and started manually by the owner; the exact steps were not recorded by Claude Code. A worker shows up in the master UI (port 8080,
or `scripts/cluster_workers_registered.sh`) once it has registered at `spark://<master-private-ip>:7077`.

Run the job (from the master, after the workers are registered; `--workers` is only a label in the results):

```bash
. ./env.sh
B=s3a://gw341-dsan6000-partb-2026-251214821740-us-east-1-an
J=$PWD/jars/hadoop-aws-3.5.0.jar,$PWD/jars/bundle-2.35.4.jar,$PWD/jars/analyticsaccelerator-s3-1.3.1.jar
M=$(hostname -I | awk '{print $1}')
RID=cluster_w2_run1_20261126
setsid nohup python3 scripts/34_op_aggregation_job.py --master spark://$M:7077 --workers 2 --driver-host $M \
  --executor-memory 5g --executor-cores 2 --op-base $B/interim/open_payments \
  --lookup $B/analysis/lookup_manufacturers_20261120_pb --out $B/analysis/op_payments_cluster_$RID --run-id $RID \
  --years 2015-2024 --jars $J --instance-type t3.large > docs/logs/$RID.log 2>&1 &
echo $! > docs/logs/$RID.pid
```

The same script with `--master 'local[*]'` (no `--workers`, `--driver-host` or `--executor-*`) is the single-machine baseline
(`scripts/34_run_local_baseline.sh`).

Stop the master (stop a job by its PID, never `pkill -f`; the worker daemons stop when the owner terminates the worker instances):

```bash
scripts/cluster_stop.sh
```

## Files on the manager that could hold credentials (listed 2026-11-26; names only, contents not printed; this applies to the manager only, the workers were not audited)

| Path | What it is | Advice |
|---|---|---|
| `~/.ssh/github_deploy` (452 B) | private SSH deploy key for the GitHub repository | **a secret**; left in place because it is needed to push |
| `~/.claude.json`, `~/.claude/` (42 MB, includes a `sessions/*.key` file and project transcripts) | Claude Code login state and conversation history | **sensitive** (account identity, transcripts of this project); not in the repository |
| `~/.copilot/config.json` and `~/.copilot/logs/` | editor assistant settings and logs | may hold login state |
| `~/.aws/config` | contains only `[default]` (no keys, no region line) | no secret |
| `~/.aws/cli/cache/session.db` | AWS CLI cache: one session id and one host id | no keys (checked column names only); harmless |
| `~/.ssh/authorized_keys`, `known_hosts`, `config`, `github_deploy.pub` | public keys and host list | not secret; `authorized_keys` is what lets your own key pair log in to this machine |
| `~/.bash_history` | shell history | no line with the words secret, token or password, an AWS access-key prefix or a GitHub-token prefix; one 35-character `rmdir` line contains the word "oauth" (a directory name, no token-like string) |
| `~/6000-cloud-computing/.git/config` | remote is the SSH address, no token inside | no secret |
| `~/6000-cloud-computing/env.sh` | local environment variables (paths and memory) | no secret |
| `~/snowflake.log`, `~/.duckdb`, `~/.local/share/uv/credentials/credentials.toml.lock` | old logs, a database extension folder, an empty lock file | not secrets; the lock file belongs to uv |
| EC2 instance role credentials | fetched at run time from the metadata service | not on disk |
| `/etc/ssh/ssh_host_*` | host keys of this machine | not secret in the sense of this audit; no action |

A broad content search over the home folder (excluding data, jars, caches and the Spark install) looked for AWS key patterns, private-key
headers, GitHub tokens, Anthropic key prefixes and the words "oauth" and "accessToken". Per pattern, counts only: AWS access key, AWS secret,
session token, GitHub token and Anthropic key patterns found 0 matches in the shell history, `~/.claude.json` and the project rules and log;
the private-key-header and fine-grained-GitHub-token patterns appear once each in `CLAUDE.md` and `docs/eda_log.md` as rule text; "oauth" appears in `~/.claude.json`
(3 lines, the account state noted above) and once in the history. The other matching files are AWS CLI documentation examples.
This search cannot see a secret in an unusual format.

## Status after the run (2026-11-26)

The master was started with `scripts/cluster_start_master.sh` and stopped with `scripts/cluster_stop.sh`; both worked. Workers were set up manually by the owner; the exact setup steps were not recorded by Claude Code. The S3 jars were shipped from the driver to the executors with `--jars` in every cluster run. The job ran at 1, 2 and 3 workers with a core cap (`--cores-max`), not by stopping workers. The worker daemons stop when the owner terminates the instances.
