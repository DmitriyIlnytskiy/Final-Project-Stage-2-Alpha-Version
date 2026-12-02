from pathlib import Path
from typing import List

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import HTMLResponse
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from auth import (
    create_access_token,
    get_current_user,
    get_password_hash,
    require_role,
    verify_password,
)
from database import Base, SessionLocal, engine, get_db
from models import (
    OrderPart,
    OrderService,
    Part,
    ServiceCategory,
    ServiceItem,
    User,
    Vehicle,
    WorkOrder,
)
from schemas import (
    AddOrderPart,
    AddOrderService,
    CategoryCreate,
    CategoryResponse,
    PartCreate,
    PartResponse,
    PartUpdate,
    ServiceCreate,
    ServiceResponse,
    ServiceUpdate,
    StaffCreate,
    Token,
    UserCreate,
    UserResponse,
    VehicleCreate,
    VehicleResponse,
    WorkOrderAssign,
    WorkOrderCreate,
    WorkOrderResponse,
    WorkOrderStatusUpdate,
)

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Vehicle Fleet & Service Hub API", version="1.0.0")

BASE_DIR = Path(__file__).parent
static_dir = BASE_DIR / "static"
static_dir.mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")


def seed_initial_catalog():
    db = SessionLocal()
    try:
        if db.query(ServiceCategory).count() == 0:
            maint = ServiceCategory(
                name="Maintenance & Diagnostics",
                description="Scheduled vehicle maintenance",
            )
            brakes = ServiceCategory(
                name="Brakes & Suspension",
                description="Brake pads, rotors, shocks, alignment",
            )
            engine = ServiceCategory(
                name="Engine & Electrical",
                description="Timing, ignition, battery, alternator",
            )
            db.add_all([maint, brakes, engine])
            db.commit()
            for c in (maint, brakes, engine):
                db.refresh(c)

            sub_cat = ServiceCategory(
                name="Engine & Fluids",
                description="Oil, filters, and fluids",
                parent_id=maint.id,
            )
            db.add(sub_cat)
            db.commit()
            db.refresh(sub_cat)

            db.add_all([
                ServiceItem(
                    title="Full Synthetic Oil & Filter Change",
                    category_id=sub_cat.id,
                    base_price=45.0,
                ),
                ServiceItem(
                    title="OBD-II Computer Diagnostics",
                    category_id=maint.id,
                    base_price=30.0,
                ),
                ServiceItem(
                    title="Front Brake Pads & Rotors Replacement",
                    category_id=brakes.id,
                    base_price=85.0,
                ),
                ServiceItem(
                    title="4-Wheel Alignment & Balancing",
                    category_id=brakes.id,
                    base_price=55.0,
                ),
                ServiceItem(
                    title="Spark Plugs & Ignition Coil Service",
                    category_id=engine.id,
                    base_price=65.0,
                ),
                ServiceItem(
                    title="Coolant Flush & Thermostat Check",
                    category_id=sub_cat.id,
                    base_price=50.0,
                ),
                ServiceItem(
                    title="Timing Belt & Water Pump Replacement",
                    category_id=engine.id,
                    base_price=220.0,
                ),
                ServiceItem(
                    title="Battery & Alternator Load Test",
                    category_id=engine.id,
                    base_price=25.0,
                ),
            ])
            db.add_all([
                Part(part_code="FLT-OIL-01", name="OEM Oil Filter", price=12.5, stock_quantity=25),
                Part(part_code="OIL-5W40-4L", name="Synthetic Motor Oil 5W-40 (4L)", price=38.0, stock_quantity=15),
                Part(part_code="BRK-PAD-FR", name="Ceramic Front Brake Pads", price=48.0, stock_quantity=12),
                Part(part_code="SPK-IRID-4", name="Iridium Spark Plug Set (4x)", price=42.0, stock_quantity=10),
                Part(part_code="FLT-AIR-02", name="Engine Air Filter", price=18.0, stock_quantity=20),
            ])
            db.commit()
    finally:
        db.close()


seed_initial_catalog()


@app.get("/", response_class=HTMLResponse)
def serve_landing():
    return (BASE_DIR / "templates" / "index.html").read_text(encoding="utf-8")


