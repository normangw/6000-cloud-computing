"""Task 5a/5b feasibility tables with PySpark local[*]. Run with PYTHONPATH to $SPARK_HOME/python."""
import sys, glob, time
H="/home/ubuntu/spark-4.3.0-bin-hadoop3/python"; sys.path[:0]=[H]+glob.glob(H+"/lib/py4j*.zip")
import pandas as pd
from pyspark.sql import SparkSession, functions as F
R="/home/ubuntu/opan_project/"
t0=time.time()
spark=(SparkSession.builder.master("local[*]").appName("feas").config("spark.driver.memory","4g")
       .config("spark.sql.shuffle.partitions","16").config("spark.ui.enabled","false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")
CL={"infliximab":("J1745",["Q5103","Q5104","Q5121"]),"trastuzumab":("J9355",["Q5112","Q5113","Q5114","Q5116","Q5117","Q5146"]),
"bevacizumab":("J9035",["Q5107","Q5118","Q5126","Q5129"]),"rituximab":("J9312",["Q5115","Q5119","Q5123"]),
"filgrastim":("J1442",["Q5101","Q5110","Q5125"]),"pegfilgrastim":("J2506",["Q5108","Q5111","Q5120","Q5122","Q5127","Q5130"])}
LEG={"J2505":("pegfilgrastim",12.0),"J9310":("rituximab",10.0)}   # legacy originator codes, multiplier to current billing unit
rows=[(c,h,"originator" if h==o else "biosimilar",1.0) for c,(o,qs) in CL.items() for h in [o]+qs]
rows+=[(c,h,"originator_legacy",m) for h,(c,m) in LEG.items()]
mp=spark.createDataFrame(rows,["drug_class","hcpcs","ptype","mult"])
pb=spark.read.parquet(R+"raw/partb_api/partb_class_20*.parquet")
print("rows",pb.count(),"cols",len(pb.columns))
d=pb.filter(F.col("Rndrng_Prvdr_Ent_Cd")=="I").join(mp,pb.HCPCS_Cd==mp.hcpcs)
d=d.withColumn("units",F.col("Tot_Srvcs")*F.col("mult")).withColumn("raw_units",F.col("Tot_Srvcs"))
a=(d.groupBy("drug_class","year").agg(
   F.sum(F.when(F.col("ptype")=="originator",F.col("raw_units"))).alias("orig_units"),
   F.sum(F.when(F.col("ptype")=="originator_legacy",F.col("raw_units"))).alias("legacy_raw_units"),
   F.sum(F.when(F.col("ptype")=="originator_legacy",F.col("units"))).alias("legacy_adj_units"),
   F.sum(F.when(F.col("ptype")=="biosimilar",F.col("raw_units"))).alias("biosim_units"),
   F.countDistinct("Rndrng_NPI").alias("doctors")).fillna(0).orderBy("drug_class","year")).toPandas()
a["strict_share"]=a.biosim_units/(a.orig_units+a.biosim_units)
a["adj_share"]=a.biosim_units/(a.orig_units+a.legacy_adj_units+a.biosim_units)
a.to_csv(R+"outputs/feas_5a_class_year.csv",index=False)
pd.set_option("display.width",250); pd.set_option("display.float_format",lambda x:f"{x:,.3f}")
for c,g in a.groupby("drug_class"):
    print("\n##",c,"(individual providers, Ent_Cd='I')"); print(g.drop(columns="drug_class").to_string(index=False))
# 5b: biosimilars with nonzero units by year
b=(d.filter(F.col("ptype")=="biosimilar").groupBy("hcpcs","drug_class","year").agg(F.sum("raw_units").alias("u")).toPandas())
pv=b.pivot_table(index=["drug_class","hcpcs"],columns="year",values="u",aggfunc="sum").fillna(0)
pv.to_csv(R+"outputs/feas_5b_biosim_units_by_year.csv")
print("\n## biosimilar units by code and year (individuals)"); print(pv.to_string())
print("RUNTIME_SEC",round(time.time()-t0,1))
