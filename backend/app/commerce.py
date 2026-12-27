"""Database-grounded commerce rules shared by REST, MCP and Genie."""
import math
import re
import secrets
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from sqlalchemy import and_, func, or_, select
from sqlalchemy.exc import IntegrityError
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import jwt
from backend.app.db import (Cart, CartItem, Confirmation, Conversation, Dish, Order,
                            OrderItem, Profile, Restaurant, User, utcnow)
from backend.app.db import session as db_session
import os

DIETS = {'veg', 'jain', 'eggetarian', 'nonveg'}
ALLERGENS = {'gluten', 'tree_nut', 'peanut', 'soy', 'dairy', 'egg', 'shellfish'}
ALIASES = {'peanuts': 'peanut', 'nuts': 'tree_nut', 'tree_nuts': 'tree_nut', 'eggs': 'egg', 'milk': 'dairy'}
ph = PasswordHasher()


class Problem(Exception):
    def __init__(self, code, message, status=400):
        self.code, self.message, self.status = code, message, status
        super().__init__(message)


def demand(test, code, message, status=400):
    if not test:
        raise Problem(code, message, status)


def integer(value, low, high, name):
    demand(type(value) is int and low <= value <= high, 'INVALID_INPUT', f'{name} must be {low}–{high}')
    return value


def normalize_allergens(items):
    demand(isinstance(items, list), 'INVALID_ALLERGENS', 'Allergens must be a list')
    values = [ALIASES.get(str(x).strip().lower(), str(x).strip().lower()) for x in items]
    demand(all(x in ALLERGENS for x in values), 'INVALID_ALLERGENS', 'Unknown allergen')
    return sorted(set(values))


def city_location(db, city):
    lat, lng, count = db.execute(select(func.avg(Restaurant.lat), func.avg(Restaurant.lng), func.count()).where(Restaurant.city == city)).one()
    demand(count > 0, 'INVALID_CITY', 'Choose a dataset city')
    return float(lat), float(lng)


def get_profile(db, uid):
    p = db.get(Profile, uid)
    demand(p is not None, 'PROFILE_REQUIRED', 'Profile required', 404)
    return p


def public_profile(p):
    value = {k: getattr(p, k) for k in ('city', 'address', 'lat', 'lng', 'diet', 'allergens', 'budget', 'version')}
    value['budget'] = int(value['budget'])
    return value


def user_public(u):
    return {'id': u.id, 'name': u.name, 'email': u.email, 'synthetic': u.synthetic}


def issue_token(uid):
    secret = os.getenv('JWT_SECRET', '')
    demand(len(secret) >= 32, 'CONFIG', 'JWT_SECRET must be at least 32 characters', 500)
    now = utcnow()
    return jwt.encode({'sub': uid, 'iat': now, 'exp': now + timedelta(hours=24)}, secret, algorithm='HS256')


def token_user(db, bearer):
    demand(isinstance(bearer, str) and bearer.startswith('Bearer '), 'UNAUTHORIZED', 'Bearer token required', 401)
    try:
        claims = jwt.decode(bearer[7:], os.environ['JWT_SECRET'], algorithms=['HS256'], options={'require': ['sub', 'exp', 'iat']})
    except (jwt.PyJWTError, KeyError):
        raise Problem('UNAUTHORIZED', 'Invalid or expired token', 401)
    user = db.get(User, claims['sub'])
    demand(user is not None, 'UNAUTHORIZED', 'Unknown user', 401)
    return user


def create_user(db, data, synthetic=False):
    city = data.get('city')
    lat, lng = city_location(db, city)
    diet = data.get('diet')
    demand(diet in DIETS, 'INVALID_DIET', 'Invalid diet')
    allergens = normalize_allergens(data.get('allergens', []))
    budget = integer(data.get('budget', 500), 1, 100000, 'budget')
    name = 'Evaluation user' if synthetic else str(data.get('name', '')).strip()
    demand(1 <= len(name) <= 100, 'INVALID_NAME', 'Name required, maximum 100 characters')
    email = None if synthetic else str(data.get('email', '')).strip().lower()
    if not synthetic:
        demand('@' in email and '.' in email.split('@')[-1] and len(email) <= 320, 'INVALID_EMAIL', 'Valid email required')
        address = str(data.get('address', '')).strip()
        demand(1 <= len(address) <= 300, 'INVALID_ADDRESS', 'Delivery address required')
        password = data.get('password', '')
        demand(isinstance(password, str) and 10 <= len(password) <= 200, 'INVALID_PASSWORD', 'Password must have 10–200 characters')
        password_hash = ph.hash(password)
    else:
        address, password_hash = 'Dataset city centre (simulated)', None
    if email and db.scalar(select(User.id).where(User.email == email)):
        raise Problem('EMAIL_EXISTS', 'Email already registered', 409)
    uid = str(uuid.uuid4())
    user = User(id=uid, name=name, email=email, password_hash=password_hash, synthetic=synthetic)
    db.add(user)
    db.flush()
    db.add_all([Profile(user_id=uid, city=city, address=address, lat=lat, lng=lng,
                        diet=diet, allergens=allergens, budget=budget), Cart(user_id=uid)])
    db.flush()
    return {'token': issue_token(uid), 'user': user_public(user)}


