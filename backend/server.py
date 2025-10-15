from fastapi import FastAPI, APIRouter, HTTPException, Depends, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import socketio
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict, EmailStr
from typing import List, Optional
import uuid
from datetime import datetime, timezone, timedelta
from passlib.context import CryptContext
from jose import JWTError, jwt

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Security
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'your-secret-key-change-in-production')
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 30
security = HTTPBearer()

# Socket.IO setup
sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins='*',
    logger=True,
    engineio_logger=True
)

app = FastAPI()
api_router = APIRouter(prefix="/api")

# Models
class User(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    email: EmailStr
    name: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    name: str

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: User

class Category(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    name: str
    icon: str
    color: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class CategoryCreate(BaseModel):
    name: str
    icon: str
    color: str

class Expense(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    amount: float
    category: str
    date: datetime
    description: Optional[str] = ""
    is_recurring: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ExpenseCreate(BaseModel):
    title: str
    amount: float
    category: str
    date: datetime
    description: Optional[str] = ""
    is_recurring: bool = False

class ExpenseUpdate(BaseModel):
    title: Optional[str] = None
    amount: Optional[float] = None
    category: Optional[str] = None
    date: Optional[datetime] = None
    description: Optional[str] = None
    is_recurring: Optional[bool] = None

class Income(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    title: str
    amount: float
    source: str
    date: datetime
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class IncomeCreate(BaseModel):
    title: str
    amount: float
    source: str
    date: datetime

class Budget(BaseModel):
    model_config = ConfigDict(extra="ignore")
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str
    category: str
    monthly_limit: float
    month: str  # Format: YYYY-MM
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class BudgetCreate(BaseModel):
    category: str
    monthly_limit: float
    month: str

# Helper Functions
def verify_password(plain_password, hashed_password):
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password):
    return pwd_context.hash(password)

def create_access_token(data: dict):
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    except JWTError:
        raise HTTPException(status_code=401, detail="Invalid authentication credentials")
    
    user = await db.users.find_one({"id": user_id}, {"_id": 0})
    if user is None:
        raise HTTPException(status_code=401, detail="User not found")
    if isinstance(user.get('created_at'), str):
        user['created_at'] = datetime.fromisoformat(user['created_at'])
    return User(**user)

# Auth Routes
@api_router.post("/auth/signup", response_model=Token)
async def signup(user_data: UserCreate):
    # Check if user exists
    existing_user = await db.users.find_one({"email": user_data.email})
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Create user
    hashed_password = get_password_hash(user_data.password)
    user = User(email=user_data.email, name=user_data.name)
    
    user_doc = user.model_dump()
    user_doc['created_at'] = user_doc['created_at'].isoformat()
    user_doc['password'] = hashed_password
    
    await db.users.insert_one(user_doc)
    
    # Create default categories for new user
    default_categories = [
        {"name": "Food & Dining", "icon": "utensils", "color": "#10b981"},
        {"name": "Shopping", "icon": "shopping-bag", "color": "#f59e0b"},
        {"name": "Transportation", "icon": "car", "color": "#3b82f6"},
        {"name": "Entertainment", "icon": "film", "color": "#8b5cf6"},
        {"name": "Healthcare", "icon": "heart", "color": "#ef4444"},
        {"name": "Bills & Utilities", "icon": "zap", "color": "#06b6d4"},
    ]
    
    for cat_data in default_categories:
        category = Category(user_id=user.id, **cat_data)
        cat_doc = category.model_dump()
        cat_doc['created_at'] = cat_doc['created_at'].isoformat()
        await db.categories.insert_one(cat_doc)
    
    # Create access token
    access_token = create_access_token(data={"sub": user.id})
    
    return Token(access_token=access_token, token_type="bearer", user=user)

@api_router.post("/auth/login", response_model=Token)
async def login(credentials: UserLogin):
    user_doc = await db.users.find_one({"email": credentials.email}, {"_id": 0})
    if not user_doc:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if not verify_password(credentials.password, user_doc['password']):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    if isinstance(user_doc.get('created_at'), str):
        user_doc['created_at'] = datetime.fromisoformat(user_doc['created_at'])
    
    user = User(**{k: v for k, v in user_doc.items() if k != 'password'})
    access_token = create_access_token(data={"sub": user.id})
    
    return Token(access_token=access_token, token_type="bearer", user=user)

@api_router.get("/auth/me", response_model=User)
async def get_me(current_user: User = Depends(get_current_user)):
    return current_user

# Category Routes
@api_router.get("/categories", response_model=List[Category])
async def get_categories(current_user: User = Depends(get_current_user)):
    categories = await db.categories.find({"user_id": current_user.id}, {"_id": 0}).to_list(1000)
    for cat in categories:
        if isinstance(cat.get('created_at'), str):
            cat['created_at'] = datetime.fromisoformat(cat['created_at'])
    return categories

@api_router.post("/categories", response_model=Category)
async def create_category(category_data: CategoryCreate, current_user: User = Depends(get_current_user)):
    category = Category(user_id=current_user.id, **category_data.model_dump())
    cat_doc = category.model_dump()
    cat_doc['created_at'] = cat_doc['created_at'].isoformat()
    await db.categories.insert_one(cat_doc)
    return category

# Expense Routes
@api_router.get("/expenses", response_model=List[Expense])
async def get_expenses(current_user: User = Depends(get_current_user)):
    expenses = await db.expenses.find({"user_id": current_user.id}, {"_id": 0}).sort("date", -1).to_list(1000)
    for exp in expenses:
        if isinstance(exp.get('created_at'), str):
            exp['created_at'] = datetime.fromisoformat(exp['created_at'])
        if isinstance(exp.get('date'), str):
            exp['date'] = datetime.fromisoformat(exp['date'])
    return expenses

@api_router.post("/expenses", response_model=Expense)
async def create_expense(expense_data: ExpenseCreate, current_user: User = Depends(get_current_user)):
    expense = Expense(user_id=current_user.id, **expense_data.model_dump())
    exp_doc = expense.model_dump()
    exp_doc['created_at'] = exp_doc['created_at'].isoformat()
    exp_doc['date'] = exp_doc['date'].isoformat()
    await db.expenses.insert_one(exp_doc)
    
    # Emit real-time update
    await sio.emit('expense_added', expense.model_dump(mode='json'), room=current_user.id)
    
    return expense

@api_router.put("/expenses/{expense_id}", response_model=Expense)
async def update_expense(expense_id: str, expense_data: ExpenseUpdate, current_user: User = Depends(get_current_user)):
    expense_doc = await db.expenses.find_one({"id": expense_id, "user_id": current_user.id}, {"_id": 0})
    if not expense_doc:
        raise HTTPException(status_code=404, detail="Expense not found")
    
    update_data = {k: v for k, v in expense_data.model_dump().items() if v is not None}
    if update_data:
        for key, value in update_data.items():
            if isinstance(value, datetime):
                expense_doc[key] = value.isoformat()
            else:
                expense_doc[key] = value
        await db.expenses.update_one({"id": expense_id}, {"$set": update_data})
    
    if isinstance(expense_doc.get('created_at'), str):
        expense_doc['created_at'] = datetime.fromisoformat(expense_doc['created_at'])
    if isinstance(expense_doc.get('date'), str):
        expense_doc['date'] = datetime.fromisoformat(expense_doc['date'])
    
    updated_expense = Expense(**expense_doc)
    await sio.emit('expense_updated', updated_expense.model_dump(mode='json'), room=current_user.id)
    
    return updated_expense

@api_router.delete("/expenses/{expense_id}")
async def delete_expense(expense_id: str, current_user: User = Depends(get_current_user)):
    result = await db.expenses.delete_one({"id": expense_id, "user_id": current_user.id})
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Expense not found")
    
    await sio.emit('expense_deleted', {"id": expense_id}, room=current_user.id)
    return {"message": "Expense deleted successfully"}

# Income Routes
@api_router.get("/income", response_model=List[Income])
async def get_income(current_user: User = Depends(get_current_user)):
    income_records = await db.income.find({"user_id": current_user.id}, {"_id": 0}).sort("date", -1).to_list(1000)
    for inc in income_records:
        if isinstance(inc.get('created_at'), str):
            inc['created_at'] = datetime.fromisoformat(inc['created_at'])
        if isinstance(inc.get('date'), str):
            inc['date'] = datetime.fromisoformat(inc['date'])
    return income_records

@api_router.post("/income", response_model=Income)
async def create_income(income_data: IncomeCreate, current_user: User = Depends(get_current_user)):
    income = Income(user_id=current_user.id, **income_data.model_dump())
    inc_doc = income.model_dump()
    inc_doc['created_at'] = inc_doc['created_at'].isoformat()
    inc_doc['date'] = inc_doc['date'].isoformat()
    await db.income.insert_one(inc_doc)
    
    await sio.emit('income_added', income.model_dump(mode='json'), room=current_user.id)
    return income

# Budget Routes
@api_router.get("/budgets", response_model=List[Budget])
async def get_budgets(current_user: User = Depends(get_current_user)):
    budgets = await db.budgets.find({"user_id": current_user.id}, {"_id": 0}).to_list(1000)
    for budget in budgets:
        if isinstance(budget.get('created_at'), str):
            budget['created_at'] = datetime.fromisoformat(budget['created_at'])
    return budgets

@api_router.post("/budgets", response_model=Budget)
async def create_budget(budget_data: BudgetCreate, current_user: User = Depends(get_current_user)):
    # Check if budget already exists for category and month
    existing = await db.budgets.find_one({
        "user_id": current_user.id,
        "category": budget_data.category,
        "month": budget_data.month
    })
    if existing:
        raise HTTPException(status_code=400, detail="Budget already exists for this category and month")
    
    budget = Budget(user_id=current_user.id, **budget_data.model_dump())
    budget_doc = budget.model_dump()
    budget_doc['created_at'] = budget_doc['created_at'].isoformat()
    await db.budgets.insert_one(budget_doc)
    
    await sio.emit('budget_updated', budget.model_dump(mode='json'), room=current_user.id)
    return budget

@api_router.put("/budgets/{budget_id}", response_model=Budget)
async def update_budget(budget_id: str, monthly_limit: float, current_user: User = Depends(get_current_user)):
    budget_doc = await db.budgets.find_one({"id": budget_id, "user_id": current_user.id}, {"_id": 0})
    if not budget_doc:
        raise HTTPException(status_code=404, detail="Budget not found")
    
    await db.budgets.update_one({"id": budget_id}, {"$set": {"monthly_limit": monthly_limit}})
    budget_doc['monthly_limit'] = monthly_limit
    
    if isinstance(budget_doc.get('created_at'), str):
        budget_doc['created_at'] = datetime.fromisoformat(budget_doc['created_at'])
    
    updated_budget = Budget(**budget_doc)
    await sio.emit('budget_updated', updated_budget.model_dump(mode='json'), room=current_user.id)
    return updated_budget

# Analytics Routes
@api_router.get("/analytics/dashboard")
async def get_dashboard_analytics(current_user: User = Depends(get_current_user)):
    # Get current month data
    now = datetime.now(timezone.utc)
    start_of_month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    
    # Total expenses this month
    expenses = await db.expenses.find({
        "user_id": current_user.id,
        "date": {"$gte": start_of_month.isoformat()}
    }, {"_id": 0}).to_list(1000)
    
    total_expenses = sum(exp['amount'] for exp in expenses)
    
    # Total income this month
    income_records = await db.income.find({
        "user_id": current_user.id,
        "date": {"$gte": start_of_month.isoformat()}
    }, {"_id": 0}).to_list(1000)
    
    total_income = sum(inc['amount'] for inc in income_records)
    
    # Category breakdown
    category_breakdown = {}
    for exp in expenses:
        cat = exp['category']
        category_breakdown[cat] = category_breakdown.get(cat, 0) + exp['amount']
    
    return {
        "total_income": total_income,
        "total_expenses": total_expenses,
        "net_savings": total_income - total_expenses,
        "category_breakdown": category_breakdown,
        "expense_count": len(expenses),
        "income_count": len(income_records)
    }

# Seed Data Route (for demo purposes)
@api_router.post("/seed-data")
async def seed_data(current_user: User = Depends(get_current_user)):
    # Check if user already has expenses
    existing_expenses = await db.expenses.find_one({"user_id": current_user.id})
    if existing_expenses:
        raise HTTPException(status_code=400, detail="User already has data")
    
    # Seed expenses for the last 3 months
    seed_expenses = [
        {"title": "Grocery Shopping", "amount": 2500, "category": "Food & Dining", "days_ago": 5, "description": "Monthly groceries"},
        {"title": "Restaurant Dinner", "amount": 1200, "category": "Food & Dining", "days_ago": 10, "description": "Family dinner"},
        {"title": "Online Shopping", "amount": 3500, "category": "Shopping", "days_ago": 15, "description": "New clothes"},
        {"title": "Uber Rides", "amount": 800, "category": "Transportation", "days_ago": 7, "description": "Weekly commute"},
        {"title": "Netflix Subscription", "amount": 649, "category": "Entertainment", "days_ago": 1, "description": "Monthly subscription"},
        {"title": "Electricity Bill", "amount": 1500, "category": "Bills & Utilities", "days_ago": 3, "description": "Monthly bill"},
        {"title": "Doctor Consultation", "amount": 1000, "category": "Healthcare", "days_ago": 20, "description": "Regular checkup"},
        {"title": "Petrol", "amount": 2000, "category": "Transportation", "days_ago": 12, "description": "Fuel"},
        {"title": "Movie Tickets", "amount": 600, "category": "Entertainment", "days_ago": 8, "description": "Weekend movie"},
        {"title": "Coffee Shop", "amount": 350, "category": "Food & Dining", "days_ago": 2, "description": "Morning coffee"},
    ]
    
    for exp_data in seed_expenses:
        date = datetime.now(timezone.utc) - timedelta(days=exp_data.pop('days_ago'))
        expense = Expense(user_id=current_user.id, date=date, is_recurring=False, **exp_data)
        exp_doc = expense.model_dump()
        exp_doc['created_at'] = exp_doc['created_at'].isoformat()
        exp_doc['date'] = exp_doc['date'].isoformat()
        await db.expenses.insert_one(exp_doc)
    
    # Seed income
    income = Income(
        user_id=current_user.id,
        title="Monthly Salary",
        amount=50000,
        source="Job",
        date=datetime.now(timezone.utc).replace(day=1)
    )
    inc_doc = income.model_dump()
    inc_doc['created_at'] = inc_doc['created_at'].isoformat()
    inc_doc['date'] = inc_doc['date'].isoformat()
    await db.income.insert_one(inc_doc)
    
    # Seed budgets
    current_month = datetime.now(timezone.utc).strftime("%Y-%m")
    budget_data = [
        {"category": "Food & Dining", "monthly_limit": 8000},
        {"category": "Shopping", "monthly_limit": 6000},
        {"category": "Transportation", "monthly_limit": 4500},
        {"category": "Entertainment", "monthly_limit": 3000},
        {"category": "Healthcare", "monthly_limit": 2000},
        {"category": "Bills & Utilities", "monthly_limit": 2500},
    ]
    
    for budget_info in budget_data:
        budget = Budget(user_id=current_user.id, month=current_month, **budget_info)
        budget_doc = budget.model_dump()
        budget_doc['created_at'] = budget_doc['created_at'].isoformat()
        await db.budgets.insert_one(budget_doc)
    
    return {"message": "Seed data created successfully"}

# Socket.IO Events
@sio.event
async def connect(sid, environ):
    print(f"Client connected: {sid}")

@sio.event
async def disconnect(sid):
    print(f"Client disconnected: {sid}")

@sio.event
async def join_room(sid, data):
    user_id = data.get('user_id')
    if user_id:
        sio.enter_room(sid, user_id)
        await sio.emit('joined', {'room': user_id}, room=sid)

# Include router
app.include_router(api_router)

# Mount Socket.IO
socket_app = socketio.ASGIApp(sio, app)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(socket_app, host="0.0.0.0", port=8001)