@app.get("/workspace", response_class=HTMLResponse)
def serve_workspace():
    return (BASE_DIR / "templates" / "workspace.html").read_text(encoding="utf-8")


# --- AUTH & USERS ---
@app.post("/auth/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(user_data: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == user_data.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    new_user = User(
        email=user_data.email,
        hashed_password=get_password_hash(user_data.password),
        full_name=user_data.full_name,
        role="client",
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    return new_user


@app.post("/auth/login", response_model=Token)
def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == form_data.username).first()
    if not user or not verify_password(form_data.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    access_token = create_access_token(data={"sub": user.email, "role": user.role})
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "role": user.role,
        "full_name": user.full_name,
        "user_id": user.id,
    }


@app.post("/users/staff", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_staff_user(
    staff_data: StaffCreate,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db),
):
    if db.query(User).filter(User.email == staff_data.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    new_staff = User(
        email=staff_data.email,
        hashed_password=get_password_hash(staff_data.password),
        full_name=staff_data.full_name,
        role=staff_data.role,
    )
    db.add(new_staff)
    db.commit()
    db.refresh(new_staff)
    return new_staff


@app.get("/users/mechanics", response_model=List[UserResponse])
def list_mechanics(current_user: User = Depends(require_role(["admin"])), db: Session = Depends(get_db)):
    return db.query(User).filter(User.role == "mechanic").all()


# --- CATALOG & INVENTORY ---
@app.get("/catalog/categories", response_model=List[CategoryResponse])
def get_categories(db: Session = Depends(get_db)):
    return db.query(ServiceCategory).all()


@app.get("/catalog/services", response_model=List[ServiceResponse])
def get_services(db: Session = Depends(get_db)):
    return db.query(ServiceItem).all()


@app.post("/catalog/categories", response_model=CategoryResponse, status_code=status.HTTP_201_CREATED)
def create_category(cat: CategoryCreate, current_user: User = Depends(require_role(["admin"])), db: Session = Depends(get_db)):
    if cat.parent_id is not None:
        parent = db.query(ServiceCategory).filter(ServiceCategory.id == cat.parent_id).first()
        if not parent:
            raise HTTPException(status_code=400, detail="Parent category does not exist")
    new_cat = ServiceCategory(**cat.model_dump())
    db.add(new_cat)
    db.commit()
    db.refresh(new_cat)
    return new_cat


@app.post("/catalog/services", response_model=ServiceResponse, status_code=status.HTTP_201_CREATED)
def create_service(item: ServiceCreate, current_user: User = Depends(require_role(["admin"])), db: Session = Depends(get_db)):
    category = db.query(ServiceCategory).filter(ServiceCategory.id == item.category_id).first()
    if not category:
        raise HTTPException(status_code=400, detail=f"Category ID {item.category_id} does not exist")
    srv = ServiceItem(**item.model_dump())
    db.add(srv)
    db.commit()
    db.refresh(srv)
    return srv


@app.patch("/catalog/services/{service_id}", response_model=ServiceResponse)
def update_service(
    service_id: int,
    payload: ServiceUpdate,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db),
):
    srv = db.query(ServiceItem).filter(ServiceItem.id == service_id).first()
    if not srv:
        raise HTTPException(status_code=404, detail="Service not found")
    updates = payload.model_dump(exclude_unset=True)
    if "category_id" in updates:
        if not db.query(ServiceCategory).filter(ServiceCategory.id == updates["category_id"]).first():
            raise HTTPException(status_code=400, detail="Category does not exist")
    for field, value in updates.items():
        setattr(srv, field, value)
    db.commit()
    db.refresh(srv)
    return srv


@app.delete("/catalog/services/{service_id}", status_code=status.HTTP_200_OK)
def delete_service(
    service_id: int,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db),
):
    srv = db.query(ServiceItem).filter(ServiceItem.id == service_id).first()
    if not srv:
        raise HTTPException(status_code=404, detail="Service not found")
    if db.query(OrderService).filter(OrderService.service_id == service_id).first():
        raise HTTPException(status_code=400, detail="Cannot delete service already attached to a work order")
    db.delete(srv)
    db.commit()
    return {"detail": f"Service #{service_id} deleted"}


