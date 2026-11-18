"""Spark session: local[*] with fixed memory settings. Cluster master is read from config but unused."""
from __future__ import annotations

import glob
import sys

import os

from . import config


def _add_spark_home() -> None:
    home = config.load(config.paths_name())["spark"].get("spark_home")
    if home:
        py = f"{home}/python"
        sys.path[:0] = [py] + glob.glob(f"{py}/lib/py4j*.zip")


def get_spark(app_name: str = "opan"):
    """Return a local[*] SparkSession (driver memory and shuffle partitions from paths.yaml)."""
    try:
        from pyspark.sql import SparkSession
    except ImportError:
        _add_spark_home()
        from pyspark.sql import SparkSession
    s = config.load(config.paths_name())["spark"]
    spark = (
        SparkSession.builder.master(s["master"])  # always local[*]; s["cluster_master"] is unused
        .appName(app_name)
        .config("spark.driver.memory", os.environ.get("OPAN_DRIVER_MEMORY", s["driver_memory"]))
        .config("spark.sql.shuffle.partitions", str(s["shuffle_partitions"]))
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )
    spark.sparkContext.setLogLevel("ERROR")
    return spark
