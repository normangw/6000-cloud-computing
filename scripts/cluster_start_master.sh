#!/bin/bash
# Run on the MASTER (this machine). Starts the standalone master on the private IP, port 7077, web UI 8080.
set -u
export SPARK_HOME=${SPARK_HOME:-$HOME/spark-4.3.0-bin-hadoop3}
IP=$(hostname -I | awk '{print $1}')
export SPARK_MASTER_HOST=$IP SPARK_LOCAL_IP=$IP
"$SPARK_HOME"/sbin/start-master.sh --host "$IP" --port 7077 --webui-port 8080
sleep 5
echo "master private IP: $IP  (workers connect to spark://$IP:7077; UI http://$IP:8080)"
