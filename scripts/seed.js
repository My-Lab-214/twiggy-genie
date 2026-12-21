import fs from 'node:fs';
import { openDb } from '../backend/db.js';
export function seed(db = openDb()) {
  const restaurants = JSON.parse(fs.readFileSync(new URL('../dataset/restaurants.json', import.meta.url)));
  const dishes = JSON.parse(fs.readFileSync(new URL('../dataset/dishes.json', import.meta.url)));
  const r = db.prepare(`INSERT INTO restaurants VALUES(?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,city=excluded.city,cuisine=excluded.cuisine,description=excluded.description,lat=excluded.lat,lng=excluded.lng,rating=excluded.rating,open_hours=excluded.open_hours,is_open=excluded.is_open,price_band=excluded.price_band`);
  const d = db.prepare(`INSERT INTO dishes VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET restaurant_id=excluded.restaurant_id,name=excluded.name,veg_type=excluded.veg_type,jain_friendly=excluded.jain_friendly,spice_level=excluded.spice_level,allergens=excluded.allergens,price=excluded.price,prep_minutes=excluded.prep_minutes,rating=excluded.rating`);
  db.exec('BEGIN');
  try {
    for (const x of restaurants) r.run(x.id,x.name,x.city,x.cuisine,x.description,x.lat,x.lng,x.rating,x.open_hours,+x.is_open,x.price_band);
    for (const x of dishes) d.run(x.id,x.restaurant_id,x.name,x.veg_type,+x.jain_friendly,x.spice_level,JSON.stringify(x.allergens),x.price,x.prep_minutes,x.rating);
    db.exec('COMMIT');
  } catch(e) { db.exec('ROLLBACK'); throw e; }
  return { restaurants: restaurants.length, dishes: dishes.length };
}
if (process.argv[1] && import.meta.url === new URL(`file:///${process.argv[1].replaceAll('\\','/')}`).href) console.log(seed());
