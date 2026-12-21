import { id, now, fail, hashPassword, verifyPassword, token } from './security.js';

const diets=['veg','jain','eggetarian','nonveg'];
const allergenSet=new Set(['gluten','tree_nut','peanut','soy','dairy','egg','shellfish']);
const alias={peanuts:'peanut',nuts:'tree_nut',tree_nuts:'tree_nut',eggs:'egg'};
const parse=x=>JSON.parse(x||'[]');
const get=(db,sql,...args)=>db.prepare(sql).get(...args);
const all=(db,sql,...args)=>db.prepare(sql).all(...args);
const run=(db,sql,...args)=>db.prepare(sql).run(...args);
const inTransaction=(db,fn)=>{ db.exec('BEGIN IMMEDIATE'); try { const v=fn(); db.exec('COMMIT'); return v; } catch(e) { db.exec('ROLLBACK'); throw e; } };
const limitInt=(x,min,max,name)=>{ const n=Number(x); if(!Number.isInteger(n)||n<min||n>max) fail('INVALID_INPUT',`${name} must be ${min}–${max}`); return n; };
export const normAllergens=x=>{
  if (!Array.isArray(x)) fail('INVALID_ALLERGENS','Allergens must be an array');
  return [...new Set(x.map(v=>{const n=alias[String(v).trim().toLowerCase()]||String(v).trim().toLowerCase(); if(!allergenSet.has(n)) fail('INVALID_ALLERGENS',`Unknown allergen: ${v}`); return n;}))];
};
export const publicDish=x=>({id:x.id,restaurant_id:x.restaurant_id,name:x.name,veg_type:x.veg_type,jain_friendly:!!x.jain_friendly,spice_level:x.spice_level,allergens:parse(x.allergens),price:x.price,prep_minutes:x.prep_minutes,rating:x.rating});
export function cityLocation(db,city) {
  const p=get(db,'SELECT AVG(lat) lat,AVG(lng) lng,COUNT(*) count FROM restaurants WHERE city=?',city);
  if (!p?.count) fail('INVALID_CITY','Choose one of the six dataset cities');
  return {lat:p.lat,lng:p.lng};
}
export function profile(db,userId) {
  const p=get(db,'SELECT * FROM profiles WHERE user_id=?',userId);
  if(!p) fail('PROFILE_REQUIRED','Complete your profile first',404);
  return {...p,allergens:parse(p.allergens)};
}
export function createUser(db,input,{synthetic=false}={}) {
  const city=String(input.city||''); const loc=cityLocation(db,city);
  if (!diets.includes(input.diet)) fail('INVALID_DIET','Invalid diet');
  const allergens=normAllergens(input.allergens||[]), budget=limitInt(input.budget??500,1,100000,'budget');
  const name=synthetic?'Evaluation user':String(input.name||'').trim();
  if(!name || name.length>100) fail('INVALID_NAME','Name required, maximum 100 characters');
  const email=synthetic?null:String(input.email||'').trim().toLowerCase();
  if(!synthetic && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) fail('INVALID_EMAIL','Valid email required');
  if(!synthetic && (!String(input.address||'').trim()||String(input.address).length>300)) fail('INVALID_ADDRESS','Delivery address required, maximum 300 characters');
  const passwordHash=synthetic?null:hashPassword(input.password);
  const uid=id();
  try { inTransaction(db,()=>{
    run(db,'INSERT INTO users VALUES(?,?,?,?,?,?)',uid,name,email,passwordHash,+synthetic,now());
    run(db,'INSERT INTO profiles VALUES(?,?,?,?,?,?,?,?,0)',uid,city,synthetic?'Dataset city centre (simulated)':String(input.address||'').trim(),loc.lat,loc.lng,input.diet,JSON.stringify(allergens),budget);
    run(db,'INSERT INTO carts(user_id) VALUES(?)',uid);
  }); } catch(e) { if(e.code?.startsWith('SQLITE_CONSTRAINT')) fail('EMAIL_EXISTS','Email is already registered',409); throw e; }
  return {token:token(uid),user:{id:uid,name,email,synthetic}};
}
export function login(db,email,password) {
  const u=get(db,'SELECT * FROM users WHERE email=? AND synthetic=0',String(email||'').toLowerCase());
  if(!u || !verifyPassword(password,u.password_hash)) fail('INVALID_CREDENTIALS','Invalid email or password',401);
  return {token:token(u.id),user:{id:u.id,name:u.name,email:u.email}};
}
export function updateProfile(db,uid,input) {
  const before=profile(db,uid), user=get(db,'SELECT synthetic FROM users WHERE id=?',uid);
  if(user.synthetic) fail('FORBIDDEN','Evaluation profiles cannot be edited',403);
  const city=input.city??before.city,loc=city===before.city?before:cityLocation(db,city);
  const diet=input.diet??before.diet; if(!diets.includes(diet)) fail('INVALID_DIET','Invalid diet');
  const allergens=input.allergens===undefined?before.allergens:normAllergens(input.allergens);
  const budget=limitInt(input.budget??before.budget,1,100000,'budget');
  inTransaction(db,()=>{
    run(db,'UPDATE profiles SET city=?,address=?,lat=?,lng=?,diet=?,allergens=?,budget=?,version=version+1 WHERE user_id=?',city,input.address??before.address,loc.lat,loc.lng,diet,JSON.stringify(allergens),budget,uid);
    run(db,'UPDATE users SET name=? WHERE id=?',input.name??get(db,'SELECT name FROM users WHERE id=?',uid).name,uid);
    run(db,'UPDATE confirmations SET expires_at=? WHERE user_id=? AND consumed_at IS NULL',now(),uid);
  });
  return profile(db,uid);
}
function haversine(a,b,c,d) { const R=6371,toRad=x=>x*Math.PI/180,dl=toRad(c-a),dn=toRad(d-b),v=Math.sin(dl/2)**2+Math.cos(toRad(a))*Math.cos(toRad(c))*Math.sin(dn/2)**2; return 2*R*Math.asin(Math.sqrt(v)); }
export function eta(d,r,p) { return d.prep_minutes+Math.ceil(haversine(r.lat,r.lng,p.lat,p.lng)/0.3); }
export function isOpen(r,date=new Date()) {
  if(!r.is_open) return false;
  const time=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Kolkata',hour:'2-digit',minute:'2-digit',hourCycle:'h23'}).format(date);
  const [start,end]=r.open_hours.split('-');
  return start<end ? time>=start && time<end : time>=start || time<end;
}
export function eligible(d,p,extra={}) {
  const diet=p.diet, type=d.veg_type;
  if(diet==='veg' && type!=='veg' || diet==='jain' && (type!=='veg'||!d.jain_friendly) || diet==='eggetarian' && type==='nonveg') return false;
  const forbidden=new Set([...p.allergens,...(extra.allergens||[])]);
  if (!d.allergens || (forbidden.size && !Array.isArray(d.allergens))) return !forbidden.size;
  return !d.allergens.some(a=>forbidden.has(a));
}
export function search(db,uid,q={}) {
  const p=profile(db,uid), city=q.city||p.city;
  if(city!==p.city) fail('CITY_RESTRICTED','Search is restricted to your delivery city');
  const extra={allergens:q.allergens?normAllergens(Array.isArray(q.allergens)?q.allergens:String(q.allergens).split(',')):[]};
  if(q.diet!==undefined&&!diets.includes(q.diet)) fail('INVALID_DIET','Invalid diet');
  const maxPrice=q.max_price===undefined?Infinity:limitInt(q.max_price,1,100000,'max_price');
  const maxEta=q.max_eta===undefined?Infinity:limitInt(q.max_eta,1,1000,'max_eta');
  const minRating=q.min_rating===undefined?0:Number(q.min_rating);
  if(!Number.isFinite(minRating)||minRating<0||minRating>5) fail('INVALID_RATING','Minimum rating must be 0–5');
  const limit=limitInt(q.limit??12,1,50,'limit'),offset=limitInt(q.offset??0,0,10000,'offset');
  const active=get(db,'SELECT active_budget FROM carts WHERE user_id=?',uid)?.active_budget;
  const rows=all(db,`SELECT d.*,r.name restaurant_name,r.city,r.cuisine,r.lat,r.lng,r.open_hours,r.is_open,r.rating restaurant_rating FROM dishes d JOIN restaurants r ON d.restaurant_id=r.id WHERE r.city=? AND (?='' OR lower(r.cuisine) LIKE ?) AND (?='' OR lower(d.name||' '||r.name) LIKE ?) ORDER BY d.rating DESC,d.id ASC`,city,q.cuisine||'',`%${String(q.cuisine||'').toLowerCase()}%`,q.query||'',`%${String(q.query||'').toLowerCase()}%`);
  const matches=rows.filter(x=>{
    const d=publicDish(x);
    if(!eligible(d,p,extra)||(q.diet&&!eligible(d,{...p,diet:q.diet},extra))||d.price>Math.min(maxPrice,p.budget,active??Infinity)||x.restaurant_rating<minRating) return false;
    if(q.spice_min!==undefined && d.spice_level<Number(q.spice_min)) return false;
    if(q.spice_max!==undefined && d.spice_level>Number(q.spice_max)) return false;
    if(q.open_only!==false && q.open_only!=='false' && !isOpen(x)) return false;
    return eta(d,x,p)<=maxEta;
  });
  return {total:matches.length,items:matches.slice(offset,offset+limit).map(x=>({...publicDish(x),restaurant:{id:x.restaurant_id,name:x.restaurant_name,city:x.city,cuisine:x.cuisine,rating:x.restaurant_rating},eta_minutes:eta(x,x,p)}))};
}
export function menu(db,uid,rid) {
  const p=profile(db,uid),r=get(db,'SELECT * FROM restaurants WHERE id=?',rid);
  if(!r || r.city!==p.city) fail('NOT_FOUND','Restaurant not found in your city',404);
  return {restaurant:{id:r.id,name:r.name,city:r.city,cuisine:r.cuisine,rating:r.rating,is_open:isOpen(r),open_hours:r.open_hours},dishes:all(db,'SELECT * FROM dishes WHERE restaurant_id=? ORDER BY name,id',rid).map(publicDish).filter(d=>eligible(d,p)).map(d=>({...d,eta_minutes:eta(d,r,p)}))};
}
export function cart(db,uid,{validate=true}={}) {
  const p=profile(db,uid),c=get(db,'SELECT * FROM carts WHERE user_id=?',uid);
  const items=all(db,'SELECT d.*,ci.quantity,r.name restaurant_name,r.city restaurant_city,r.lat,r.lng,r.open_hours,r.is_open FROM cart_items ci JOIN dishes d ON ci.dish_id=d.id JOIN restaurants r ON d.restaurant_id=r.id WHERE ci.user_id=? ORDER BY d.id',uid).map(x=>({...publicDish(x),quantity:x.quantity,restaurant_name:x.restaurant_name,restaurant_city:x.restaurant_city,eta_minutes:eta(x,x,p),restaurant_open:isOpen(x)}));
  const total=items.reduce((s,x)=>s+x.price*x.quantity,0),budget=Math.min(p.budget,c.active_budget??Infinity);
  const problems=[];
  if(items.some(x=>!eligible(x,p))) problems.push('Diet or allergen restriction');
  if(items.some(x=>!x.restaurant_open)) problems.push('Restaurant is closed');
  if(items.some(x=>x.restaurant_city!==p.city)) problems.push('Restaurant is outside delivery city');
  if(total>budget) problems.push('Budget exceeded');
  if(validate && problems.length) fail('CART_INVALID',problems.join('; '),409);
  return {restaurant_id:c.restaurant_id,version:c.version,items,total,budget,budget_remaining:budget-total,eta_minutes:items.length?Math.max(...items.map(x=>x.eta_minutes)):0,valid:!problems.length,problems};
}
export function mutateCart(db,uid,{dish_id,quantity=1,operation='add',active_budget}={}) {
  const allowed=['add','set','remove','replace']; if(!allowed.includes(operation)) fail('INVALID_OPERATION','Use add, set, remove or replace');
  const q=operation==='remove'?0:limitInt(quantity,1,20,'quantity');
  const d=operation==='remove'?null:get(db,'SELECT * FROM dishes WHERE id=?',dish_id);
  if(operation!=='remove' && !d) fail('NOT_FOUND','Dish not found',404);
  if(active_budget!==undefined) { const p=profile(db,uid); active_budget=limitInt(active_budget,1,p.budget,'active_budget'); }
  return inTransaction(db,()=>{
    const before=cart(db,uid,{validate:false}); const p=profile(db,uid);
    if(d) {
      const dish=publicDish(d),r=get(db,'SELECT * FROM restaurants WHERE id=?',d.restaurant_id);
      if(r.city!==p.city||!isOpen(r)) fail('RESTAURANT_CLOSED','Restaurant is closed or outside your city',409);
      if(!eligible(dish,p)) fail('DIET_OR_ALLERGEN','Dish conflicts with diet or allergens',409);
      if(before.items.length && before.restaurant_id!==d.restaurant_id && operation!=='replace') fail('RESTAURANT_CONFLICT','Cart contains another restaurant; use replace',409);
    }
    if(operation==='replace') run(db,'DELETE FROM cart_items WHERE user_id=?',uid);
    if(operation==='remove') run(db,'DELETE FROM cart_items WHERE user_id=? AND dish_id=?',uid,dish_id);
    else if(operation==='add') run(db,'INSERT INTO cart_items VALUES(?,?,?) ON CONFLICT(user_id,dish_id) DO UPDATE SET quantity=quantity+excluded.quantity',uid,dish_id,q);
    else run(db,'INSERT INTO cart_items VALUES(?,?,?) ON CONFLICT(user_id,dish_id) DO UPDATE SET quantity=excluded.quantity',uid,dish_id,q);
    const count=get(db,'SELECT MAX(quantity) max FROM cart_items WHERE user_id=?',uid).max;
    if(count>20) fail('QUANTITY_LIMIT','Maximum quantity is 20');
    const rid=get(db,'SELECT d.restaurant_id id FROM cart_items ci JOIN dishes d ON ci.dish_id=d.id WHERE ci.user_id=? LIMIT 1',uid)?.id||null;
    run(db,'UPDATE carts SET restaurant_id=?,version=version+1,active_budget=COALESCE(?,active_budget) WHERE user_id=?',rid,active_budget??null,uid);
    const after=cart(db,uid); run(db,'UPDATE confirmations SET expires_at=? WHERE user_id=? AND consumed_at IS NULL',now(),uid);
    return after;
  });
}
export function preview(db,uid) {
  return inTransaction(db,()=>{
    const c=cart(db,uid),p=profile(db,uid);
    if(!c.items.length) fail('EMPTY_CART','Add a dish first');
    const confirmation_id=id(),expires_at=new Date(Date.now()+5*60_000).toISOString();
    run(db,'INSERT INTO confirmations(id,user_id,cart_version,profile_version,total,expires_at) VALUES(?,?,?,?,?,?)',confirmation_id,uid,c.version,p.version,c.total,expires_at);
    return {...c,confirmation_id,expires_at,high_value:c.total>2000,approval_required:c.total>2000};
  });
}
export function approveHighValue(db,uid,cid) {
  return inTransaction(db,()=>{
    const x=get(db,'SELECT * FROM confirmations WHERE id=? AND user_id=?',cid,uid);
    if(!x || x.consumed_at || x.expires_at<=now()) fail('INVALID_CONFIRMATION','Confirmation invalid or expired',409);
    const c=cart(db,uid),p=profile(db,uid);
    if(c.version!==x.cart_version||p.version!==x.profile_version||c.total!==x.total) fail('STALE_CONFIRMATION','Cart or profile changed',409);
    run(db,'UPDATE confirmations SET high_value_approved=1 WHERE id=?',cid);
    return {high_value_approved:true,confirmation_id:cid};
  });
}
export function place(db,uid,cid) {
  if(!cid) fail('CONFIRMATION_REQUIRED','Preview and confirm the order first');
  return inTransaction(db,()=>{
    const x=get(db,'SELECT * FROM confirmations WHERE id=? AND user_id=?',cid,uid);
    if(!x||x.consumed_at||x.expires_at<=now()) fail('INVALID_CONFIRMATION','Confirmation invalid, expired or already used',409);
    const c=cart(db,uid),p=profile(db,uid);
    if(!c.items.length||c.version!==x.cart_version||p.version!==x.profile_version||c.total!==x.total) fail('STALE_CONFIRMATION','Cart or profile changed',409);
    if(c.total>2000&&!x.high_value_approved) fail('HIGH_VALUE_APPROVAL','Additional approval required',409);
    const oid=id(),placed=now();
    run(db,'INSERT INTO orders VALUES(?,?,?,?,?,?,?,?)',oid,uid,c.restaurant_id,c.total,c.eta_minutes,placed,null,cid);
    for(const item of c.items) run(db,'INSERT INTO order_items VALUES(?,?,?,?,?)',oid,item.id,item.name,item.quantity,item.price);
    run(db,'UPDATE confirmations SET consumed_at=? WHERE id=?',placed,cid);
    run(db,'DELETE FROM cart_items WHERE user_id=?',uid);
    run(db,'UPDATE carts SET restaurant_id=NULL,version=version+1,active_budget=NULL WHERE user_id=?',uid);
    return order(db,uid,oid);
  });
}
export function order(db,uid,oid) {
  const x=get(db,'SELECT * FROM orders WHERE id=? AND user_id=?',oid,uid); if(!x) fail('NOT_FOUND','Order not found',404);
  const elapsed=(Date.now()-Date.parse(x.placed_at))/60000;
  const stages=['PLACED','ACCEPTED','PREPARING','OUT_FOR_DELIVERY','DELIVERED'];
  const step=x.cancelled_at?null:Math.min(4,elapsed<1?0:elapsed<2?1:elapsed<x.eta_minutes*0.55?2:elapsed<x.eta_minutes?3:4);
  return {...x,status:x.cancelled_at?'CANCELLED':stages[step],simulated:true,remaining_minutes:x.cancelled_at?0:Math.max(0,Math.ceil(x.eta_minutes-elapsed)),items:all(db,'SELECT dish_id,name,quantity,price FROM order_items WHERE order_id=?',oid)};
}
export function orders(db,uid) { return all(db,'SELECT id FROM orders WHERE user_id=? ORDER BY placed_at DESC',uid).map(x=>order(db,uid,x.id)); }
export function cancel(db,uid,oid) {
  return inTransaction(db,()=>{ const x=order(db,uid,oid); if(!['PLACED','ACCEPTED'].includes(x.status)) fail('CANCELLATION_CLOSED','This simulated order can no longer be cancelled',409); run(db,'UPDATE orders SET cancelled_at=? WHERE id=? AND user_id=?',now(),oid,uid); return order(db,uid,oid); });
}
