"""Task 6: Part B class NPIs (2024, individuals) -> Open Payments 2024 on NPI. PySpark local[*]."""
import sys, glob, time
H="/home/ubuntu/spark-4.3.0-bin-hadoop3/python"; sys.path[:0]=[H]+glob.glob(H+"/lib/py4j*.zip")
from pyspark.sql import SparkSession, functions as F
R="/home/ubuntu/opan_project/"; t0=time.time()
spark=(SparkSession.builder.master("local[*]").appName("joinB").config("spark.driver.memory","4g")
       .config("spark.sql.shuffle.partitions","16").config("spark.ui.enabled","false").getOrCreate()); spark.sparkContext.setLogLevel("ERROR")
op=spark.read.parquet(R+"outputs/op_general_2024.parquet").withColumn("amt",F.col("Total_Amount_of_Payment_USDollars"))
n=op.count(); print("OP rows",n)
print("\nBy recipient type:"); op.groupBy("Covered_Recipient_Type").agg(F.count("*").alias("rows"),F.countDistinct("Covered_Recipient_NPI").alias("npis"),F.countDistinct("Covered_Recipient_Profile_ID").alias("profiles"),F.round(F.sum("amt")/1e6,1).alias("usd_m")).show(truncate=False)
print("NPI null rows:",op.filter(F.col("Covered_Recipient_NPI").isNull()).count(),"| profile null rows:",op.filter(F.col("Covered_Recipient_Profile_ID").isNull()).count())
print("NPI not 10 digits (non-null):",op.filter(F.col("Covered_Recipient_NPI").isNotNull()&~F.col("Covered_Recipient_NPI").rlike("^[0-9]{10}$")).count())
print("Distinct NPIs:",op.select("Covered_Recipient_NPI").distinct().count()-1,"| distinct profile IDs:",op.select("Covered_Recipient_Profile_ID").distinct().count()-1)
print("Total USD:",op.agg(F.sum("amt")).first()[0],"| median payment row:",op.approxQuantile("amt",[0.5],0.001)[0],"| neg amounts:",op.filter(F.col("amt")<0).count())
npis=op.filter(F.col("Covered_Recipient_NPI").isNotNull()).groupBy("Covered_Recipient_NPI").agg(F.count("*").alias("n_pay"),F.sum("amt").alias("usd")).cache()
CL={"infliximab":["J1745","Q5103","Q5104","Q5121"],"trastuzumab":["J9355","Q5112","Q5113","Q5114","Q5116","Q5117","Q5146"],"bevacizumab":["J9035","Q5107","Q5118","Q5126","Q5129"],
"rituximab":["J9312","Q5115","Q5119","Q5123"],"filgrastim":["J1442","Q5101","Q5110","Q5125"],"pegfilgrastim":["J2506","Q5108","Q5111","Q5120","Q5122","Q5127","Q5130"]}
mp=spark.createDataFrame([(c,h) for c,l in CL.items() for h in l],["drug_class","HCPCS_Cd"])
res=[]
for yr in (2024,2023,2022):
    pb=spark.read.parquet(R+"raw/partb_api/partb_class_%d.parquet"%yr).filter(F.col("Rndrng_Prvdr_Ent_Cd")=="I").join(mp,"HCPCS_Cd")
    per=pb.select("drug_class","Rndrng_NPI").distinct()
    allc=per.select("Rndrng_NPI").distinct()
    for c in [None]+list(CL):
        s=per if c is None else per.filter(F.col("drug_class")==c); s=s.select("Rndrng_NPI").distinct()
        tot=s.count(); m=s.join(npis,s.Rndrng_NPI==npis.Covered_Recipient_NPI).count()
        res.append((yr,"ALL" if c is None else c,tot,m,round(m/tot,3)))
import pandas as pd
r=pd.DataFrame(res,columns=["partb_year","class","distinct_NPIs","with_OP2024_payment","share"]); r.to_csv(R+"outputs/join_b_match.csv",index=False)
print("\nPart B individual class NPIs matched to Open Payments 2024 (any payment record):"); print(r.to_string(index=False))
# drug-name matching: do payment rows name class brands/generics?
BR=["remicade","inflectra","renflexis","avsola","herceptin","ontruzant","herzuma","ogivri","trazimera","kanjinti","hercessi","avastin","mvasi","zirabev","alymsys","vegzelma","rituxan","truxima","ruxience","riabni","neupogen","zarxio","nivestym","releuko","neulasta","fulphila","udenyca","ziextenzo","nyvepria","stimufend","fylnetra","infliximab","trastuzumab","bevacizumab","rituximab","filgrastim"]
pat="(?i)\\b("+"|".join(BR)+")"
nm=F.concat_ws(" ",*[F.coalesce(F.col(f"Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_{i}"),F.lit("")) for i in range(1,6)])
op2=op.withColumn("named_drug",F.length(F.trim(nm))>0).withColumn("class_brand",nm.rlike(pat))
print("\nPayment rows naming any product:",op2.filter("named_drug").count(),"| rows naming a class brand/generic:",op2.filter("class_brand").count(),"| USD of those:",op2.filter("class_brand").agg(F.sum("amt")).first()[0])
print("RUNTIME_SEC",round(time.time()-t0,1))
