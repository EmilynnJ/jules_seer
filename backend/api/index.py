import os
import enum
import json
import asyncio
import stripe
from typing import Dict, List
from datetime import datetime, timedelta
from dotenv import load_dotenv
from fastapi import FastAPI, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect
from sqlalchemy import create_engine, Column, Integer, String, Enum, ForeignKey, Text, Float, DateTime, Boolean
from sqlalchemy.orm import sessionmaker, Session, relationship
from sqlalchemy.ext.declarative import declarative_base
from contextlib import asynccontextmanager
from clerk_sdk.clerk import Clerk
from clerk_sdk.session import Session as ClerkSession
from clerk_sdk.webhook import Webhook as ClerkWebhook
from pydantic import BaseModel

# Load environment variables from .env file
load_dotenv(dotenv_path='../../.env')

DATABASE_URL = os.getenv("DATABASE_URL")
CLERK_SECRET_KEY = os.getenv("CLERK_SECRET_KEY")
CLERK_WEBHOOK_SIGNING_SECRET = os.getenv("CLERK_WEBHOOK_SIGNING_SECRET")
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY")
STRIPE_WEBHOOK_SIGNING_SECRET = os.getenv("STRIPE_WEBHOOK_SIGNING_SECRET")

stripe.api_key = STRIPE_SECRET_KEY

if not DATABASE_URL: raise Exception("DATABASE_URL not set")
if not CLERK_SECRET_KEY: raise Exception("CLERK_SECRET_KEY not set")
if not STRIPE_SECRET_KEY: raise Exception("STRIPE_SECRET_KEY not set")
if not STRIPE_WEBHOOK_SIGNING_SECRET: raise Exception("STRIPE_WEBHOOK_SIGNING_SECRET not set")


clerk = Clerk(secret_key=CLERK_SECRET_KEY)

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class RoleEnum(str, enum.Enum):
    client = "client"
    reader = "reader"
    admin = "admin"

class SessionStatusEnum(str, enum.Enum):
    pending = "pending"
    active = "active"
    completed = "completed"
    rejected = "rejected"

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    clerk_id = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, index=True)
    email = Column(String, unique=True, index=True, nullable=False)
    role = Column(Enum(RoleEnum), nullable=False)

    reader_profile = relationship("ReaderProfile", back_populates="user", uselist=False)
    client_profile = relationship("ClientProfile", back_populates="user", uselist=False)
    orders = relationship("Order", back_populates="user")


class ReaderProfile(Base):
    __tablename__ = "reader_profiles"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    bio = Column(Text)
    per_minute_rate = Column(Float, default=1.0) # in dollars
    online = Column(Boolean, default=False)
    user = relationship("User", back_populates="reader_profile")

class ClientProfile(Base):
    __tablename__ = "client_profiles"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    balance = Column(Float, default=0.0)
    user = relationship("User", back_populates="client_profile")

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True, index=True)
    stripe_product_id = Column(String, unique=True, index=True, nullable=False)
    name = Column(String, index=True, nullable=False)
    description = Column(Text)
    price = Column(Float, nullable=False) # in cents
    image_url = Column(String)

class Order(Base):
    __tablename__ = "orders"
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    stripe_charge_id = Column(String, unique=True, nullable=False)
    total_amount = Column(Float, nullable=False)
    user = relationship("User", back_populates="orders")
    items = relationship("OrderItem", back_populates="order")

class OrderItem(Base):
    __tablename__ = "order_items"
    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    quantity = Column(Integer, nullable=False)
    order = relationship("Order", back_populates="items")
    product = relationship("Product")

class ReadingSession(Base):
    __tablename__ = "reading_sessions"
    id = Column(Integer, primary_key=True, index=True)
    room_id = Column(String, unique=True, index=True, nullable=False)
    reader_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    client_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    status = Column(Enum(SessionStatusEnum), default=SessionStatusEnum.pending)
    start_time = Column(DateTime)
    end_time = Column(DateTime)


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield

app = FastAPI(lifespan=lifespan)

class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, room_id: str):
        await websocket.accept()
        if room_id not in self.active_connections:
            self.active_connections[room_id] = []
        self.active_connections[room_id].append(websocket)

    def disconnect(self, websocket: WebSocket, room_id: str):
        if room_id in self.active_connections:
            self.active_connections[room_id].remove(websocket)

    async def broadcast(self, message: str, room_id: str, sender: WebSocket = None):
        for connection in self.active_connections.get(room_id, []):
            if connection != sender:
                await connection.send_text(message)

