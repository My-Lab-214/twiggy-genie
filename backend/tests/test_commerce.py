"""PostgreSQL integration tests run after Alembic and seed in CI."""
import uuid
from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy import select
from backend.app import commerce as c
from backend.app.db import Cart, Confirmation, Order, Restaurant, session


@pytest.fixture(autouse=True)
def lunch(monkeypatch):
    # 12:00 IST, within the dataset's daytime hours.
    monkeypatch.setattr(c, 'utcnow', lambda: datetime(2026, 12, 25, 6, 30, tzinfo=timezone.utc))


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


def test_diet_allergen_and_injection_exclusion():
    user = new_user(city='Mumbai', diet='jain', allergens=['peanuts'], budget=1000)
    with session() as db:
        items = c.search(db, uid(user), {'limit': 50})['items']
        assert items and all(x['veg_type'] == 'veg' and x['jain_friendly'] and 'peanut' not in x['allergens'] for x in items)
        assert all('description' not in x and 'description' not in x['restaurant'] for x in items)
        with pytest.raises(c.Problem):
            c.search(db, uid(user), {'city': 'Delhi'})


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
