#!/bin/bash
# Stops the Spark daemon that runs on THIS machine (worker and/or master). Run it on every machine used.
export SPARK_HOME=${SPARK_HOME:-$HOME/spark-4.3.0-bin-hadoop3}
"$SPARK_HOME"/sbin/stop-worker.sh 2>&1 | tail -1
"$SPARK_HOME"/sbin/stop-master.sh 2>&1 | tail -1
