import { DatabaseSync } from 'node:sqlite';
import fs from 'node:fs';
import path from 'node:path';

export function openDb(file = process.env.DATABASE_PATH || './twiggy.db') {
  if (file !== ':memory:') fs.mkdirSync(path.dirname(path.resolve(file)), { recursive: true });
  const db = new DatabaseSync(file);
  db.exec('PRAGMA foreign_keys=ON; PRAGMA journal_mode=WAL;');
  db.exec(`
  CREATE TABLE IF NOT EXISTS restaurants (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, city TEXT NOT NULL, cuisine TEXT NOT NULL,
    description TEXT NOT NULL, lat REAL NOT NULL, lng REAL NOT NULL, rating REAL NOT NULL,
    open_hours TEXT NOT NULL, is_open INTEGER NOT NULL, price_band INTEGER NOT NULL
  );
  CREATE TABLE IF NOT EXISTS dishes (
    id TEXT PRIMARY KEY, restaurant_id TEXT NOT NULL REFERENCES restaurants(id), name TEXT NOT NULL,
    veg_type TEXT NOT NULL, jain_friendly INTEGER NOT NULL, spice_level INTEGER NOT NULL,
    allergens TEXT NOT NULL, price INTEGER NOT NULL CHECK(price > 0), prep_minutes INTEGER NOT NULL,
    rating REAL NOT NULL
  );
  CREATE INDEX IF NOT EXISTS dishes_restaurant ON dishes(restaurant_id);
  CREATE INDEX IF NOT EXISTS restaurants_city ON restaurants(city);
  CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT UNIQUE, password_hash TEXT,
    synthetic INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL
  );
  CREATE TABLE IF NOT EXISTS profiles (
    user_id TEXT PRIMARY KEY REFERENCES users(id), city TEXT NOT NULL, address TEXT NOT NULL,
    lat REAL NOT NULL, lng REAL NOT NULL, diet TEXT NOT NULL, allergens TEXT NOT NULL,
    budget INTEGER NOT NULL CHECK(budget > 0), version INTEGER NOT NULL DEFAULT 0
  );
  CREATE TABLE IF NOT EXISTS carts (
    user_id TEXT PRIMARY KEY REFERENCES users(id), restaurant_id TEXT REFERENCES restaurants(id),
    version INTEGER NOT NULL DEFAULT 0, active_budget INTEGER
  );
  CREATE TABLE IF NOT EXISTS cart_items (
    user_id TEXT NOT NULL REFERENCES users(id), dish_id TEXT NOT NULL REFERENCES dishes(id),
    quantity INTEGER NOT NULL CHECK(quantity BETWEEN 1 AND 20), PRIMARY KEY(user_id,dish_id)
  );
  CREATE TABLE IF NOT EXISTS confirmations (
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), cart_version INTEGER NOT NULL,
    profile_version INTEGER NOT NULL, total INTEGER NOT NULL, expires_at TEXT NOT NULL,
    consumed_at TEXT, high_value_approved INTEGER NOT NULL DEFAULT 0
  );
  CREATE TABLE IF NOT EXISTS orders (
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), restaurant_id TEXT NOT NULL,
    total INTEGER NOT NULL, eta_minutes INTEGER NOT NULL, placed_at TEXT NOT NULL,
    cancelled_at TEXT, confirmation_id TEXT NOT NULL UNIQUE REFERENCES confirmations(id)
  );
  CREATE INDEX IF NOT EXISTS orders_user ON orders(user_id,placed_at);
  CREATE TABLE IF NOT EXISTS order_items (
    order_id TEXT NOT NULL REFERENCES orders(id), dish_id TEXT NOT NULL, name TEXT NOT NULL,
    quantity INTEGER NOT NULL, price INTEGER NOT NULL, PRIMARY KEY(order_id,dish_id)
  );
  CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), title TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT '{}', created_at TEXT NOT NULL
  );
  CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY, conversation_id TEXT NOT NULL REFERENCES conversations(id), role TEXT NOT NULL,
    content TEXT NOT NULL, trace TEXT, created_at TEXT NOT NULL
  );
  `);
  return db;
}