manager = ConnectionManager()

@app.websocket("/api/ws/{room_id}")
async def websocket_endpoint(websocket: WebSocket, room_id: str):
    await manager.connect(websocket, room_id)
    try:
        while True:
            data = await websocket.receive_text()
            await manager.broadcast(data, room_id, websocket)
    except WebSocketDisconnect:
        manager.disconnect(websocket, room_id)


async def billing_timer(session_id: int):
    db = SessionLocal()
    try:
        while True:
            await asyncio.sleep(60)

            session = db.query(ReadingSession).filter(ReadingSession.id == session_id).first()

            if not session or session.status != 'active':
                break

            reader = db.query(User).filter(User.id == session.reader_id).first()
            client = db.query(User).filter(User.id == session.client_id).first()

            if not reader or not client or not reader.reader_profile or not client.client_profile:
                break

            rate = reader.reader_profile.per_minute_rate

            if client.client_profile.balance >= rate:
                client.client_profile.balance -= rate
                db.commit()
            else:
                session.status = SessionStatusEnum.completed
                session.end_time = datetime.utcnow()
                db.commit()
                await manager.broadcast(json.dumps({"type": "end_session", "reason": "Insufficient funds"}), session.room_id)
                break
    finally:
        db.close()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# ... (dependencies remain the same)
async def get_base_url(request: Request) -> str:
    return str(request.base_url)

async def get_clerk_session(request: Request) -> ClerkSession:
    authorization = request.headers.get("Authorization")
    if not authorization:
        raise HTTPException(status_code=401, detail="Authorization header missing")

    try:
        token = authorization.split(" ")[1]
        session = await clerk.sessions.verify_token(token)
        return session
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")

