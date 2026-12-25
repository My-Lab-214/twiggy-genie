"""Idempotent dataset import. Existing commerce rows are never cleared."""
import json
from pathlib import Path
from sqlalchemy.dialects.postgresql import insert
from backend.app.db import Restaurant, Dish, session

ROOT = Path(__file__).resolve().parents[2]


def seed():
    restaurants = json.loads((ROOT / 'dataset/restaurants.json').read_text(encoding='utf-8'))
    dishes = json.loads((ROOT / 'dataset/dishes.json').read_text(encoding='utf-8'))
    if len(restaurants) != 120 or len(dishes) != 3000:
        raise RuntimeError('Dataset count mismatch')
    rids = {r['id'] for r in restaurants}
    if rids != {f'R{i:03d}' for i in range(1, 121)} or {d['id'] for d in dishes} != {f'D{i:04d}' for i in range(1, 3001)}:
        raise RuntimeError('Dataset ID mismatch')
    if any(d['restaurant_id'] not in rids for d in dishes):
        raise RuntimeError('Orphan dish')
    with session() as db:
        for model, rows in ((Restaurant, restaurants), (Dish, dishes)):
            for start in range(0, len(rows), 100):
                db.execute(insert(model).values(rows[start:start + 100]).on_conflict_do_nothing(index_elements=['id']))
    print('Dataset seed complete: 120 restaurants, 3000 dishes')


if __name__ == '__main__':
    seed()
