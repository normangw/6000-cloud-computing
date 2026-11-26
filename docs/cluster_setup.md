# Cluster setup (Spark standalone, Milestone 2)

Written 2026-11-26. Plan: 1 master (the manager, this machine) plus up to 3 workers, all t3.large (2 vCPU, about 8 GB), us-east-1.
The owner launches the workers from an image of this machine and starts and terminates every instance. Nothing in this file creates,
stops or terminates an instance, and nothing changes IAM, security groups or key pairs.

## What is installed (recorded 2026-11-26)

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
| Helper scripts | `scripts/cluster_start_master.sh`, `scripts/cluster_start_worker.sh`, `scripts/cluster_stop.sh`, `scripts/cluster_workers_registered.sh` |

Credentials for S3 come from the instance role only (LabRole through the instance metadata service). No access key is stored anywhere.
**Each worker must be launched with the same instance profile (LabRole)**, otherwise it cannot read `interim/open_payments/`. Check on a
worker with `aws sts get-caller-identity` (it should show the LabRole assumed role).

## Job settings (all in the command line, so the same script runs everywhere)

| Setting | Value |
|---|---|
| Shuffle partitions | 16 (same in every configuration) |
| Driver | on the master, client mode, 3 GB, ports 40000 (driver) and 40001 (block manager) |
| Workers | 1 worker per machine, 2 cores, 5 GB (`SPARK_WORKER_CORES=2`, `SPARK_WORKER_MEMORY=5g`) |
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
I do not change security groups; if workers cannot reach 7077 the worker script says so.

## Commands

On the master (this machine):

```bash
cd ~/6000-cloud-computing && . ./env.sh
scripts/cluster_start_master.sh              # prints the private IP; master on 7077, UI on 8080
scripts/cluster_workers_registered.sh        # how many workers have registered
```

On each worker (one at a time; the owner runs this on the worker, or I run it over SSH if SSH access is set up):

```bash
cd ~/6000-cloud-computing
scripts/cluster_start_worker.sh <master-private-ip>
```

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

Stop (on every machine that runs a daemon; stop a job by its PID, never `pkill -f`):

```bash
scripts/cluster_stop.sh
```

## Files in the image that could hold credentials (listed 2026-11-26; names only, contents not printed)

| Path | What it is | Advice |
|---|---|---|
| `~/.ssh/github_deploy` (452 B) | private SSH deploy key for the GitHub repository | **a secret**. Not needed on workers. I did not remove it because I still need it to push; delete it on each worker after launch (`rm ~/.ssh/github_deploy`), or tell me to move it out of the image. |
| `~/.claude.json`, `~/.claude/` (42 MB, includes a `sessions/*.key` file and project transcripts) | Claude Code login state and conversation history | **sensitive** (account identity, transcripts of this project). Not needed on workers; delete on each worker after launch, or tell me if you want them excluded another way. They cannot be removed while this session runs. |
| `~/.copilot/config.json` and `~/.copilot/logs/` | editor assistant settings and logs | may hold login state; not needed on workers |
| `~/.aws/config` | contains only `[default]` (no keys, no region line) | no secret |
| `~/.aws/cli/cache/session.db` | AWS CLI cache: one session id and one host id | no keys (checked column names only); harmless |
| `~/.ssh/authorized_keys`, `known_hosts`, `config`, `github_deploy.pub` | public keys and host list | not secret; `authorized_keys` is what lets your own key pair log in to the workers |
| `~/.bash_history` | shell history | no line with the words secret, token or password, an AWS access-key prefix or a GitHub-token prefix; one 35-character `rmdir` line contains the word "oauth" (a directory name, no token-like string) |
| `~/6000-cloud-computing/.git/config` | remote is the SSH address, no token inside | no secret |
| `~/6000-cloud-computing/env.sh` | local environment variables (paths and memory) | no secret |
| `~/snowflake.log`, `~/.duckdb`, `~/.local/share/uv/credentials/credentials.toml.lock` | old logs, a database extension folder, an empty lock file | not secrets; the lock file belongs to uv |
| EC2 instance role credentials | fetched at run time from the metadata service | not on disk, so not in the image |
| `/etc/ssh/ssh_host_*` | host keys of this machine | Ubuntu cloud-init normally regenerates them at the first boot of a new instance (not checked) |

A broad content search over the home folder (excluding data, jars, caches and the Spark install) looked for AWS key patterns, private-key
headers, GitHub tokens, Anthropic key prefixes and the words "oauth" and "accessToken". Per pattern, counts only: AWS access key, AWS secret,
session token, GitHub token and Anthropic key patterns found 0 matches in the shell history, `~/.claude.json` and the project rules and log;
the private-key-header and fine-grained-GitHub-token patterns appear once each in `CLAUDE.md` and `docs/eda_log.md` as rule text; "oauth" appears in `~/.claude.json`
(3 lines, the account state noted above) and once in the history. The other matching files are AWS CLI documentation examples.
This search cannot see a secret in an unusual format.

## Status after the run (2026-11-26)

The master was started with `scripts/cluster_start_master.sh` and stopped with `scripts/cluster_stop.sh`; both worked. The three workers were set up by the owner with the Homework 7 steps (plain Ubuntu, Java 21, the Spark 4.3.0 tarball, `./start-worker.sh <master-ip>:7077`); `scripts/cluster_worker_bootstrap.sh` was written but not used, so it is untested. Note: as of 2026-11-26 20:40 the files `scripts/cluster_worker_bootstrap.sh` and `scripts/cluster_start_worker.sh` are no longer in the folder (not tracked by git; I did not delete them and do not know when they went); the commands in this file do the same work and the table above lists them as originally written. The S3 jars were shipped from the driver with `--jars` (the pre-installed `--local-jars` option was not used). The job ran at 1, 2 and 3 workers with a core cap (`--cores-max`), not by stopping workers. The worker daemons stop when the owner terminates the instances.
