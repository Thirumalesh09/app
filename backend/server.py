from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
from passlib.context import CryptContext
import jwt


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# Security
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
security = HTTPBearer()
SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "military-hotel-secret-key-2025")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 1440  # 24 hours

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")


# Define Models
class MenuItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    name: str
    category: str  # "veg" or "non-veg"
    price: float
    available: bool = True

class MenuItemCreate(BaseModel):
    name: str
    category: str
    price: float
    available: bool = True

class BillItem(BaseModel):
    item_id: str
    item_name: str
    category: str
    price: float
    quantity: int
    total: float

class Bill(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    bill_number: str
    items: List[BillItem]
    subtotal: float
    gst_amount: float
    gst_percentage: float
    total: float
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    payment_method: Optional[str] = "cash"

class BillCreate(BaseModel):
    items: List[BillItem]
    subtotal: float
    gst_amount: float
    gst_percentage: float
    total: float
    payment_method: Optional[str] = "cash"

class LoginRequest(BaseModel):
    username: str
    password: str

class LoginResponse(BaseModel):
    access_token: str
    token_type: str
    username: str

class DailyRecord(BaseModel):
    model_config = ConfigDict(extra="ignore")
    
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    date: str  # YYYY-MM-DD format
    total_bills: int
    total_revenue: float
    total_items_sold: int
    category_breakdown: dict  # {"veg": count, "non-veg": count}
    top_selling_items: List[dict]  # [{"name": str, "quantity": int}]
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

# Auth functions
def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    try:
        token = credentials.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username = payload.get("sub")
        if username is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
        return username
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.JWTError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

async def init_owner():
    # Check if owner exists
    owner = await db.owners.find_one({"username": "owner"})
    if not owner:
        # Create default owner account
        hashed_password = pwd_context.hash("owner123")
        await db.owners.insert_one({
            "id": str(uuid.uuid4()),
            "username": "owner",
            "password": hashed_password,
            "role": "owner"
        })

# Auth endpoints
@api_router.post("/auth/login", response_model=LoginResponse)
async def login(request: LoginRequest):
    owner = await db.owners.find_one({"username": request.username})
    if not owner or not pwd_context.verify(request.password, owner["password"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    
    access_token = create_access_token(data={"sub": request.username, "role": owner["role"]})
    return LoginResponse(
        access_token=access_token,
        token_type="bearer",
        username=request.username
    )

@api_router.get("/auth/verify")
async def verify_auth(username: str = Depends(verify_token)):
    return {"username": username, "authenticated": True}

# Menu endpoints
@api_router.get("/menu", response_model=List[MenuItem])
async def get_menu():
    menu_items = await db.menu_items.find({}, {"_id": 0}).to_list(1000)
    return menu_items

@api_router.post("/menu", response_model=MenuItem)
async def create_menu_item(input: MenuItemCreate, username: str = Depends(verify_token)):
    menu_item = MenuItem(**input.model_dump())
    doc = menu_item.model_dump()
    await db.menu_items.insert_one(doc)
    return menu_item

@api_router.delete("/menu/{item_id}")
async def delete_menu_item(item_id: str, username: str = Depends(verify_token)):
    result = await db.menu_items.delete_one({"id": item_id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Menu item not found")
    return {"message": "Menu item deleted successfully"}

# Bill endpoints
@api_router.post("/bills", response_model=Bill)
async def create_bill(input: BillCreate):
    # Generate bill number
    bill_count = await db.bills.count_documents({}) + 1
    bill_number = f"BILL{bill_count:05d}"
    
    bill_dict = input.model_dump()
    bill_dict['bill_number'] = bill_number
    bill_obj = Bill(**bill_dict)
    
    # Convert to dict and serialize datetime
    doc = bill_obj.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    
    await db.bills.insert_one(doc)
    return bill_obj

@api_router.get("/bills", response_model=List[Bill])
async def get_bills(username: str = Depends(verify_token)):
    bills = await db.bills.find({}, {"_id": 0}).sort("timestamp", -1).to_list(1000)
    
    # Convert ISO string timestamps back to datetime objects
    for bill in bills:
        if isinstance(bill['timestamp'], str):
            bill['timestamp'] = datetime.fromisoformat(bill['timestamp'])
    
    return bills

@api_router.get("/bills/{bill_id}", response_model=Bill)
async def get_bill(bill_id: str, username: str = Depends(verify_token)):
    bill = await db.bills.find_one({"id": bill_id}, {"_id": 0})
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")
    
    if isinstance(bill['timestamp'], str):
        bill['timestamp'] = datetime.fromisoformat(bill['timestamp'])
    
    return bill

@api_router.get("/stats")
async def get_stats(username: str = Depends(verify_token)):
    total_bills = await db.bills.count_documents({})
    
    # Calculate total revenue
    bills = await db.bills.find({}, {"_id": 0}).to_list(10000)
    total_revenue = sum(bill.get('total', 0) for bill in bills)
    
    # Today's revenue
    today_start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_bills = [bill for bill in bills if isinstance(bill.get('timestamp'), str) and datetime.fromisoformat(bill['timestamp']) >= today_start]
    today_revenue = sum(bill.get('total', 0) for bill in today_bills)
    
    return {
        "total_bills": total_bills,
        "total_revenue": round(total_revenue, 2),
        "today_bills": len(today_bills),
        "today_revenue": round(today_revenue, 2)
    }

# Daily Records endpoints
@api_router.post("/daily-records/generate")
async def generate_daily_record(date: Optional[str] = None, username: str = Depends(verify_token)):
    # Use provided date or today
    if date:
        target_date = datetime.strptime(date, "%Y-%m-%d").date()
    else:
        target_date = datetime.now(timezone.utc).date()
    
    date_str = target_date.strftime("%Y-%m-%d")
    
    # Check if record already exists
    existing = await db.daily_records.find_one({"date": date_str})
    if existing:
        return {"message": "Record already exists for this date", "record_id": existing["id"]}
    
    # Get all bills for the date
    start_time = datetime.combine(target_date, datetime.min.time()).replace(tzinfo=timezone.utc)
    end_time = datetime.combine(target_date, datetime.max.time()).replace(tzinfo=timezone.utc)
    
    bills = await db.bills.find({}, {"_id": 0}).to_list(10000)
    day_bills = [
        bill for bill in bills 
        if isinstance(bill.get('timestamp'), str) and 
        start_time <= datetime.fromisoformat(bill['timestamp']) <= end_time
    ]
    
    if not day_bills:
        return {"message": "No bills found for this date"}
    
    # Calculate statistics
    total_bills = len(day_bills)
    total_revenue = sum(bill.get('total', 0) for bill in day_bills)
    
    # Count items and categories
    item_counts = {}
    category_counts = {"veg": 0, "non-veg": 0}
    total_items = 0
    
    for bill in day_bills:
        for item in bill.get('items', []):
            item_name = item.get('item_name')
            quantity = item.get('quantity', 0)
            category = item.get('category')
            
            total_items += quantity
            
            if item_name in item_counts:
                item_counts[item_name] += quantity
            else:
                item_counts[item_name] = quantity
            
            if category in category_counts:
                category_counts[category] += quantity
    
    # Get top 5 selling items
    top_items = sorted(item_counts.items(), key=lambda x: x[1], reverse=True)[:5]
    top_selling_items = [{"name": name, "quantity": qty} for name, qty in top_items]
    
    # Create daily record
    record = DailyRecord(
        date=date_str,
        total_bills=total_bills,
        total_revenue=round(total_revenue, 2),
        total_items_sold=total_items,
        category_breakdown=category_counts,
        top_selling_items=top_selling_items
    )
    
    doc = record.model_dump()
    doc['timestamp'] = doc['timestamp'].isoformat()
    
    await db.daily_records.insert_one(doc)
    return {"message": "Daily record generated successfully", "record": record}

@api_router.get("/daily-records", response_model=List[DailyRecord])
async def get_daily_records(username: str = Depends(verify_token)):
    records = await db.daily_records.find({}, {"_id": 0}).sort("date", -1).to_list(1000)
    
    # Convert ISO string timestamps back to datetime objects
    for record in records:
        if isinstance(record.get('timestamp'), str):
            record['timestamp'] = datetime.fromisoformat(record['timestamp'])
    
    return records

@api_router.get("/daily-records/{date}")
async def get_daily_record_by_date(date: str, username: str = Depends(verify_token)):
    record = await db.daily_records.find_one({"date": date}, {"_id": 0})
    if not record:
        raise HTTPException(status_code=404, detail="Record not found for this date")
    
    if isinstance(record.get('timestamp'), str):
        record['timestamp'] = datetime.fromisoformat(record['timestamp'])
    
    return record

# Seed initial menu data
@api_router.post("/seed-menu")
async def seed_menu():
    # Check if menu already has items
    existing = await db.menu_items.count_documents({})
    if existing > 0:
        return {"message": "Menu already seeded"}
    
    sample_menu = [
        {"id": str(uuid.uuid4()), "name": "Idli", "category": "veg", "price": 40, "available": True},
        {"id": str(uuid.uuid4()), "name": "Dosa", "category": "veg", "price": 50, "available": True},
        {"id": str(uuid.uuid4()), "name": "Vada", "category": "veg", "price": 30, "available": True},
        {"id": str(uuid.uuid4()), "name": "Upma", "category": "veg", "price": 35, "available": True},
        {"id": str(uuid.uuid4()), "name": "Poori Bhaji", "category": "veg", "price": 45, "available": True},
        {"id": str(uuid.uuid4()), "name": "Paneer Butter Masala", "category": "veg", "price": 120, "available": True},
        {"id": str(uuid.uuid4()), "name": "Dal Fry", "category": "veg", "price": 80, "available": True},
        {"id": str(uuid.uuid4()), "name": "Veg Biryani", "category": "veg", "price": 110, "available": True},
        {"id": str(uuid.uuid4()), "name": "Chicken Curry", "category": "non-veg", "price": 150, "available": True},
        {"id": str(uuid.uuid4()), "name": "Mutton Biryani", "category": "non-veg", "price": 200, "available": True},
        {"id": str(uuid.uuid4()), "name": "Fish Fry", "category": "non-veg", "price": 180, "available": True},
        {"id": str(uuid.uuid4()), "name": "Chicken 65", "category": "non-veg", "price": 140, "available": True},
        {"id": str(uuid.uuid4()), "name": "Egg Curry", "category": "non-veg", "price": 90, "available": True},
        {"id": str(uuid.uuid4()), "name": "Tandoori Chicken", "category": "non-veg", "price": 220, "available": True},
    ]
    
    await db.menu_items.insert_many(sample_menu)
    return {"message": f"Seeded {len(sample_menu)} menu items"}

# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("startup")
async def startup_event():
    await init_owner()

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()