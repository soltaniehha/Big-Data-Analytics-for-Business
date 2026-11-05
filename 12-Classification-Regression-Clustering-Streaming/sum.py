from pyspark.sql import SparkSession

if __name__ == '__main__':
    spark = SparkSession.builder.appName("summation").getOrCreate()

    bucket = spark._jsc.hadoopConfiguration().get("fs.gs.system.bucket")
    output = "gs://" + bucket + "/output/"

    resultDF = spark.range(5000).where("id > 500").selectExpr("sum(id)")

    print('Writing the results to:', output + 'tmp/sum.csv')

    resultDF.write.format("csv")\
      .option("header", "True")\
      .mode("overwrite")\
      .save(output + "tmp/sum.csv")
