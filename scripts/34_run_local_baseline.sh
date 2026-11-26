#!/bin/bash
# Three sequential local[*] runs of scripts/34_op_aggregation_job.py (one Spark job at a time). Run from the repo root after `. ./env.sh`.
# Output of each run: s3a://<bucket>/analysis/op_payments_cluster_<run-id>/  (new prefix per run, never overwritten).
B=s3a://gw341-dsan6000-partb-2026-251214821740-us-east-1-an
J=$PWD/jars/hadoop-aws-3.5.0.jar,$PWD/jars/bundle-2.35.4.jar,$PWD/jars/analyticsaccelerator-s3-1.3.1.jar
for i in 1 2 3; do
  RID=local_final_run${i}_20261126
  python3 scripts/34_op_aggregation_job.py --master 'local[*]' --workers 0 --op-base $B/interim/open_payments \
    --lookup $B/analysis/lookup_manufacturers_20261120_pb --out $B/analysis/op_payments_cluster_${RID} --run-id $RID \
    --years 2015-2024 --jars $J --instance-type t3.large > docs/logs/$RID.log 2>&1 || { echo "run $i failed"; exit 1; }
done
echo done