async def get_current__user_from_db(db: Session = Depends(get_db), clerk_session: ClerkSession = Depends(get_clerk_session)) -> User:
    user = db.query(User).filter(User.clerk_id == clerk_session.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user

async def get_admin_user(current_user: User = Depends(get_current_user_from_db)) -> User:
    if current_user.role != RoleEnum.admin:
        raise HTTPException(status_code=403, detail="Not authorized")
    return current_user

# ... (webhooks remain the same)
@app.post("/api/webhooks/clerk")
async def clerk_webhook(request: Request, db: Session = Depends(get_db)):
    headers = request.headers
    payload = await request.body()

    try:
        wh = ClerkWebhook(CLERK_WEBHOOK_SIGNING_SECRET)
        evt = wh.verify(payload, headers)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Webhook verification failed: {e}")

    if evt["type"] == "user.created":
        user_data = evt["data"]
        clerk_id = user_data["id"]
        email = user_data["email_addresses"][0]["email_address"]
        name = f"{user_data.get('first_name', '')} {user_data.get('last_name', '')}".strip()
        role = RoleEnum.client # Default role

        db_user = db.query(User).filter(User.clerk_id == clerk_id).first()
        if db_user:
            return {"message": "User already exists"}

        new_user = User(clerk_id=clerk_id, name=name, email=email, role=role)
        db.add(new_user)

        new_client_profile = ClientProfile(user=new_user, balance=0.0)
        db.add(new_client_profile)

        db.commit()
        db.refresh(new_user)

        await clerk.users.update_user(user_id=clerk_id, public_metadata={'role': role.value})

        return {"message": "User created successfully"}

    return {"message": "Webhook received"}

@app.post("/api/webhooks/stripe")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    payload = await request.body()
    sig_header = request.headers.get('stripe-signature')

    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, STRIPE_WEBHOOK_SIGNING_SECRET
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except stripe.error.SignatureVerificationError as e:
        raise HTTPException(status_code=400, detail=str(e))

    if event['type'] == 'checkout.session.completed':
        session = event['data']['object']
        client_reference_id = session.get('client_reference_id')

        if not client_reference_id:
            raise HTTPException(status_code=400, detail="Client reference ID not found in checkout session")

        user = db.query(User).filter(User.clerk_id == client_reference_id).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")

        # Handle deposit
        if session.get('payment_intent') and not session.get('subscription'):
            if user.client_profile:
                amount_received = session['amount_total'] / 100
                user.client_profile.balance += amount_received
                db.commit()

        # Handle product purchase
        else:
            line_items = stripe.checkout.Session.list_line_items(session.id, limit=100)

            new_order = Order(
                user_id=user.id,
                stripe_charge_id=session.payment_intent,
                total_amount=session.amount_total / 100
            )
            db.add(new_order)
            db.commit()
            db.refresh(new_order)

            for item in line_items.data:
                stripe_product_id = item.price.product
                db_product = db.query(Product).filter(Product.stripe_product_id == stripe_product_id).first()
                if db_product:
                    new_order_item = OrderItem(
                        order_id=new_order.id,
                        product_id=db_product.id,
                        quantity=item.quantity
                    )
                    db.add(new_order_item)

            db.commit()


    return {"status": "success"}

# ... (deposit and checkout endpoints remain the same)
class DepositRequest(BaseModel):
    amount: int # in cents

@app.post("/api/client/deposit")
async def create_deposit_session(deposit: DepositRequest, current_user: User = Depends(get_current_user_from_db), base_url: str = Depends(get_base_url)):
    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[
                {
                    'price_data': {
                        'currency': 'usd',
                        'product_data': {
                            'name': 'SoulSeer Account Credit',
                        },
                        'unit_amount': deposit.amount,
                    },
                    'quantity': 1,
                },
            ],
            mode='payment',
            success_url=f'{base_url}dashboard/client?payment=success',
            cancel_url=f'{base_url}dashboard/client?payment=cancel',
            client_reference_id=current_user.clerk_id,
        )
        return {"id": checkout_session.id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/products")
def get_products(db: Session = Depends(get_db)):
    stripe_products = stripe.Product.list(active=True, expand=['data.default_price'])

    products = []
    for p in stripe_products.data:
        db_product = db.query(Product).filter(Product.stripe_product_id == p.id).first()
        if not db_product:
            db_product = Product(
                stripe_product_id=p.id,
                name=p.name,
                description=p.description,
                price=p.default_price.unit_amount,
                image_url=p.images[0] if p.images else None
            )
            db.add(db_product)
            db.commit()
            db.refresh(db_product)
        products.append(db_product)

    return products

class CheckoutRequest(BaseModel):
    product_id: int
    quantity: int

@app.post("/api/checkout")
async def create_checkout_session(checkout_req: CheckoutRequest, current_user: User = Depends(get_current_user_from_db), db: Session = Depends(get_db), base_url: str = Depends(get_base_url)):
    product = db.query(Product).filter(Product.id == checkout_req.product_id).first()
    if not product:
        raise HTTPException(status_code=404, detail="Product not found")

    try:
        checkout_session = stripe.checkout.Session.create(
            payment_method_types=['card'],
            line_items=[
                {
                    'price_data': {
                        'currency': 'usd',
                        'product_data': {
                            'name': product.name,
                            'images': [product.image_url] if product.image_url else [],
                        },
                        'unit_amount': int(product.price),
                    },
                    'quantity': checkout_req.quantity,
                },
            ],
            mode='payment',
            success_url=f'{base_url}shop?payment=success',
            cancel_url=f'{base_url}shop?payment=cancel',
            client_reference_id=current_user.clerk_id,
        )
        return {"id": checkout_session.id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/users/me")
def get_me(current_user: User = Depends(get_current_user_from_db)):
    return current_user

# ... (admin create reader endpoint remains the same)
class ReaderCreate(BaseModel):
    name: str
    email: str
    password: str

@app.post("/api/admin/readers")
async def create_reader(reader_in: ReaderCreate, db: Session = Depends(get_db), admin_user: User = Depends(get_admin_user)):
    try:
        role = RoleEnum.reader
        clerk_user = await clerk.users.create_user(
            first_name=reader_in.name.split(" ")[0],
            last_name=" ".join(reader_in.name.split(" ")[1:]),
            email_address=[reader_in.email],
            password=reader_in.password,
            public_metadata={'role': role.value}
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to create user in Clerk: {e}")

    new_user = User(
        clerk_id=clerk_user.id,
        name=reader_in.name,
        email=reader_in.email,
        role=role
    )
    db.add(new_user)

    new_reader_profile = ReaderProfile(user=new_user, bio="")
    db.add(new_reader_profile)

    db.commit()
    db.refresh(new_user)
    return new_user

@app.get("/api/readers/online")
def get_online_readers(db: Session = Depends(get_db)):
    online_readers = db.query(User).join(ReaderProfile).filter(ReaderProfile.online == True).all()
    return online_readers

class StatusRequest(BaseModel):
    online: bool

@app.put("/api/readers/status")
def set_reader_status(status: StatusRequest, current_user: User = Depends(get_current_user_from_db), db: Session = Depends(get_db)):
    if current_user.role != RoleEnum.reader:
        raise HTTPException(status_code=403, detail="Only readers can set their status")

    if not current_user.reader_profile:
        raise HTTPException(status_code=404, detail="Reader profile not found")

    current_user.reader_profile.online = status.online
    db.commit()
    return {"message": "Status updated"}

class ReadingRequest(BaseModel):
    reader_id: int

@app.post("/api/readings")
def request_reading(reading_req: ReadingRequest, current_user: User = Depends(get_current_user_from_db), db: Session = Depends(get_db)):
    reader = db.query(User).filter(User.id == reading_req.reader_id).first()
    if not reader or reader.role != RoleEnum.reader or not reader.reader_profile.online:
        raise HTTPException(status_code=400, detail="Reader is not available")

    room_id = f"reading_{reader.id}_{current_user.id}_{datetime.utcnow().timestamp()}"

    new_session = ReadingSession(
        room_id=room_id,
        reader_id=reader.id,
        client_id=current_user.id,
        status=SessionStatusEnum.pending
    )
    db.add(new_session)
    db.commit()
    db.refresh(new_session)

    return new_session

@app.get("/api/readings/{session_id}/status")
def get_reading_status(session_id: int, current_user: User = Depends(get_current_user_from_db), db: Session = Depends(get_db)):
    session = db.query(ReadingSession).filter(ReadingSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if current_user.id not in [session.client_id, session.reader_id]:
        raise HTTPException(status_code=403, detail="Not authorized")

    return session

class SessionActionRequest(BaseModel):
    action: str # "accept" or "reject"

class ReadingSessionResponse(BaseModel):
    id: int
    room_id: str
    reader_id: int
    client_id: int
    status: SessionStatusEnum
    start_time: datetime | None = None
    end_time: datetime | None = None

    class Config:
        orm_mode = True

@app.get("/api/readers/pending-sessions", response_model=List[ReadingSessionResponse])
def get_pending_sessions(current_user: User = Depends(get_current_user_from_db), db: Session = Depends(get_db)):
    if current_user.role != RoleEnum.reader:
        raise HTTPException(status_code=403, detail="Only readers can view pending sessions")

    sessions = db.query(ReadingSession).filter(
        ReadingSession.reader_id == current_user.id,
        ReadingSession.status == SessionStatusEnum.pending
    ).all()
    return sessions

@app.put("/api/readings/{session_id}/action")
def handle_session_action(session_id: int, action_req: SessionActionRequest, current_user: User = Depends(get_current_user_from_db), db: Session = Depends(get_db)):
    session = db.query(ReadingSession).filter(ReadingSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if current_user.id != session.reader_id:
        raise HTTPException(status_code=403, detail="Only the reader can perform this action")

    if action_req.action == "accept":
        session.status = SessionStatusEnum.active
        session.start_time = datetime.utcnow()
        # Start billing timer
        asyncio.create_task(billing_timer(session.id))
    elif action_req.action == "reject":
        session.status = SessionStatusEnum.rejected
    else:
        raise HTTPException(status_code=400, detail="Invalid action")

    db.commit()
    return {"status": session.status}


@app.get("/api/webrtc/ice-servers")
def get_ice_servers(current_user: User = Depends(get_current_user_from_db)):
    ice_servers_str = os.getenv("WEBRTC_ICE_SERVERS", "[]")
    ice_servers = json.loads(ice_servers_str)

    turn_server = {
        "urls": f"turn:{os.getenv('TURN_SERVERS')}",
        "username": os.getenv('TURN_USERNAME'),
        "credential": os.getenv('TURN_CREDENTIAL'),
    }
    ice_servers.append(turn_server)

    return ice_servers

@app.get("/api/health")
def read_root():
    return {"status": "ok"}
