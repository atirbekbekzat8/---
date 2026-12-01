import os
from datetime import datetime, timezone
from fastapi import Depends, FastAPI, Form, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from starlette.middleware.sessions import SessionMiddleware

from app.database import Base, SessionLocal, engine, get_db
from app.i18n import get_lang, t
from app.models.drink import Category, Drink, Review, WishlistItem
from app.models.intake import CartItem, IntakeOrder, IntakeOrderItem
from app.models.user import User
from app.routers import auth, cart, drinks, orders
from app.routers.cart import build_cart_summary
from app.security import (
    SECRET_KEY,
    calculate_daily_water_goal,
    create_access_token,
    get_optional_user,
    hash_password,
    verify_password,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = FastAPI(
    title="HydroTrack API — Күнделікті су тұтынуды бақылау",
    description=(
        "№ 41 нұсқа: Күнделікті су тұтынуды бақылауға арналған веб-қосымша "
        "(FastAPI, SQLAlchemy, Pydantic, OAuth2 + JWT, Jinja2, ҚАЗ/РУС)."
    ),
    version="1.0.0",
)

app.add_middleware(SessionMiddleware, secret_key=SECRET_KEY)

app.mount("/static", StaticFiles(directory=os.path.join(BASE_DIR, "static")), name="static")
templates = Jinja2Templates(directory=os.path.join(BASE_DIR, "templates"))

# REST API роутерлерін қосу
app.include_router(auth.router)
app.include_router(drinks.router)
app.include_router(cart.router)
app.include_router(orders.router)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Pydantic 422 валидация қателерін түсінікті түрде қайтару."""
    if request.url.path.startswith("/api/"):
        errors = [
            {
                "field": " -> ".join(str(loc) for loc in err.get("loc", [])),
                "message": err.get("msg", "Қате мән"),
                "type": err.get("type", "validation_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "detail": "Кіріс деректерін валидациялау қатесі (422 Unprocessable Entity).",
                "errors": errors,
            },
        )
    return RedirectResponse(url="/?err=validation", status_code=status.HTTP_303_SEE_OTHER)


def seed_database(db: Session):
    """Бастапқы санаттарды, сусындарды және демо-аккаунттарды толтыру."""
    if db.query(Category).count() == 0:
        cats = [
            Category(
                name_kk="Таза және минералды су",
                name_ru="Чистая и минеральная вода",
                description_kk="Күнделікті негізгі гидратацияға арналған сулар",
                description_ru="Вода для ежедневной базовой гидратации",
            ),
            Category(
                name_kk="Шай және шөп тұнбалары",
                name_ru="Чай и травяные настои",
                description_kk="Антиоксидантты және жылы сусындар",
                description_ru="Антиоксидантные и теплые напитки",
            ),
            Category(
                name_kk="Изотоник және электролит",
                name_ru="Изотоники и электролиты",
                description_kk="Спорттық жүктемеден кейін су-тұз балансын қалпына келтіру",
                description_ru="Восстановление водно-солевого баланса после нагрузок",
            ),
            Category(
                name_kk="Инфузиялық және дәруменді су",
                name_ru="Инфузионная и витаминная вода",
                description_kk="Лимон, жалбыз және жидек қосылған сергітетін сулар",
                description_ru="Освежающая вода с лимоном, мятой и ягодами",
            ),
        ]
        db.add_all(cats)
        db.flush()

        c1, c2, c3, c4 = cats
        sample_drinks = [
            Drink(
                name_kk="Тау бұлағы таза суы (250 мл)",
                name_ru="Чистая горная вода (250 мл)",
                description_kk="Жұмсақ табиғи ауыз суы. Күндізгі негізгі норма үшін таптырмас таңдау.",
                description_ru="Мягкая природная питьевая вода для базовой ежедневной нормы.",
                volume_ml=250,
                hydration_factor=1.0,
                calories_kcal=0,
                price_kzt=150.0,
                image_icon="💧",
                category_id=c1.id,
            ),
            Drink(
                name_kk="Табиғи минералды су (500 мл)",
                name_ru="Природная минеральная вода (500 мл)",
                description_kk="Кальций мен магнийге бай газсыз минералды су.",
                description_ru="Негазированная минеральная вода с кальцием и магнием.",
                volume_ml=500,
                hydration_factor=1.05,
                calories_kcal=0,
                price_kzt=250.0,
                image_icon="🫗",
                category_id=c1.id,
            ),
            Drink(
                name_kk="Жасыл көк шай (200 мл)",
                name_ru="Зеленый чай (200 мл)",
                description_kk="Жаңа демделген көк шай. Жұмыс барысында сергектік береді.",
                description_ru="Свежезаваренный зеленый чай для бодрости в течение дня.",
                volume_ml=200,
                hydration_factor=0.95,
                calories_kcal=4,
                price_kzt=200.0,
                image_icon="🍵",
                category_id=c2.id,
            ),
            Drink(
                name_kk="Түймедақ және жалбыз шайы (250 мл)",
                name_ru="Чай с ромашкой и мятой (250 мл)",
                description_kk="Кешкі уақытта тыныштандыратын шөп шайы.",
                description_ru="Успокаивающий травяной чай для вечернего отдыха.",
                volume_ml=250,
                hydration_factor=0.95,
                calories_kcal=2,
                price_kzt=220.0,
                image_icon="🌿",
                category_id=c2.id,
            ),
            Drink(
                name_kk="Электролитті изотоник (500 мл)",
                name_ru="Электролитный изотоник (500 мл)",
                description_kk="Натрий мен калий теңгерімін қолдайтын спорттық сусын.",
                description_ru="Спортивный напиток для поддержания баланса натрия и калия.",
                volume_ml=500,
                hydration_factor=1.15,
                calories_kcal=45,
                price_kzt=450.0,
                image_icon="⚡",
                category_id=c3.id,
            ),
            Drink(
                name_kk="Лимон және жалбызды детокс-су (300 мл)",
                name_ru="Вода с лимоном и мятой (300 мл)",
                description_kk="Лимон шырыны мен жас жалбыз жапырағы қосылған сергітетін су.",
                description_ru="Освежающая вода с дольками лимона и свежей мятой.",
                volume_ml=300,
                hydration_factor=1.0,
                calories_kcal=12,
                price_kzt=300.0,
                image_icon="🍋",
                category_id=c4.id,
            ),
            Drink(
                name_kk="Қияр мен лайм суы (350 мл)",
                name_ru="Вода с огурцом и лаймом (350 мл)",
                description_kk="Жеңіл әрі сергітетін көкөніс-цитрус үйлесімі.",
                description_ru="Легкое освежающее сочетание огурца и лайма.",
                volume_ml=350,
                hydration_factor=1.0,
                calories_kcal=10,
                price_kzt=320.0,
                image_icon="🥒",
                category_id=c4.id,
            ),
        ]
        db.add_all(sample_drinks)
        db.commit()

    if db.query(User).count() == 0:
        admin_user = User(
            full_name="Әкімші (HydroTrack)",
            email="admin@hydrotrack.kz",
            password_hash=hash_password("Admin123!"),
            role="admin",
            weight_kg=75.0,
            activity_level="medium",
            daily_goal_ml=calculate_daily_water_goal(75.0, "medium"),
        )
        demo_user = User(
            full_name="Әтірбек Бекзат",
            email="bekzat@hydrotrack.kz",
            password_hash=hash_password("User123!"),
            role="user",
            weight_kg=70.0,
            activity_level="medium",
            daily_goal_ml=calculate_daily_water_goal(70.0, "medium"),
        )
        db.add_all([admin_user, demo_user])
        db.commit()

    if db.query(IntakeOrder).count() == 0:
        demo_u = db.query(User).filter(User.email == "bekzat@hydrotrack.kz").first()
        first_drink = db.query(Drink).first()
        if demo_u and first_drink:
                sample_order = IntakeOrder(
                user_id=demo_u.id,
                total_volume_ml=first_drink.volume_ml * 2,
                effective_hydration_ml=int(first_drink.volume_ml * 2 * first_drink.hydration_factor),
                total_calories=first_drink.calories_kcal * 2,
                note="Таңғы және түскі су балансы",
                status="completed",
            )
        db.add(sample_order)
        db.flush()
        db.add(
                IntakeOrderItem(
                    order_id=sample_order.id,
                    drink_id=first_drink.id,
                    drink_name_snapshot=first_drink.name_kk,
                    quantity=2,
                    volume_ml_each=first_drink.volume_ml,
                    subtotal_ml=first_drink.volume_ml * 2,
                    hydration_factor=first_drink.hydration_factor,
                )
            )
        db.commit()


@app.on_event("startup")
def on_startup():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()


def _today_consumed_ml(user_id: int, db: Session) -> tuple[int, int]:
    today = datetime.now(timezone.utc).date()
    orders_list = db.query(IntakeOrder).filter(IntakeOrder.user_id == user_id).all()
    raw_ml = 0
    eff_ml = 0
    for o in orders_list:
        if o.created_at.date() == today:
            raw_ml += o.total_volume_ml
            eff_ml += o.effective_hydration_ml
    return raw_ml, eff_ml


def _base_ctx(request: Request, db: Session, current_user: User | None):
    lang = get_lang(request)
    cart_summary = build_cart_summary(current_user.id, db) if current_user else None
    today_raw, today_eff = _today_consumed_ml(current_user.id, db) if current_user else (0, 0)
    goal_ml = current_user.daily_goal_ml if current_user else 2100
    progress_pct = min(100, int(round((today_eff / goal_ml) * 100))) if goal_ml > 0 else 0
    wishlist_ids = (
        {
            w.drink_id
            for w in db.query(WishlistItem).filter(WishlistItem.user_id == current_user.id).all()
        }
        if current_user
        else set()
    )
    return {
        "request": request,
        "lang": lang,
        "t": lambda key: t(lang, key),
        "current_user": current_user,
        "cart_summary": cart_summary,
        "today_raw_ml": today_raw,
        "today_eff_ml": today_eff,
        "progress_pct": progress_pct,
        "wishlist_ids": wishlist_ids,
    }


@app.get("/", response_class=HTMLResponse)
def home_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    ctx = _base_ctx(request, db, current_user)
    ctx["categories"] = db.query(Category).all()
    ctx["featured_drinks"] = db.query(Drink).limit(3).all()
    return templates.TemplateResponse(request, "index.html", context=ctx)


@app.get("/catalog", response_class=HTMLResponse)
def catalog_page(
    request: Request,
    q: str | None = None,
    category_id: str | None = None,
    max_volume: str | None = None,
    max_price: str | None = None,
    sort_by: str = "id",
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    ctx = _base_ctx(request, db, current_user)
    query = db.query(Drink)

    if q and q.strip():
        p = f"%{q.strip()}%"
        query = query.filter(
            (Drink.name_kk.ilike(p))
            | (Drink.name_ru.ilike(p))
            | (Drink.description_kk.ilike(p))
            | (Drink.description_ru.ilike(p))
        )

    selected_cat_id: int | None = None
    if category_id and category_id.strip().isdigit():
        selected_cat_id = int(category_id.strip())
        query = query.filter(Drink.category_id == selected_cat_id)

    parsed_max_vol: int | None = None
    if max_volume and max_volume.strip():
        try:
            parsed_max_vol = int(float(max_volume.strip()))
            query = query.filter(Drink.volume_ml <= parsed_max_vol)
        except ValueError:
            parsed_max_vol = None

    parsed_max_price: float | None = None
    if max_price and max_price.strip():
        try:
            parsed_max_price = float(max_price.strip())
            query = query.filter(Drink.price_kzt <= parsed_max_price)
        except ValueError:
            parsed_max_price = None

    allowed_sorts = {
        "id": Drink.id.asc(),
        "id_desc": Drink.id.desc(),
        "volume_ml": Drink.volume_ml.asc(),
        "price_kzt": Drink.price_kzt.asc(),
    }
    order_clause = allowed_sorts.get(sort_by, Drink.id.asc())
    drinks_list = query.order_by(order_clause).all()

    ctx.update(
        {
            "categories": db.query(Category).order_by(Category.id.asc()).all(),
            "drinks": drinks_list,
            "q": q.strip() if q else "",
            "selected_category": selected_cat_id,
            "max_volume": parsed_max_vol if parsed_max_vol is not None else "",
            "max_price": parsed_max_price if parsed_max_price is not None else "",
            "sort_by": sort_by,
            "total": len(drinks_list),
        }
    )
    return templates.TemplateResponse(request, "catalog.html", context=ctx)


@app.get("/drinks/{drink_id}", response_class=HTMLResponse)
def drink_detail_page(
    drink_id: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    drink = db.query(Drink).filter(Drink.id == drink_id).first()
    if not drink:
        raise HTTPException(status_code=404, detail="Сусын табылмады.")
    ctx = _base_ctx(request, db, current_user)
    reviews_rows = (
        db.query(Review, User.full_name)
        .join(User, Review.user_id == User.id)
        .filter(Review.drink_id == drink_id)
        .order_by(Review.created_at.desc())
        .all()
    )
    avg_rating = (
        round(sum(r.rating for r, _ in reviews_rows) / len(reviews_rows), 1)
        if reviews_rows
        else 0.0
    )
    ctx.update(
        {
            "drink": drink,
            "reviews": [{"review": r, "user_name": name} for r, name in reviews_rows],
            "avg_rating": avg_rating,
        }
    )
    return templates.TemplateResponse(request, "drink_detail.html", context=ctx)


@app.get("/cart", response_class=HTMLResponse)
def cart_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    ctx = _base_ctx(request, db, current_user)
    return templates.TemplateResponse(request, "cart.html", context=ctx)


@app.get("/orders", response_class=HTMLResponse)
def orders_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    ctx = _base_ctx(request, db, current_user)

    # Егер әкімші кірсе — барлық қолданушылардың тұтыну тарихын алады
    # Егер қарапайым қолданушы кірсе — өз тұтыну тарихын алады
    query = db.query(IntakeOrder, User).join(User, IntakeOrder.user_id == User.id)
    if current_user.role != "admin":
        query = query.filter(IntakeOrder.user_id == current_user.id)

    rows = query.order_by(IntakeOrder.created_at.desc()).all()
    ctx["orders_list"] = [{"order": o, "user": u} for o, u in rows]
    return templates.TemplateResponse(request, "orders.html", context=ctx)

@app.post("/orders/delete/{order_id}")
def web_order_delete(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    order = db.query(IntakeOrder).filter(IntakeOrder.id == order_id).first()
    if order:
        # Әкімші кез келген жазбаны өшіре алады, ал қолданушы тек өзінікін өшіре алады
        if current_user.role == "admin" or order.user_id == current_user.id:
            db.delete(order)
            db.commit()

    return RedirectResponse(url="/orders", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/orders/delete-user/{user_id}")
def web_orders_delete_by_user(
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    # Тек әкімші басқа адамның бүкіл тарихын өшіре алады (немесе қолданушы өзінікін)
    if current_user.role != "admin" and current_user.id != user_id:
        raise HTTPException(status_code=403, detail="Бұл әрекетке рұқсат жоқ.")

    user_orders = db.query(IntakeOrder).filter(IntakeOrder.user_id == user_id).all()
    for o in user_orders:
        db.delete(o)
    db.commit()

    return RedirectResponse(url="/orders", status_code=status.HTTP_303_SEE_OTHER)

@app.get("/wishlist", response_class=HTMLResponse)
def wishlist_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    ctx = _base_ctx(request, db, current_user)
    ctx["wishlist_drinks"] = (
        db.query(Drink)
        .join(WishlistItem, WishlistItem.drink_id == Drink.id)
        .filter(WishlistItem.user_id == current_user.id)
        .all()
    )
    return templates.TemplateResponse(request, "wishlist.html", context=ctx)


@app.get("/admin", response_class=HTMLResponse)
def admin_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Әкімшілік бөлімге рұқсат жоқ.")
    ctx = _base_ctx(request, db, current_user)
    ctx["categories"] = db.query(Category).all()
    ctx["drinks"] = db.query(Drink).all()
    return templates.TemplateResponse(request, "admin.html", context=ctx)


@app.get("/login", response_class=HTMLResponse)
def login_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    ctx = _base_ctx(request, db, current_user)
    ctx["error"] = None
    return templates.TemplateResponse(request, "login.html", context=ctx)


@app.post("/login", response_class=HTMLResponse)
def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    user = db.query(User).filter(User.email == email.lower().strip()).first()
    if not user or not verify_password(password, user.password_hash):
        ctx = _base_ctx(request, db, current_user)
        ctx["error"] = "Email немесе құпиясөз қате."
        return templates.TemplateResponse(request, "login.html", context=ctx, status_code=400)

    token = create_access_token(data={"sub": str(user.id), "role": user.role})
    request.session["user_id"] = user.id
    resp = RedirectResponse(url="/catalog", status_code=status.HTTP_303_SEE_OTHER)
    resp.set_cookie("access_token", token, httponly=True, samesite="lax")
    return resp


@app.get("/register", response_class=HTMLResponse)
def register_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    ctx = _base_ctx(request, db, current_user)
    ctx["error"] = None
    return templates.TemplateResponse(request, "register.html", context=ctx)


@app.post("/register", response_class=HTMLResponse)
@app.post("/register", response_class=HTMLResponse)
def register_submit(
    request: Request,
    full_name: str = Form(...),
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    existing = db.query(User).filter(User.email == email.lower().strip()).first()
    if existing:
        ctx = _base_ctx(request, db, current_user)
        ctx["error"] = "Бұл email тіркелген."
        return templates.TemplateResponse(request, "register.html", context=ctx, status_code=400)

    user = User(
        full_name=full_name.strip(),
        email=email.lower().strip(),
        password_hash=hash_password(password),
        role="user",
        weight_kg=65.0,
        activity_level="medium",
        daily_goal_ml=calculate_daily_water_goal(65.0, "medium"),
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    token = create_access_token(data={"sub": str(user.id), "role": user.role})
    request.session["user_id"] = user.id
    resp = RedirectResponse(url="/profile", status_code=status.HTTP_303_SEE_OTHER)
    resp.set_cookie("access_token", token, httponly=True, samesite="lax")
    return resp


@app.get("/profile", response_class=HTMLResponse)
def profile_page(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    ctx = _base_ctx(request, db, current_user)
    ctx["success"] = None
    ctx["error"] = None
    return templates.TemplateResponse(request, "profile.html", context=ctx)


@app.post("/profile/update", response_class=HTMLResponse)
def profile_update_submit(
    request: Request,
    full_name: str = Form(...),
    weight_kg: float = Form(...),
    activity_level: str = Form("medium"),
    custom_goal_ml: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    current_user.full_name = full_name.strip()
    current_user.weight_kg = weight_kg
    current_user.activity_level = activity_level if activity_level in ("low", "medium", "high") else "medium"

    if custom_goal_ml and custom_goal_ml.strip().isdigit():
        val = int(custom_goal_ml.strip())
        current_user.daily_goal_ml = max(500, min(10000, val))
    else:
        current_user.daily_goal_ml = calculate_daily_water_goal(weight_kg, current_user.activity_level)

    db.commit()
    db.refresh(current_user)
    ctx = _base_ctx(request, db, current_user)
    ctx["success"] = "Профиль деректері мен тәуліктік су нормасы сәтті сақталды!"
    ctx["error"] = None
    return templates.TemplateResponse(request, "profile.html", context=ctx)


@app.post("/profile/password", response_class=HTMLResponse)
def profile_password_submit(
    request: Request,
    old_password: str = Form(...),
    new_password: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)

    ctx = _base_ctx(request, db, current_user)
    if not verify_password(old_password, current_user.password_hash):
        ctx["success"] = None
        ctx["error"] = "Ағымдағы құпиясөз қате енгізілді."
        return templates.TemplateResponse(request, "profile.html", context=ctx, status_code=400)

    current_user.password_hash = hash_password(new_password)
    db.commit()
    ctx["success"] = "Құпиясөз сәтті жаңартылды!"
    ctx["error"] = None
    return templates.TemplateResponse(request, "profile.html", context=ctx)


@app.get("/logout")
def logout_user(request: Request):
    request.session.clear()
    resp = RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)
    resp.delete_cookie("access_token")
    return resp


@app.post("/goal-form")
def goal_form_submit(
    request: Request,
    weight_kg: float = Form(...),
    activity_level: str = Form("medium"),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    current_user.weight_kg = weight_kg
    current_user.activity_level = activity_level if activity_level in ("low", "medium", "high") else "medium"
    current_user.daily_goal_ml = calculate_daily_water_goal(weight_kg, current_user.activity_level)
    db.commit()
    return RedirectResponse(url="/", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/cart/add/{drink_id}")
def web_cart_add(
    drink_id: int,
    quantity: int = Form(1),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    drink = db.query(Drink).filter(Drink.id == drink_id).first()
    if not drink:
        raise HTTPException(status_code=404, detail="Сусын табылмады.")
    item = (
        db.query(CartItem)
        .filter(CartItem.user_id == current_user.id, CartItem.drink_id == drink_id)
        .first()
    )
    if item:
        item.quantity = min(50, item.quantity + max(1, quantity))
    else:
        db.add(CartItem(user_id=current_user.id, drink_id=drink_id, quantity=max(1, quantity)))
    db.commit()
    return RedirectResponse(url="/cart", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/cart/update/{item_id}")
def web_cart_update(
    item_id: int,
    quantity: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    item = (
        db.query(CartItem)
        .filter(CartItem.id == item_id, CartItem.user_id == current_user.id)
        .first()
    )
    if item:
        if quantity <= 0:
            db.delete(item)
        else:
            item.quantity = min(50, quantity)
        db.commit()
    return RedirectResponse(url="/cart", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/cart/delete/{item_id}")
def web_cart_delete(
    item_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    item = (
        db.query(CartItem)
        .filter(CartItem.id == item_id, CartItem.user_id == current_user.id)
        .first()
    )
    if item:
        db.delete(item)
        db.commit()
    return RedirectResponse(url="/cart", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/orders/checkout")
def web_orders_checkout(
    note: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    summary = build_cart_summary(current_user.id, db)
    if summary.items:
        order = IntakeOrder(
            user_id=current_user.id,
            total_volume_ml=summary.total_volume_ml,
            effective_hydration_ml=summary.total_effective_ml,
            total_calories=summary.total_calories,
            note=(note.strip() if note else None),
            status="completed",
        )
        db.add(order)
        db.flush()
        for c_item in summary.items:
            db.add(
                IntakeOrderItem(
                    order_id=order.id,
                    drink_id=c_item.drink_id,
                    drink_name_snapshot=c_item.drink_name_kk,
                    quantity=c_item.quantity,
                    volume_ml_each=c_item.volume_ml,
                    subtotal_ml=c_item.subtotal_ml,
                    hydration_factor=c_item.hydration_factor,
                )
            )
        db.query(CartItem).filter(CartItem.user_id == current_user.id).delete()
        db.commit()
    return RedirectResponse(url="/orders", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/drinks/{drink_id}/review")
def web_add_review(
    drink_id: int,
    rating: int = Form(...),
    comment: str = Form(...),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    drink = db.query(Drink).filter(Drink.id == drink_id).first()
    if drink and 1 <= rating <= 5 and len(comment.strip()) >= 2:
        db.add(
            Review(
                user_id=current_user.id,
                drink_id=drink_id,
                rating=rating,
                comment=comment.strip(),
            )
        )
        db.commit()
    return RedirectResponse(url=f"/drinks/{drink_id}", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/wishlist/toggle/{drink_id}")
def web_wishlist_toggle(
    drink_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user:
        return RedirectResponse(url="/login", status_code=status.HTTP_303_SEE_OTHER)
    item = (
        db.query(WishlistItem)
        .filter(WishlistItem.user_id == current_user.id, WishlistItem.drink_id == drink_id)
        .first()
    )
    if item:
        db.delete(item)
    else:
        db.add(WishlistItem(user_id=current_user.id, drink_id=drink_id))
    db.commit()
    return RedirectResponse(url="/catalog", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/admin/categories/add")
def web_admin_add_category(
    name_kk: str = Form(...),
    name_ru: str = Form(""),
    description_kk: str = Form(""),
    description_ru: str = Form(""),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user or current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Рұқсат жоқ.")
    clean_name = name_kk.strip()
    clean_desc = description_kk.strip() or None
    db.add(
        Category(
            name_kk=clean_name,
            name_ru=name_ru.strip() or clean_name,
            description_kk=clean_desc,
            description_ru=description_ru.strip() or clean_desc,
        )
    )
    db.commit()
    return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/admin/drinks/add")
def web_admin_add_drink(
    name_kk: str = Form(...),
    name_ru: str = Form(""),
    description_kk: str = Form(...),
    description_ru: str = Form(""),
    volume_ml: int = Form(...),
    hydration_factor: float = Form(1.0),
    calories_kcal: int = Form(0),
    price_kzt: float = Form(0.0),
    image_icon: str = Form("💧"),
    category_id: int = Form(...),
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user or current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Рұқсат жоқ.")
    clean_name = name_kk.strip()
    clean_desc = description_kk.strip()
    db.add(
        Drink(
            name_kk=clean_name,
            name_ru=name_ru.strip() or clean_name,
            description_kk=clean_desc,
            description_ru=description_ru.strip() or clean_desc,
            volume_ml=volume_ml,
            hydration_factor=hydration_factor,
            calories_kcal=calories_kcal,
            price_kzt=price_kzt,
            image_icon=image_icon.strip() or "💧",
            category_id=category_id,
        )
    )
    db.commit()
    return RedirectResponse(url="/catalog", status_code=status.HTTP_303_SEE_OTHER)


@app.post("/admin/drinks/delete/{drink_id}")
def web_admin_delete_drink(
    drink_id: int,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not current_user or current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Рұқсат жоқ.")
    drink = db.query(Drink).filter(Drink.id == drink_id).first()
    if drink:
        db.delete(drink)
        db.commit()
    return RedirectResponse(url="/admin", status_code=status.HTTP_303_SEE_OTHER)