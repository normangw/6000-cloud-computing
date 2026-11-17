"""Task 6: Open Payments 2024 general payments CSV -> Parquet (PySpark local[*]); drops names/addresses; keeps join keys and payment fields."""
import sys, glob, time
H="/home/ubuntu/spark-4.3.0-bin-hadoop3/python"; sys.path[:0]=[H]+glob.glob(H+"/lib/py4j*.zip")
from pyspark.sql import SparkSession, functions as F
R="/home/ubuntu/opan_project/"; t0=time.time()
spark=(SparkSession.builder.master("local[*]").appName("op2pq").config("spark.driver.memory","4g")
       .config("spark.sql.shuffle.partitions","16").config("spark.ui.enabled","false").getOrCreate())
spark.sparkContext.setLogLevel("ERROR")
df=(spark.read.option("header",True).option("multiLine",True).option("escape",'"').option("quote",'"')
    .csv(R+"raw/op_general_2024/OP_DTL_GNRL_PGYR2024_P06302026_06032026.csv"))
keep=["Covered_Recipient_Type","Covered_Recipient_Profile_ID","Covered_Recipient_NPI","Covered_Recipient_Specialty_1","Recipient_State","Recipient_Zip_Code",
 "Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_ID","Applicable_Manufacturer_or_Applicable_GPO_Making_Payment_Name",
 "Total_Amount_of_Payment_USDollars","Date_of_Payment","Number_of_Payments_Included_in_Total_Amount","Form_of_Payment_or_Transfer_of_Value",
 "Nature_of_Payment_or_Transfer_of_Value","Record_ID","Program_Year"]
for i in range(1,6): keep+= [f"Indicate_Drug_or_Biological_or_Device_or_Medical_Supply_{i}",f"Name_of_Drug_or_Biological_or_Device_or_Medical_Supply_{i}",f"Associated_Drug_or_Biological_NDC_{i}"]
o=df.select(*keep,F.length(F.trim("Contextual_Information")).alias("contextual_len"))
o=o.withColumn("Total_Amount_of_Payment_USDollars",F.col("Total_Amount_of_Payment_USDollars").cast("double"))
o.write.mode("overwrite").option("compression","snappy").parquet(R+"outputs/op_general_2024.parquet")
print("WRITE_SEC",round(time.time()-t0,1))
p=spark.read.parquet(R+"outputs/op_general_2024.parquet")
print("rows",p.count(),"cols",len(p.columns))
print("RUNTIME_SEC",round(time.time()-t0,1))
