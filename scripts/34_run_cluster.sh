#!/bin/bash
# Three sequential cluster runs of scripts/34_op_aggregation_job.py with W workers' worth of cores (W = 1, 2 or 3; 2 cores per worker,
# one 2-core 5 GB executor per worker). All workers stay registered; --cores-max limits how many executors start.
# Usage (repo root, after `. ./env.sh`):  scripts/34_run_cluster.sh <W>
W=${1:?usage: 34_run_cluster.sh <W>}
B=s3a://gw341-dsan6000-partb-2026-251214821740-us-east-1-an
J=$PWD/jars/hadoop-aws-3.5.0.jar,$PWD/jars/bundle-2.35.4.jar,$PWD/jars/analyticsaccelerator-s3-1.3.1.jar
M=$(hostname -I | awk '{print $1}')
for i in 1 2 3; do
  RID=cluster_w${W}_run${i}_20261126
  python3 scripts/34_op_aggregation_job.py --master spark://$M:7077 --workers $W --cores-max $((2*W)) --driver-host $M \
    --executor-memory 5g --executor-cores 2 --op-base $B/interim/open_payments \
    --lookup $B/analysis/lookup_manufacturers_20261120_pb --out $B/analysis/op_payments_cluster_${RID} --run-id $RID \
    --years 2015-2024 --jars $J --instance-type t3.large > docs/logs/$RID.log 2>&1 || { echo "run $i failed"; exit 1; }
done
echo done
