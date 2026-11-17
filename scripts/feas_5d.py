import sys, glob, time
H="/home/ubuntu/spark-4.3.0-bin-hadoop3/python"; sys.path[:0]=[H]+glob.glob(H+"/lib/py4j*.zip")
import pandas as pd
from pyspark.sql import SparkSession, functions as F
R="/home/ubuntu/opan_project/"; t0=time.time()
spark=(SparkSession.builder.master("local[*]").appName("f5d").config("spark.driver.memory","4g").config("spark.sql.shuffle.partitions","16").config("spark.ui.enabled","false").getOrCreate()); spark.sparkContext.setLogLevel("ERROR")
pd.set_option("display.width",250); pd.set_option("display.float_format",lambda x:f"{x:,.3f}")
asp=pd.read_parquet(R+"outputs/asp_all.parquet")
Q={2023:["2023Q1","2023Q2","2023Q3","2023Q4"],2024:["2024Q1","2024Q2","2024Q3","2024Q4"]}
out=[]
for yr in (2023,2024):
    d=spark.read.parquet(R+"raw/partb_api_alldrugs/drugs_ind_%d.parquet"%yr).filter(~F.col("HCPCS_Cd").rlike("^9[01]"))
    d=d.withColumn("spend",F.col("Tot_Srvcs")*F.col("Avg_Mdcr_Alowd_Amt"))
    for label,qs in (("same-year quarters",Q[yr]),("all 9 quarters",sum(Q.values(),["2022Q4"]))):
        codes=set(asp[asp.quarter.isin(qs)].hcpcs)
        d2=d.withColumn("matched",F.col("HCPCS_Cd").isin(list(codes)))
        a=d2.agg(F.count("*").alias("rows"),F.sum(F.col("matched").cast("int")).alias("mrows"),F.sum("Tot_Srvcs").alias("units"),F.sum(F.when(F.col("matched"),F.col("Tot_Srvcs")).otherwise(0)).alias("munits"),
                 F.sum("spend").alias("spend"),F.sum(F.when(F.col("matched"),F.col("spend")).otherwise(0)).alias("mspend")).first()
        out.append((yr,label,a.rows,a.mrows/a.rows,a.units,a.munits/a.units,a.spend/1e9,a.mspend/a.spend))
    print("\n## Top 20 unmatched codes by units, %d (vs same-year ASP quarters)"%yr)
    codes=set(asp[asp.quarter.isin(Q[yr])].hcpcs)
    u=(d.filter(~F.col("HCPCS_Cd").isin(list(codes))).groupBy("HCPCS_Cd").agg(F.first("HCPCS_Desc").alias("desc"),F.sum("Tot_Srvcs").alias("units"),F.count("*").alias("rows"),F.sum("spend").alias("spend_usd")).orderBy(F.desc("units")).limit(20).toPandas())
    print(u.to_string(index=False)); u.to_csv(R+"outputs/feas_5d_unmatched_%d.csv"%yr,index=False)
    print("\n## 10 largest J-codes by units %d: unit-weighted Medicare allowed amt vs mean ASP payment limit (same-year quarters)"%yr)
    j=(d.filter(F.col("HCPCS_Cd").rlike("^J")).groupBy("HCPCS_Cd").agg(F.first("HCPCS_Desc").alias("desc"),F.sum("Tot_Srvcs").alias("units"),(F.sum("spend")/F.sum("Tot_Srvcs")).alias("allowed_per_unit")).orderBy(F.desc("units")).limit(10).toPandas())
    lim=asp[asp.quarter.isin(Q[yr])].groupby("hcpcs").payment_limit.agg(["mean","min","max"]).rename(columns={"mean":"asp_limit_mean","min":"asp_min","max":"asp_max"})
    dos=asp.drop_duplicates("hcpcs").set_index("hcpcs").dosage
    j=j.merge(lim,left_on="HCPCS_Cd",right_index=True,how="left").merge(dos,left_on="HCPCS_Cd",right_index=True,how="left")
    j["ratio_allowed_to_limit"]=j.allowed_per_unit/j.asp_limit_mean
    print(j.to_string(index=False)); j.to_csv(R+"outputs/feas_5d_jcode_ratio_%d.csv"%yr,index=False)
r=pd.DataFrame(out,columns=["year","ASP files used","drug rows (indiv, excl 90/91)","share rows matched","units","share units matched","allowed spend $bn","share spend matched"])
print("\n## Part B to ASP match"); print(r.to_string(index=False)); r.to_csv(R+"outputs/feas_5d_match.csv",index=False)
print("RUNTIME_SEC",round(time.time()-t0,1))