def login(db, email, password):
    user = db.scalar(select(User).where(User.email == str(email).strip().lower(), User.synthetic.is_(False)))
    try:
        good = user is not None and ph.verify(user.password_hash, password)
    except (VerifyMismatchError, TypeError, ValueError):
        good = False
    demand(good, 'INVALID_CREDENTIALS', 'Invalid email or password', 401)
    return {'token': issue_token(user.id), 'user': user_public(user)}


def update_profile(db, uid, data):
    user = db.get(User, uid)
    demand(not user.synthetic, 'FORBIDDEN', 'Evaluation profile cannot be edited', 403)
    p = get_profile(db, uid)
    city = data.get('city', p.city)
    lat, lng = city_location(db, city)
    diet = data.get('diet', p.diet)
    demand(diet in DIETS, 'INVALID_DIET', 'Invalid diet')
    budget = integer(data.get('budget', int(p.budget)), 1, 100000, 'budget')
    allergens = normalize_allergens(data.get('allergens', p.allergens))
    address = str(data.get('address', p.address)).strip()
    demand(1 <= len(address) <= 300, 'INVALID_ADDRESS', 'Delivery address required')
    name = str(data.get('name', user.name)).strip()
    demand(1 <= len(name) <= 100, 'INVALID_NAME', 'Name required')
    email = str(data.get('email', user.email)).strip().lower()
    demand('@' in email and '.' in email.split('@')[-1] and len(email) <= 320, 'INVALID_EMAIL', 'Valid email required')
    if email != user.email:
        demand(db.scalar(select(User.id).where(User.email == email)) is None, 'EMAIL_EXISTS', 'Email already registered', 409)
    p.city, p.lat, p.lng, p.diet, p.budget, p.allergens, p.address = city, lat, lng, diet, budget, allergens, address
    p.version += 1
    user.name = name
    user.email = email
    invalidate_confirmations(db, uid)
    return public_profile(p)


def haversine(lat1, lng1, lat2, lng2):
    a, b, c, d = map(math.radians, (lat1, lng1, lat2, lng2))
    return 2 * 6371 * math.asin(math.sqrt(math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2))


def eta(d, r, p):
    return d.prep_minutes + math.ceil(haversine(r.lat, r.lng, p.lat, p.lng) / 0.3)


def is_open(r, at=None):
    if not r.is_open:
        return False
    now = (at or utcnow()).astimezone(ZoneInfo('Asia/Kolkata')).strftime('%H:%M')
    start, end = r.open_hours.split('-')
    return start <= now < end if start < end else now >= start or now < end


def eligible(d, p, extra_allergens=None, requested_diet=None):
    def diet_ok(diet):
        return (diet == 'nonveg' or diet == 'veg' and d.veg_type == 'veg' or
                diet == 'jain' and d.veg_type == 'veg' and d.jain_friendly or
                diet == 'eggetarian' and d.veg_type in ('veg', 'egg'))
    forbidden = set(p.allergens) | set(extra_allergens or [])
    return diet_ok(p.diet) and (requested_diet is None or diet_ok(requested_diet)) and (not forbidden or isinstance(d.allergens, list) and not forbidden.intersection(d.allergens))


def dish_public(d, r, p):
    return {'id': d.id, 'restaurant_id': d.restaurant_id, 'name': d.name, 'veg_type': d.veg_type,
            'jain_friendly': d.jain_friendly, 'spice_level': d.spice_level, 'allergens': d.allergens,
            'price': int(d.price), 'prep_minutes': d.prep_minutes, 'rating': d.rating,
            'eta_minutes': eta(d, r, p), 'simulated': True,
            'restaurant': {'id': r.id, 'name': r.name, 'city': r.city, 'cuisine': r.cuisine, 'rating': r.rating}}