@app.get("/catalog/parts", response_model=List[PartResponse])
def get_parts(db: Session = Depends(get_db)):
    return db.query(Part).all()


@app.post("/catalog/parts", response_model=PartResponse, status_code=status.HTTP_201_CREATED)
def create_part(part: PartCreate, current_user: User = Depends(require_role(["admin"])), db: Session = Depends(get_db)):
    if db.query(Part).filter(Part.part_code == part.part_code).first():
        raise HTTPException(status_code=400, detail="Part code already exists")
    new_part = Part(**part.model_dump())
    db.add(new_part)
    db.commit()
    db.refresh(new_part)
    return new_part


@app.patch("/catalog/parts/{part_id}", response_model=PartResponse)
def update_part(
    part_id: int,
    payload: PartUpdate,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db),
):
    part = db.query(Part).filter(Part.id == part_id).first()
    if not part:
        raise HTTPException(status_code=404, detail="Part not found")
    updates = payload.model_dump(exclude_unset=True)
    if "part_code" in updates and updates["part_code"] != part.part_code:
        if db.query(Part).filter(Part.part_code == updates["part_code"]).first():
            raise HTTPException(status_code=400, detail="Part code already exists")
    for field, value in updates.items():
        setattr(part, field, value)
    db.commit()
    db.refresh(part)
    return part


@app.delete("/catalog/parts/{part_id}", status_code=status.HTTP_200_OK)
def delete_part(
    part_id: int,
    current_user: User = Depends(require_role(["admin"])),
    db: Session = Depends(get_db),
):
    part = db.query(Part).filter(Part.id == part_id).first()
    if not part:
        raise HTTPException(status_code=404, detail="Part not found")
    if db.query(OrderPart).filter(OrderPart.part_id == part_id).first():
        raise HTTPException(status_code=400, detail="Cannot delete part already used in a work order")
    db.delete(part)
    db.commit()
    return {"detail": f"Part #{part_id} deleted"}


# --- VEHICLES ---
@app.get("/vehicles/my", response_model=List[VehicleResponse])
def get_my_vehicles(current_user: User = Depends(require_role(["client"])), db: Session = Depends(get_db)):
    return db.query(Vehicle).filter(Vehicle.owner_id == current_user.id).all()


@app.post("/vehicles/", response_model=VehicleResponse, status_code=status.HTTP_201_CREATED)
def create_vehicle(vehicle_data: VehicleCreate, current_user: User = Depends(require_role(["client"])), db: Session = Depends(get_db)):
    if db.query(Vehicle).filter(Vehicle.vin == vehicle_data.vin).first():
        raise HTTPException(status_code=400, detail="Vehicle with this VIN already exists")
    new_vehicle = Vehicle(**vehicle_data.model_dump(), owner_id=current_user.id)
    db.add(new_vehicle)
    db.commit()
    db.refresh(new_vehicle)
    return new_vehicle


# --- WORK ORDERS ---
@app.post("/orders/", response_model=WorkOrderResponse, status_code=status.HTTP_201_CREATED)
def create_work_order(order_data: WorkOrderCreate, current_user: User = Depends(require_role(["client"])), db: Session = Depends(get_db)):
    vehicle = db.query(Vehicle).filter(Vehicle.id == order_data.vehicle_id, Vehicle.owner_id == current_user.id).first()
    if not vehicle:
        raise HTTPException(status_code=404, detail="Vehicle not found or does not belong to you")
    new_order = WorkOrder(vehicle_id=vehicle.id, client_id=current_user.id, notes=order_data.notes, status="Pending")
    db.add(new_order)
    db.commit()
    db.refresh(new_order)
    return new_order


