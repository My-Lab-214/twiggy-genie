"""Idempotent dataset import. Existing commerce rows are never cleared."""
import json
import hashlib
from pathlib import Path
from sqlalchemy.dialects.postgresql import insert
from backend.app.db import Restaurant, Dish, session

ROOT = Path(__file__).resolve().parents[2]
CHECKSUMS = {
    'restaurants.json': '4b5456c2fc5d90e8f641a93bf0ed376503597e3eab25f3b7b5b1142235eaed08',
    'dishes.json': 'c83e1dea36bc499cc46e5b01205694a7c3315d16720ab6caea08b3ed15b15c23',
    'intents.json': '9135aee90a94cc974c912253203610d96d07e3c94f9afa4b1b42bd012df0a2bc',
}


def seed():
    for filename, expected in CHECKSUMS.items():
        actual = hashlib.sha256((ROOT / 'dataset' / filename).read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f'Dataset checksum mismatch: {filename}')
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