QUERY_ALIASES = {'biriyani': 'biryani', 'biriani': 'biryani', 'briyani': 'biryani',
                 'biryanii': 'biryani', 'biryanis': 'biryani', 'panir': 'paneer',
                 'panneer': 'paneer', 'chiken': 'chicken', 'chkn': 'chicken',
                 'chilli': 'chilli', 'chilly': 'chilli', 'dosai': 'dosa',
                 'dhosai': 'dosa'}
QUERY_FILLER = {'a', 'an', 'the', 'some', 'something', 'please', 'want', 'need',
                'me', 'get', 'find', 'order', 'dish', 'food', 'veg', 'vegetarian',
                'nonveg', 'spicy', 'hot', 'kaaram', 'karam', 'cheap', 'cheaper',
                'under', 'below', 'within', 'venum', 'konjam', 'saapadu', 'sapadu',
                'i', 'im', 'am', 'my', 'for', 'from', 'in', 'to', 'that', 'this',
                'one', 'it', 'and', 'with', 'without', 'no', 'any', 'whatever',
                'light', 'heavy', 'nice', 'hungry', 'arrives', 'arrive', 'minutes',
                'minute', 'mins', 'peanut', 'peanuts', 'allergy', 'jain',
                'lunch', 'dinner', 'breakfast', 'snack', 'snacks',
                'office', 'people', 'everyone', 'all',
                'bengaluru', 'mumbai', 'chennai', 'delhi', 'pune', 'hyderabad'}


def normalize_food_query(raw):
    """Normalize common food spelling while keeping all actual results dataset-grounded."""
    cleaned = re.sub(r'\b(?:under|below|within)\s*(?:₹|rs\.?)?\s*\d+\b', ' ', str(raw or '').lower())
    words = re.findall(r'[a-z0-9]+', cleaned)
    words = [QUERY_ALIASES.get(word, word) for word in words
             if word not in QUERY_FILLER and not word.isdigit()]
    if words == ['paneer', 'gravy'] or words == ['paneer', 'curry']:
        return ['paneer butter masala', 'kadai paneer']
    return [' '.join(words)] if words else []


def search(db, uid, q):
    p = get_profile(db, uid)
    city = q.get('city') or p.city
    demand(city == p.city, 'CITY_RESTRICTED', 'Search is restricted to your delivery city')
    raw_query = str(q.get('query') or '').lower()
    requested_diet = q.get('diet')
    if requested_diet is None and re.search(r'\b(?:veg|vegetarian|jain)\b', raw_query) and not re.search(r'\bnon[ -]?veg\b', raw_query):
        requested_diet = 'jain' if re.search(r'\bjain\b', raw_query) else 'veg'
    demand(requested_diet is None or requested_diet in DIETS, 'INVALID_DIET', 'Invalid diet')
    extra = normalize_allergens(q.get('allergens', []))
    limit = integer(q.get('limit', 12), 1, 50, 'limit')
    offset = integer(q.get('offset', 0), 0, 10000, 'offset')
    spoken_price = re.search(r'\b(?:under|below|within)\s*(?:₹|rs\.?)?\s*(\d{1,6})\b', raw_query)
    price_limit = q.get('max_price') if q.get('max_price') is not None else int(spoken_price.group(1)) if spoken_price else 100000
    max_price = integer(price_limit, 1, 100000, 'max_price')
    max_eta = integer(q['max_eta'], 1, 1000, 'max_eta') if q.get('max_eta') is not None else 1000
    try:
        min_rating = float(q.get('min_rating', 0))
    except (TypeError, ValueError):
        raise Problem('INVALID_RATING', 'Rating must be 0–5')
    demand(0 <= min_rating <= 5, 'INVALID_RATING', 'Rating must be 0–5')
    spoken_spicy = bool(re.search(r'\b(?:spicy|kaaram|karam|hot)\b', raw_query))
    spice_min = integer(q.get('spice_min', 3 if spoken_spicy else 0), 0, 5, 'spice_min')
    spice_max = integer(q.get('spice_max', 5), 0, 5, 'spice_max')
    c = db.get(Cart, uid)
    budget = min(p.budget, c.active_budget or p.budget, max_price)
    extra = sorted(set(extra) | set(c.active_allergens or []))
    query = select(Dish, Restaurant).join(Restaurant, Dish.restaurant_id == Restaurant.id).where(
        Restaurant.city == city, Dish.price <= budget, Restaurant.rating >= min_rating, Dish.rating >= min_rating)
    if q.get('cuisine'):
        query = query.where(Restaurant.cuisine.ilike(f"%{q['cuisine']}%"))
    phrases = normalize_food_query(q.get('query'))
    if phrases:
        query = query.where(or_(*(and_(*(or_(Dish.name.ilike(f'%{word}%'), Restaurant.name.ilike(f'%{word}%'))
                                       for word in phrase.split())) for phrase in phrases)))
    matches = []
    for d, r in db.execute(query.order_by(Dish.rating.desc(), Dish.id)).all():
        if not eligible(d, p, extra, requested_diet) or (c.active_diet and not eligible(d, p, extra, c.active_diet)) or not spice_min <= d.spice_level <= spice_max:
            continue
        if q.get('jain') is True and not d.jain_friendly or q.get('eggetarian') is True and d.veg_type == 'nonveg':
            continue
        if q.get('open_only', True) and not is_open(r) or eta(d, r, p) > max_eta:
            continue
        matches.append(dish_public(d, r, p))
    return {'total': len(matches), 'items': matches[offset:offset + limit]}