@app.get("/orders/", response_model=List[WorkOrderResponse])
def list_orders(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role == "admin":
        return db.query(WorkOrder).all()
    elif current_user.role == "mechanic":
        return db.query(WorkOrder).filter(WorkOrder.mechanic_id == current_user.id).all()
    else:
        return db.query(WorkOrder).filter(WorkOrder.client_id == current_user.id).all()


@app.patch("/orders/{order_id}/assign", response_model=WorkOrderResponse)
def assign_mechanic(order_id: int, payload: WorkOrderAssign, current_user: User = Depends(require_role(["admin"])), db: Session = Depends(get_db)):
    order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Work order not found")
    mechanic = db.query(User).filter(User.id == payload.mechanic_id, User.role == "mechanic").first()
    if not mechanic:
        raise HTTPException(status_code=400, detail="Target user is not a valid mechanic")
    order.mechanic_id = mechanic.id
    order.status = "In Progress"
    db.commit()
    db.refresh(order)
    return order


@app.patch("/orders/{order_id}/status", response_model=WorkOrderResponse)
def update_order_status(order_id: int, payload: WorkOrderStatusUpdate, current_user: User = Depends(require_role(["mechanic", "admin"])), db: Session = Depends(get_db)):
    order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Work order not found")
    if current_user.role == "mechanic" and order.mechanic_id != current_user.id:
        raise HTTPException(status_code=403, detail="You are not assigned to this work order")
    order.status = payload.status
    db.commit()
    db.refresh(order)
    return order


@app.post("/orders/{order_id}/services", response_model=WorkOrderResponse)
def attach_service_to_order(order_id: int, payload: AddOrderService, current_user: User = Depends(require_role(["mechanic", "admin"])), db: Session = Depends(get_db)):
    order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    service = db.query(ServiceItem).filter(ServiceItem.id == payload.service_id).first()
    if not order or not service:
        raise HTTPException(status_code=404, detail="Order or Service not found")
    if current_user.role == "mechanic" and order.mechanic_id != current_user.id:
        raise HTTPException(status_code=403, detail="You are not assigned to this work order")

    link = db.query(OrderService).filter_by(order_id=order.id, service_id=service.id).first()
    if link:
        link.quantity += payload.quantity
    else:
        db.add(OrderService(order_id=order.id, service_id=service.id, quantity=payload.quantity))

    order.total_cost += service.base_price * payload.quantity
    db.commit()
    db.refresh(order)
    return order


@app.post("/orders/{order_id}/parts", response_model=WorkOrderResponse)
def attach_part_to_order(order_id: int, payload: AddOrderPart, current_user: User = Depends(require_role(["mechanic", "admin"])), db: Session = Depends(get_db)):
    order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    part = db.query(Part).filter(Part.id == payload.part_id).first()
    if not order or not part:
        raise HTTPException(status_code=404, detail="Order or Part not found")
    if current_user.role == "mechanic" and order.mechanic_id != current_user.id:
        raise HTTPException(status_code=403, detail="You are not assigned to this work order")
    if part.stock_quantity < payload.quantity:
        raise HTTPException(status_code=400, detail="Insufficient part stock")

    part.stock_quantity -= payload.quantity
    link = db.query(OrderPart).filter_by(order_id=order.id, part_id=part.id).first()
    if link:
        link.quantity += payload.quantity
    else:
        db.add(OrderPart(order_id=order.id, part_id=part.id, quantity=payload.quantity))

    order.total_cost += part.price * payload.quantity
    db.commit()
    db.refresh(order)
    return order


@app.delete("/orders/{order_id}", status_code=status.HTTP_200_OK)
def delete_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.query(WorkOrder).filter(WorkOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Work order not found")
    if current_user.role == "client" and order.client_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to delete this work order")
    if current_user.role == "mechanic":
        raise HTTPException(status_code=403, detail="Mechanics cannot delete work orders")
    if order.status == "Completed":
        raise HTTPException(status_code=400, detail="Completed work orders cannot be deleted")

    linked_parts = db.query(OrderPart).filter(OrderPart.order_id == order.id).all()
    for lp in linked_parts:
        part = db.query(Part).filter(Part.id == lp.part_id).first()
        if part:
            part.stock_quantity += lp.quantity
        db.delete(lp)

    db.query(OrderService).filter(OrderService.order_id == order.id).delete()
    db.delete(order)
    db.commit()
    return {"detail": f"Work order #{order_id} deleted"}