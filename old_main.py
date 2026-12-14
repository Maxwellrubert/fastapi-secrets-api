from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from pprint import pprint

app = FastAPI()

class SecretInput(BaseModel):
    content: str

# Temporary fake database
secrets = [
    {"id": 1, "content": "I still check under my bed sometimes."},
    {"id": 2, "content": "I broke the office coffee machine and blamed the intern."},
    {"id": 3, "content": "I still check under my bed sometimes."},
    {"id": 4, "content": "I still check under my bed sometimes."},
    {"id": 5, "content": "I still check under my bed sometimes."},
]

@app.get("/")
def home():
    return {"message": "Welcome to Secrets Vault"}

@app.get("/secrets")
def get_all_secrets():
    return secrets

@app.get("/secrets/{id}")
def get_secret(id: int):
    for secret in secrets:
        if secret['id'] == id:
            return secret
    raise HTTPException(status_code=404, detail="Secret not found.")
    
@app.post("/secrets", status_code=201)
def create_secret(secret: SecretInput):
    new_id = secrets[-1]["id"] + 1 if secrets else 1
    new_secret = {"id": new_id, "content": secret.content}
    secrets.append(new_secret)
    pprint(secrets)
    return new_secret

@app.put("/secrets/{id}", status_code=200)
def update_secret(id: int, new_secret: SecretInput):
    for secret in secrets:
        if secret["id"] == id:
            secret["content"] = new_secret.content
            return secret
    raise HTTPException(status_code=404, detail="Secret not found")

@app.delete("/secrets/{id}", status_code=200)
def delete_secret(id:int):
    for secret in secrets:
        if secret["id"] == id:
            secrets.remove(secret)
            return {"message": "Secret deleted"}
    raise HTTPException(status_code=404, detail="Secret not found")

