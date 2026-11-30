import os
from getpass import getpass
from pathlib import Path
from dotenv import load_dotenv
import psycopg
from flask import Flask
from flask_bcrypt import Bcrypt

load_dotenv(Path(__file__).with_name(".env"))
config = {"host": os.getenv("DB_HOST","localhost"), "port": int(os.getenv("DB_PORT","5432")), "dbname": os.getenv("DB_NAME","learnspace_lms"), "user": os.getenv("DB_USER","postgres"), "password": os.getenv("DB_PASSWORD")}
email=input("Super Admin email: ").strip().lower()
name=input("Super Admin name: ").strip()
password=getpass("Super Admin password (min 12 characters): ")
if not email or not name or len(password)<12:
    raise SystemExit("Valid name/email and password of at least 12 characters required.")
hashed=Bcrypt(Flask(__name__)).generate_password_hash(password).decode("utf-8")
with psycopg.connect(**config) as conn:
    with conn.cursor() as cur:
        cur.execute("""INSERT INTO users (name,email,password_hash,role,school_id)
        VALUES (%s,%s,%s,'super_admin',NULL)
        ON CONFLICT (email) DO UPDATE SET password_hash=EXCLUDED.password_hash, role='super_admin', school_id=NULL
        RETURNING id,name,email,role""",(name,email,hashed))
        print("Super Admin account ready:",cur.fetchone())
