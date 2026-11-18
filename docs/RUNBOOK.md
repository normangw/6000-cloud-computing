# Runbook

## Where things are

- Code, data and outputs: `~/6000-cloud-computing`. `~/opan_project` is a stale folder (it only held the complete 2023 Open Payments CSV).
- `configs/paths.yaml` still says `base: /home/ubuntu/opan_project` and is not edited. Runs use environment variables (below).
- Analysis tables: `data/analysis/` locally and `s3://gw341-dsan6000-partb-2026-251214821740-us-east-1-an/analysis/` (verified 2026-11-18).
- Open Payments Parquet 2019-2024: `s3://.../interim/open_payments/op_<year>/full.parquet` and `op_class_<year>.parquet`.
- Not in S3: raw CSVs, Part B pulls, ASP files. Not in git: any data (Parquet, raw files, doctor-level tables).

## Restart after the instance was stopped and started

The disk (EBS) keeps everything under `/home/ubuntu`. The public IP changes. The swap file persists because `/swapfile` is in `/etc/fstab`.

```bash
free -h                      # Swap should show 4.0Gi; if it shows 0B:  sudo swapon /swapfile
df -h /                      # keep at least 15 GB free
. ~/6000-cloud-computing/env.sh      # sets PYTHONPATH, OPAN_BASE, OPAN_OP_CSV_DIR_2023, OPAN_DRIVER_MEMORY=3g
aws sts get-caller-identity          # S3 access comes from the instance role; no keys are stored
pytest -q                            # 22 tests; checks that every path resolves
```

`env.sh` is local (not in git). If it is missing, set the variables by hand: `PYTHONPATH=$PWD/src`, `OPAN_BASE=$PWD`, `OPAN_DRIVER_MEMORY=3g` (and `OPAN_OP_CSV_DIR_2023` only if the 2023 CSV still exists in `~/opan_project/raw/op_general_2023`).

## Run rules

One Spark job at a time. Launch detached with a log: `setsid nohup python scripts/<job>.py ... > docs/logs/<job>_$(date +%Y%m%d_%H%M).log 2>&1 &`. Stop a job by PID, never `pkill -f`. If free RAM drops under 1 GB, stop the job. Order of the pipeline: see `data/analysis/README.md`.

## Switching to S3 (for Milestone 2)

1. `export OPAN_PATHS=paths_s3` (or uncomment that line in `env.sh`). This selects `configs/paths_s3.yaml` instead of `paths.yaml`; the default is unchanged.
2. In `configs/paths_s3.yaml`: set `mode: s3`, uncomment `base: s3a://gw341-dsan6000-partb-2026-251214821740-us-east-1-an`, and replace the `interim` and `analysis` lines with the two commented S3 lines (the bucket layout has no `data/` folder).
3. Spark needs the `hadoop-aws` jar matching Spark's Hadoop version and an S3A credentials provider that uses the instance role. **Untested**: confirm at the start of Milestone 2.
4. `OPAN_BASE` is ignored in S3 mode.
5. Only reading `analysis/` and `interim/open_payments/` is S3-ready. The raw-to-Parquet steps (`scripts/03_openpayments.py`, `01_partb.py`) still build local paths and need local raw files.

## Check S3 against local

```bash
B=s3://gw341-dsan6000-partb-2026-251214821740-us-east-1-an
aws s3 ls --recursive --summarize $B/analysis/ | tail -2          # 104 objects, 11,258,456 bytes on 2026-11-18
aws s3 ls --recursive --summarize $B | tail -2                    # 178 objects, 2,210,261,642 bytes on 2026-11-18
find data/analysis -type f | wc -l
```

Upload with `aws s3 sync <local>/ $B/<prefix>/` and never with `--delete`. Do not create or delete buckets.

## Cleanup status

See `docs/eda_log.md` for what was deleted on 2026-11-18 and what was kept (the Part B full-file CSVs for 2022-2024 were kept pending owner decision).
