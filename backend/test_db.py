
import psycopg

try:
    with psycopg.connect(
        host="localhost",
        port=5432,
        dbname="learnspace_lms",
        user="postgres",
        password="Nasr@setup2"
    ) as conn:
        print("Connected to PostgreSQL successfully!")

except Exception as e:
    print("Database connection failed:")
    print(e)
