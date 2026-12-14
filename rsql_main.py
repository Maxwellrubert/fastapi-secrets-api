#Raw SQL version

import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Depends
from pydantic import BaseModel
from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

load_dotenv()

pool = ConnectionPool(
    conninfo=os.getenv("DATABASE_URL"),
    kwargs={"row_factory": dict_row},  # Returns rows as dicts instead of tuples
)

app = FastAPI()

class SecretInput(BaseModel):
    content: str

def get_db():
    with pool.connection() as conn:
        yield conn

@app.get("/secrets")
def get_all_secrets(conn: Connection = Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute("SELECT id, secret FROM secrets ORDER BY id;")
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Secret not found")
        return cur.fetchall()

@app.get("/secrets/{id}")
def get_secret(id: int, conn: Connection = Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM secrets WHERE id = %s", (id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Secret not found")
        return cur.fetchone()

@app.post("/secrets", status_code=201)
def create_secret(secret: SecretInput, conn: Connection = Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO secrets (secret) VALUES (%s) RETURNING *",
            (secret.content,),
        )
        new_secret = cur.fetchone()
    conn.commit()
    return new_secret

@app.put("/secrets/{id}")
def update_secret(id: int, secret:SecretInput, conn: Connection = Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE secrets SET secret = %s WHERE id = %s RETURNING *", (secret.content, id)
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Secret not found")
        new_secret = cur.fetchone()
    conn.commit()
    return new_secret

@app.delete("/secrets/{id}")
def delete_secret(id: int, conn: Connection = Depends(get_db)):
    with conn.cursor() as cur:
        cur.execute(
            "DELETE FROM secrets WHERE id = %s", (id,)
        )
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Secret not found")
    conn.commit()
    return {"message": "Secret deleted"}