def menu(db, uid, rid):
    p = get_profile(db, uid)
    c = db.get(Cart, uid)
    r = db.get(Restaurant, rid)
    demand(r is not None and r.city == p.city, 'NOT_FOUND', 'Restaurant not found in your city', 404)
    dishes = db.scalars(select(Dish).where(Dish.restaurant_id == rid).order_by(Dish.name, Dish.id)).all()
    return {'restaurant': {'id': r.id, 'name': r.name, 'city': r.city, 'cuisine': r.cuisine,
                           'rating': r.rating, 'is_open': is_open(r), 'open_hours': r.open_hours},
            'dishes': [dish_public(d, r, p) for d in dishes if eligible(d, p, c.active_allergens or [], c.active_diet)]}


def cart(db, uid, validate=False):
    p, c = get_profile(db, uid), db.get(Cart, uid)
    rows = db.execute(select(CartItem, Dish, Restaurant).join(Dish, CartItem.dish_id == Dish.id)
                      .join(Restaurant, Dish.restaurant_id == Restaurant.id).where(CartItem.user_id == uid).order_by(Dish.id)).all()
    items, problems = [], []
    for ci, d, r in rows:
        item = dish_public(d, r, p)
        item.update(quantity=ci.quantity, restaurant_name=r.name, restaurant_open=is_open(r))
        items.append(item)
        if not eligible(d, p, c.active_allergens or [], c.active_diet):
            problems.append('Diet or allergen restriction')
        if r.city != p.city:
            problems.append('Restaurant outside delivery city')
        if not is_open(r):
            problems.append('Restaurant closed')
    total = sum(x['price'] * x['quantity'] for x in items)
    budget = int(min(p.budget, c.active_budget or p.budget))
    if total > budget:
        problems.append(f'Budget exceeded: ₹{total} > ₹{budget}' + ('; separate high-value approval also required above ₹2,000' if total > 2000 else ''))
    if validate:
        demand(not problems, 'CART_INVALID', '; '.join(dict.fromkeys(problems)), 409)
    return {'restaurant_id': c.restaurant_id, 'version': c.version, 'items': items, 'total': total,
            'budget': budget, 'budget_remaining': budget - total,
            'active_allergens': c.active_allergens or [], 'active_diet': c.active_diet,
            'eta_minutes': max((x['eta_minutes'] for x in items), default=0),
            'valid': not problems, 'problems': list(dict.fromkeys(problems)), 'simulated': True}


def invalidate_confirmations(db, uid):
    for x in db.scalars(select(Confirmation).where(Confirmation.user_id == uid, Confirmation.consumed_at.is_(None))):
        x.expires_at = utcnow()


