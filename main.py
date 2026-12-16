#ORM Model - After Auth - After Google OAuth

import os
from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Depends, Request
from sqlmodel import SQLModel, Field, Session, create_engine, select
from database import create_db_and_tables, get_session
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from auth import create_access_token, decode_access_token, hash_password, verify_password
from starlette.middleware.sessions import SessionMiddleware #G-OAuth
from authlib.integrations.starlette_client import OAuth
from auth import SECRET_KEY

load_dotenv()

engine = create_engine(os.getenv("DATABASE_ORM_URL"))

class Secret(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    content: str
    user_id: int = Field(foreign_key="user.id")

class SecretPublic(SQLModel):
    id: int
    content: str

class SecretInput(SQLModel):
    secret: str  # Keeps request and response field names consistent

class User(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True)
    hashed_password: str | None = None

class UserInput(SQLModel):
    email: str
    password: str

create_db_and_tables()

app = FastAPI()

# Required by Authlib to store temporary OAuth state during the redirect
app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

oauth = OAuth()
oauth.register(
    name="google",
    client_id=os.getenv("GOOGLE_CLIENT_ID"),
    client_secret=os.getenv("GOOGLE_CLIENT_SECRET"),
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": "openid email profile"},
)

security = HTTPBearer()

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    session: Session = Depends(get_session),
) -> User:
    user_id = decode_access_token(credentials.credentials)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")

    user = session.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    return user

@app.post("/register", status_code=201)
def register(user: UserInput, session: Session = Depends(get_session)):
    # 1. Check if email is already taken
    existing = session.exec(select(User).where(User.email == user.email)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    db_user = User(
        email=user.email,
        hashed_password=hash_password(user.password),
    )
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return {"id": db_user.id, "email": db_user.email}

@app.post("/login")
def login(user: UserInput, session: Session = Depends(get_session)):
    db_user = session.exec(select(User).where(User.email == user.email)).first()
    if not db_user:
        raise HTTPException(status_code=400, detail="User doesn't exist, try registering to begin with")
    if not verify_password(user.password, db_user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid Credentials")

    token = create_access_token(db_user.id)
    return {"access_token": token, "token_type": "bearer"}
    
@app.get("/secrets", response_model=list[SecretPublic])
def get_all_secrets(session: Session = Depends(get_session)):
    statement = select(Secret).order_by(Secret.id)
    return session.exec(statement).all()

@app.get("/secrets/{id}", response_model=SecretPublic)
def get_secret(id: int, session: Session = Depends(get_session)):
    db_secret = session.get(Secret, id)
    if db_secret is None:
        raise HTTPException(status_code=404, detail="Secret not found")
    return db_secret

@app.post("/secrets", response_model=SecretPublic, status_code=201)
def create_secret(secret: SecretInput, session: Session = Depends(get_session), current_user: User = Depends(get_current_user),):
    new_secret = Secret(content=secret.secret, user_id=current_user.id)
    session.add(new_secret)
    session.commit()
    session.refresh(new_secret)  # Pulls the generated `id` back from Postgres
    return new_secret

@app.put("/secrets/{id}", response_model=SecretPublic)
def update_secret(id: int, payload: SecretInput, session: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    db_secret = session.get(Secret, id)
    if db_secret is None:
        raise HTTPException(status_code=404, detail="Secret not found")
    if db_secret.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can edit only your secret")
    db_secret.content = payload.secret
    session.add(db_secret)
    session.commit()
    session.refresh(db_secret)
    return db_secret
        
@app.delete("/secrets/{id}")
def delete_secret(id: int, session: Session = Depends(get_session), current_user: User = Depends(get_current_user)):
    db_secret = session.get(Secret, id)
    if db_secret is None:
        raise HTTPException(status_code=404, detail="Secret not found")
    if db_secret.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="You can delete only your secret")
    session.delete(db_secret)
    session.commit()
    return {"message": "Secret deleted"}

# Google OAuth
@app.get("/auth/google")
async def login_with_google(request: Request):
    # Builds "http://127.0.0.1:8000/auth/google/callback" from the function name below
    redirect_uri = request.url_for("google_callback")
    return await oauth.google.authorize_redirect(request, redirect_uri)

@app.get("/auth/google/callback")
async def google_callback(request: Request, session: Session = Depends(get_session)):
    # 1. Exchange the code from Google for tokens + user profile
    token = await oauth.google.authorize_access_token(request)
    user_info = token.get("userinfo")
    if not user_info or not user_info.get("email"):
        raise HTTPException(status_code=400, detail="Could not retrieve email from Google")

    email = user_info["email"]

    # 2. Find existing user or create a new passwordless user
    db_user = session.exec(select(User).where(User.email == email)).first()
    if db_user is None:
        db_user = User(email=email, hashed_password="google")
        session.add(db_user)
        session.commit()
        session.refresh(db_user)

    # 3. Issue the same JWT used by /login
    access_token = create_access_token(db_user.id)
    return {"access_token": access_token, "token_type": "bearer"}

"""
GET /secrets/{id}: Call session.get(Secret, id). If it is None, raise 404; otherwise return it.
PUT /secrets/{id}: Fetch the row with session.get(Secret, id). If None, raise 404. Update db_secret.secret = payload.secret, then session.add(db_secret), session.commit(), session.refresh(db_secret), and return db_secret.
DELETE /secrets/{id}: Fetch the row with session.get(Secret, id). If None, raise 404. Call session.delete(db_secret), then session.commit(), and return {"message": "Secret deleted"}.

{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiIxIiwiZXhwIjoxNzk3MjQwNTM0fQ.dKCK45WM6F3X-uKD7HFgZIX-F7-oWvftc5xCHH1if60",
  "token_type": "bearer"
}

"""
