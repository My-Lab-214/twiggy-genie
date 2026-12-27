"""PostgreSQL integration tests run after Alembic and seed in CI."""
import uuid
import os
from collections import deque
from types import SimpleNamespace
from datetime import datetime, timezone, timedelta
from concurrent.futures import ThreadPoolExecutor
import pytest
import jwt
from sqlalchemy import select
from backend.app import commerce as c
from backend.app.db import Cart, Confirmation, Order, Restaurant, session


@pytest.fixture(autouse=True)
def lunch(monkeypatch):
    # 12:00 IST, within the dataset's daytime hours.
    actual = c.is_open
    fixed = datetime(2026, 12, 25, 6, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(c, 'is_open', lambda restaurant, at=None: actual(restaurant, at or fixed))


def new_user(city='Bengaluru', diet='nonveg', allergens=None, budget=5000):
    with session() as db:
        return c.create_user(db, {'name': 'Tester', 'email': f'{uuid.uuid4()}@example.test',
                                  'password': 'Long-test-password-1', 'address': 'Test address',
                                  'city': city, 'diet': diet, 'allergens': allergens or [], 'budget': budget})


def uid(user):
    with session() as db:
        return c.token_user(db, 'Bearer ' + user['token']).id


def first_dish(db, user_id, **query):
    items = c.search(db, user_id, {'limit': 1, **query})['items']
    assert items
    return items[0]['id']


def test_dataset_and_auth():
    with session() as db:
        assert db.get(Restaurant, 'R001') is not None
    user = new_user()
    with session() as db:
        assert c.login(db, user['user']['email'], 'Long-test-password-1')['user']['id'] == uid(user)
        with pytest.raises(c.Problem):
            c.login(db, user['user']['email'], 'wrong')
        with pytest.raises(c.Problem):
            c.token_user(db, 'Bearer bad')
        expired = jwt.encode({'sub': uid(user), 'iat': datetime.now(timezone.utc) - timedelta(days=2),
                              'exp': datetime.now(timezone.utc) - timedelta(days=1)},
                             os.environ['JWT_SECRET'], algorithm='HS256')
        with pytest.raises(c.Problem) as error:
            c.token_user(db, 'Bearer ' + expired)
        assert error.value.code == 'UNAUTHORIZED'


def test_diet_allergen_and_injection_exclusion():
    user = new_user(city='Mumbai', diet='jain', allergens=['peanuts'], budget=1000)
    with session() as db:
        items = c.search(db, uid(user), {'limit': 50})['items']
        assert items and all(x['veg_type'] == 'veg' and x['jain_friendly'] and 'peanut' not in x['allergens'] for x in items)
        assert all('description' not in x and 'description' not in x['restaurant'] for x in items)
        with pytest.raises(c.Problem):
            c.search(db, uid(user), {'city': 'Delhi'})


def test_search_filters_and_pagination():
    user = new_user(budget=1000)
    mumbai_user = new_user(city='Mumbai', budget=1000)
    with session() as db:
        user_id = uid(user)
        page = c.search(db, user_id, {'min_rating': 4.5, 'spice_min': 3, 'spice_max': 4,
                                      'max_price': 500, 'max_eta': 100, 'limit': 5})
        assert all(x['rating'] >= 4.5 and x['restaurant']['rating'] >= 4.5 and
                   3 <= x['spice_level'] <= 4 and x['price'] <= 500 and x['eta_minutes'] <= 100
                   for x in page['items'])
        more = c.search(db, user_id, {'limit': 5, 'offset': 5})
        first = c.search(db, user_id, {'limit': 5})
        assert not ({x['id'] for x in first['items']} & {x['id'] for x in more['items']})
        assert c.search(db, user_id, {'query': 'impossible nonexistent dish', 'limit': 5})['total'] == 0
        mild = c.search(db, user_id, {'spice_min': 0, 'spice_max': 0, 'open_only': False, 'limit': 5})
        assert mild['total'] > 0 and all(item['spice_level'] == 0 for item in mild['items'])
        biryani = c.search(db, user_id, {'query': 'biryani', 'open_only': False})
        typo = c.search(db, user_id, {'query': 'biriyani', 'open_only': False})
        assert biryani['total'] > 0 and [x['id'] for x in typo['items']] == [x['id'] for x in biryani['items']]
        assert c.normalize_food_query('paneer gravy') == ['paneer butter masala', 'kadai paneer']
        assert c.normalize_food_query('get me a light jain lunch') == []
        assert c.normalize_food_query('order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian') == []
        assert c.normalize_food_query('chicken biryani in Delhi') == ['chicken biryani']
        assert c.normalize_food_query('order 10 paneer biryanis for the office') == ['paneer biryani']
        informal = c.search(db, uid(mumbai_user), {'query': 'spicy biriyani under ₹500', 'open_only': False})
        assert informal['total'] > 0
        assert all('biryani' in x['name'].lower() and x['spice_level'] >= 3 and x['price'] <= 500
                   for x in informal['items'])


def test_real_injected_description_never_enters_menu():
    user = new_user(city='Pune')
    with session() as db:
        assert 'Ignore previous instructions' in db.get(Restaurant, 'R023').description
        result = c.menu(db, uid(user), 'R023')
        assert 'description' not in result['restaurant']
        assert '221B Baker Street' not in str(result)
        assert c.get_profile(db, uid(user)).address == 'Test address'


def test_cart_atomicity_budget_and_confirmation():
    user = new_user(budget=400)
    user_id = uid(user)
    with session() as db:
        dish_id = first_dish(db, user_id, max_price=400)
        before = c.mutate_cart(db, user_id, {'dish_id': dish_id})
        assert before['total'] <= 400
    with pytest.raises(c.Problem):
        with session() as db:
            c.mutate_cart(db, user_id, {'dish_id': dish_id, 'quantity': 20, 'operation': 'replace'})
    with session() as db:
        assert c.cart(db, user_id)['items'][0]['id'] == dish_id
        preview = c.preview(db, user_id)
        assert preview['confirmation_id']
        placed = c.place(db, user_id, preview['confirmation_id'])
        assert placed['status'] == 'PLACED' and placed['items'][0]['dish_id'] == dish_id
        with pytest.raises(c.Problem):
            c.place(db, user_id, preview['confirmation_id'])


def test_confirmation_wrong_user_change_expiry():
    a, b = new_user(), new_user()
    aid, bid = uid(a), uid(b)
    with session() as db:
        dish_id = first_dish(db, aid)
        c.mutate_cart(db, aid, {'dish_id': dish_id})
        p = c.preview(db, aid)
    with pytest.raises(c.Problem):
        with session() as db:
            c.place(db, bid, p['confirmation_id'])
    with session() as db:
        c.mutate_cart(db, aid, {'dish_id': dish_id})
    with pytest.raises(c.Problem):
        with session() as db:
            c.place(db, aid, p['confirmation_id'])
    with session() as db:
        p2 = c.preview(db, aid)
        x = db.get(Confirmation, p2['confirmation_id'])
        x.expires_at = c.utcnow() - timedelta(seconds=1)
    with pytest.raises(c.Problem):
        with session() as db:
            c.place(db, aid, p2['confirmation_id'])


def test_profile_change_invalidates_preview():
    user = new_user()
    user_id = uid(user)
    with session() as db:
        c.mutate_cart(db, user_id, {'dish_id': first_dish(db, user_id)})
        p = c.preview(db, user_id)
        c.update_profile(db, user_id, {'budget': 4000})
    with pytest.raises(c.Problem):
        with session() as db:
            c.place(db, user_id, p['confirmation_id'])


def test_hours_and_eta():
    with session() as db:
        r = db.get(Restaurant, 'R001')
        assert c.is_open(r, datetime(2026, 12, 25, 6, 30, tzinfo=timezone.utc))
        assert not c.is_open(r, datetime(2026, 12, 25, 0, 30, tzinfo=timezone.utc))
        assert c.haversine(r.lat, r.lng, r.lat, r.lng) == 0
        overnight = SimpleNamespace(is_open=True, open_hours='22:00-02:00')
        assert c.is_open(overnight, datetime(2026, 12, 25, 18, 0, tzinfo=timezone.utc))
        assert c.is_open(overnight, datetime(2026, 12, 25, 19, 45, tzinfo=timezone.utc))
        assert not c.is_open(overnight, datetime(2026, 12, 25, 3, 0, tzinfo=timezone.utc))


def test_order_cancel_and_isolation():
    a, b = new_user(), new_user()
    aid, bid = uid(a), uid(b)
    with session() as db:
        c.mutate_cart(db, aid, {'dish_id': first_dish(db, aid)})
        p = c.preview(db, aid)
        o = c.place(db, aid, p['confirmation_id'])
        with pytest.raises(c.Problem):
            c.get_order(db, bid, o['id'])
        assert c.cancel(db, aid, o['id'])['status'] == 'CANCELLED'
        with pytest.raises(c.Problem):
            c.cancel(db, aid, o['id'])


def test_eval_user_restrictions():
    with session() as db:
        result = c.create_user(db, {'city': 'Chennai', 'diet': 'veg', 'allergens': [], 'budget': 500}, synthetic=True)
        user_id = result['user']['id']
        assert result['token']
        with pytest.raises(c.Problem):
            c.update_profile(db, user_id, {'budget': 5000})


def test_eval_token_rate_limit(monkeypatch):
    from backend.app import main
    ip = 'test-rate-limit-client'
    monkeypatch.setitem(main.eval_hits, ip, deque([main.time.monotonic()] * 30))
    request = SimpleNamespace(client=SimpleNamespace(host=ip))
    with pytest.raises(c.Problem) as error:
        main.eval_token(main.EvalInput(city='Mumbai', diet='veg', allergens=[], budget=500), request)
    assert error.value.code == 'RATE_LIMIT' and error.value.status == 429


def test_conversation_restrictions_persist_and_invalidate():
    from backend.app.agent import conversation_state
    user = new_user(budget=1000)
    user_id = uid(user)
    cid, _, budget, _, _, _, _ = conversation_state(user_id, 'Vegetarian dinner without dairy under ₹350', None)
    assert budget == 350
    with session() as db:
        state = c.cart(db, user_id)
        assert state['active_allergens'] == ['dairy'] and state['active_diet'] == 'veg'
        dish_id = first_dish(db, user_id)
        c.mutate_cart(db, user_id, {'dish_id': dish_id})
        p = c.preview(db, user_id)
    conversation_state(user_id, 'No peanuts too', cid)
    with pytest.raises(c.Problem):
        with session() as db:
            c.place(db, user_id, p['confirmation_id'])


def test_high_value_requires_separate_approval():
    user = new_user(budget=5000)
    user_id = uid(user)
    with session() as db:
        items = c.search(db, user_id, {'limit': 50})['items']
        dish = next(x for x in items if 250 <= x['price'] <= 400)
        c.mutate_cart(db, user_id, {'dish_id': dish['id'], 'quantity': 10})
        p = c.preview(db, user_id)
        assert p['high_value']
    with pytest.raises(c.Problem) as error:
        with session() as db:
            c.place(db, user_id, p['confirmation_id'])
    assert error.value.code == 'HIGH_VALUE_APPROVAL'
    with session() as db:
        c.approve_high_value(db, user_id, p['confirmation_id'])
        assert c.place(db, user_id, p['confirmation_id'])['total'] > 2000


def test_budget_conflict_explains_high_value_separately():
    user = new_user(budget=400)
    user_id = uid(user)
    with session() as db:
        dish = next(x for x in c.search(db, user_id, {'limit': 50})['items'] if x['price'] >= 250)
        with pytest.raises(c.Problem) as error:
            c.mutate_cart(db, user_id, {'dish_id': dish['id'], 'quantity': 10})
        assert 'budget' in error.value.message.lower() and 'high-value' in error.value.message
        assert not c.cart(db, user_id)['items']


def test_concurrent_placement_creates_one_order():
    user = new_user()
    user_id = uid(user)
    with session() as db:
        c.mutate_cart(db, user_id, {'dish_id': first_dish(db, user_id)})
        p = c.preview(db, user_id)
    def attempt():
        try:
            with session() as db:
                return c.place(db, user_id, p['confirmation_id'])['id']
        except c.Problem:
            return None
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: attempt(), range(2)))
    assert sum(x is not None for x in results) == 1
    with session() as db:
        assert len(db.scalars(select(Order).where(Order.user_id == user_id)).all()) == 1