def mutate_cart(db, uid, data):
    c = db.execute(select(Cart).where(Cart.user_id == uid).with_for_update()).scalar_one()
    p = get_profile(db, uid)
    operation = data.get('operation', 'add')
    demand(operation in ('add', 'set', 'remove', 'replace'), 'INVALID_OPERATION', 'Use add, set, remove, replace')
    dish_id = data.get('dish_id')
    demand(isinstance(dish_id, str), 'INVALID_INPUT', 'dish_id required')
    d = db.get(Dish, dish_id)
    demand(d is not None, 'NOT_FOUND', 'Dish not found', 404)
    r = db.get(Restaurant, d.restaurant_id)
    if operation != 'remove':
        demand(r.city == p.city and is_open(r), 'RESTAURANT_CLOSED', 'Restaurant closed or outside city', 409)
        demand(eligible(d, p, c.active_allergens or [], c.active_diet), 'DIET_OR_ALLERGEN', 'Dish conflicts with diet or allergens', 409)
        demand(not c.restaurant_id or c.restaurant_id == r.id or operation == 'replace', 'RESTAURANT_CONFLICT', 'Cart has another restaurant; use replace', 409)
    quantity = 0 if operation == 'remove' else integer(data.get('quantity', 1), 1, 20, 'quantity')
    old = {x.dish_id: x.quantity for x in db.scalars(select(CartItem).where(CartItem.user_id == uid))}
    proposed = {} if operation == 'replace' else old.copy()
    if operation == 'remove':
        proposed.pop(dish_id, None)
    elif operation == 'add':
        proposed[dish_id] = proposed.get(dish_id, 0) + quantity
    else:
        proposed[dish_id] = quantity
    demand(all(1 <= n <= 20 for n in proposed.values()), 'QUANTITY_LIMIT', 'Maximum quantity is 20')
    dishes = {x.id: x for x in db.scalars(select(Dish).where(Dish.id.in_(proposed)))} if proposed else {}
    demand(len(dishes) == len(proposed), 'NOT_FOUND', 'Dish not found', 404)
    demand(all(eligible(x, p, c.active_allergens or [], c.active_diet) for x in dishes.values()),
           'DIET_OR_ALLERGEN', 'Cart conflicts with active restrictions', 409)
    restaurants = {x.restaurant_id: db.get(Restaurant, x.restaurant_id) for x in dishes.values()}
    demand(all(r is not None and r.city == p.city and is_open(r) for r in restaurants.values()),
           'RESTAURANT_CLOSED', 'Cart contains a closed or out-of-city restaurant', 409)
    restaurant_ids = {x.restaurant_id for x in dishes.values()}
    demand(len(restaurant_ids) <= 1, 'RESTAURANT_CONFLICT', 'One restaurant per cart', 409)
    budget = c.active_budget or p.budget
    if 'active_budget' in data:
        budget = min(budget, integer(data['active_budget'], 1, p.budget, 'active_budget'))
    total = int(sum(dishes[k].price * n for k, n in proposed.items()))
    demand(total <= min(p.budget, budget), 'BUDGET_EXCEEDED', f'Cart ₹{total} exceeds budget ₹{min(p.budget, budget)}' + ('; high-value approval is separate' if total > 2000 else ''), 409)
    db.query(CartItem).filter(CartItem.user_id == uid).delete()
    db.add_all(CartItem(user_id=uid, dish_id=k, quantity=n) for k, n in proposed.items())
    c.restaurant_id = next(iter(restaurant_ids), None)
    c.version += 1
    c.active_budget = budget if budget < p.budget else None
    invalidate_confirmations(db, uid)
    db.flush()
    return cart(db, uid)


def preview(db, uid):
    c = db.execute(select(Cart).where(Cart.user_id == uid).with_for_update()).scalar_one()
    state, p = cart(db, uid, True), get_profile(db, uid)
    demand(state['items'], 'EMPTY_CART', 'Add a dish first')
    x = Confirmation(id=str(uuid.uuid4()), user_id=uid, cart_version=c.version,
                     profile_version=p.version, constraint_version=c.constraint_version,
                     total=state['total'], expires_at=utcnow() + timedelta(minutes=5))
    db.add(x)
    db.flush()
    return {**state, 'confirmation_id': x.id, 'expires_at': x.expires_at.isoformat(),
            'high_value': x.total > 2000, 'approval_required': x.total > 2000}


