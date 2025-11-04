from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone


ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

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

# Menu endpoints
@api_router.get("/menu", response_model=List[MenuItem])
async def get_menu():
    menu_items = await db.menu_items.find({}, {"_id": 0}).to_list(1000)
    return menu_items

@api_router.post("/menu", response_model=MenuItem)
async def create_menu_item(input: MenuItemCreate):
    menu_item = MenuItem(**input.model_dump())
    doc = menu_item.model_dump()
    await db.menu_items.insert_one(doc)
    return menu_item

@api_router.delete("/menu/{item_id}")
async def delete_menu_item(item_id: str):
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
async def get_bills():
    bills = await db.bills.find({}, {"_id": 0}).sort("timestamp", -1).to_list(1000)
    
    # Convert ISO string timestamps back to datetime objects
    for bill in bills:
        if isinstance(bill['timestamp'], str):
            bill['timestamp'] = datetime.fromisoformat(bill['timestamp'])
    
    return bills

@api_router.get("/bills/{bill_id}", response_model=Bill)
async def get_bill(bill_id: str):
    bill = await db.bills.find_one({"id": bill_id}, {"_id": 0})
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")
    
    if isinstance(bill['timestamp'], str):
        bill['timestamp'] = datetime.fromisoformat(bill['timestamp'])
    
    return bill

@api_router.get("/stats")
async def get_stats():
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

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()