def confirmation(db, uid, cid, lock=False):
    query = select(Confirmation).where(Confirmation.id == cid, Confirmation.user_id == uid)
    if lock:
        query = query.with_for_update()
    x = db.scalar(query)
    demand(x is not None and x.consumed_at is None and x.expires_at > utcnow(),
           'INVALID_CONFIRMATION', 'Confirmation invalid, expired or used', 409)
    c, p = db.get(Cart, uid), get_profile(db, uid)
    state = cart(db, uid, True)
    demand(state['items'] and x.cart_version == c.version and x.profile_version == p.version and
           x.constraint_version == c.constraint_version and x.total == state['total'],
           'STALE_CONFIRMATION', 'Cart, profile or total changed', 409)
    return x, state


def approve_high_value(db, uid, cid):
    x, state = confirmation(db, uid, cid, True)
    demand(state['total'] > 2000, 'NOT_HIGH_VALUE', 'Extra approval is only for totals above ₹2,000')
    x.high_value_approved_at = utcnow()
    return {'confirmation_id': cid, 'high_value_approved': True}


def approve_genie(db, uid, cid):
    x, _ = confirmation(db, uid, cid, True)
    x.genie_approved_at = utcnow()
    return {'confirmation_id': cid, 'genie_approved': True}


def place(db, uid, cid, require_genie=False):
    demand(bool(cid), 'CONFIRMATION_REQUIRED', 'Preview and confirm first')
    c = db.execute(select(Cart).where(Cart.user_id == uid).with_for_update()).scalar_one()
    x, state = confirmation(db, uid, cid, True)
    demand(state['total'] <= 2000 or x.high_value_approved_at is not None,
           'HIGH_VALUE_APPROVAL', 'Separate high-value approval required', 409)
    if require_genie:
        demand(x.genie_approved_at is not None, 'GENIE_APPROVAL', 'New explicit user approval required', 409)
    oid = str(uuid.uuid4())
    order = Order(id=oid, user_id=uid, restaurant_id=c.restaurant_id, total=state['total'],
                  eta_minutes=state['eta_minutes'], confirmation_id=cid)
    db.add(order)
    db.flush()
    for item in state['items']:
        db.add(OrderItem(order_id=oid, dish_id=item['id'], name=item['name'], price=item['price'], quantity=item['quantity']))
    x.consumed_at = utcnow()
    db.query(CartItem).filter(CartItem.user_id == uid).delete()
    c.restaurant_id, c.active_budget, c.active_allergens, c.active_diet = None, None, [], None
    c.version += 1
    db.flush()
    return get_order(db, uid, oid)


def get_order(db, uid, oid):
    x = db.scalar(select(Order).where(Order.id == oid, Order.user_id == uid))
    demand(x is not None, 'NOT_FOUND', 'Order not found', 404)
    elapsed = (utcnow() - x.placed_at).total_seconds() / 60
    if x.cancelled_at:
        status = 'CANCELLED'
    elif elapsed < 1:
        status = 'PLACED'
    elif elapsed < 2:
        status = 'ACCEPTED'
    elif elapsed < x.eta_minutes * .55:
        status = 'PREPARING'
    elif elapsed < x.eta_minutes:
        status = 'OUT_FOR_DELIVERY'
    else:
        status = 'DELIVERED'
    items = db.scalars(select(OrderItem).where(OrderItem.order_id == oid)).all()
    return {'id': x.id, 'restaurant_id': x.restaurant_id, 'total': int(x.total),
            'eta_minutes': x.eta_minutes, 'placed_at': x.placed_at.isoformat(),
            'status': status, 'remaining_minutes': max(0, math.ceil(x.eta_minutes - elapsed)) if status != 'CANCELLED' else 0,
            'simulated': True, 'items': [{'dish_id': i.dish_id, 'name': i.name, 'price': int(i.price), 'quantity': i.quantity} for i in items]}


def orders(db, uid):
    ids = db.scalars(select(Order.id).where(Order.user_id == uid).order_by(Order.placed_at.desc())).all()
    return [get_order(db, uid, oid) for oid in ids]


def cancel(db, uid, oid):
    x = db.scalar(select(Order).where(Order.id == oid, Order.user_id == uid).with_for_update())
    demand(x is not None, 'NOT_FOUND', 'Order not found', 404)
    demand(get_order(db, uid, oid)['status'] in ('PLACED', 'ACCEPTED'),
           'CANCELLATION_CLOSED', 'Only placed or accepted orders can be cancelled', 409)
    x.cancelled_at = utcnow()
    db.flush()
    return get_order(db, uid, oid)
