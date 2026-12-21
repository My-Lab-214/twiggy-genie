import crypto from 'node:crypto';
export const id = () => crypto.randomUUID();
export const now = () => new Date().toISOString();
export function fail(code, message, status=400) { const e=new Error(message); e.code=code; e.status=status; throw e; }
export function hashPassword(password) {
  if (typeof password !== 'string' || password.length < 10 || password.length > 200) fail('INVALID_PASSWORD','Password must have 10–200 characters');
  const salt=crypto.randomBytes(16); const hash=crypto.scryptSync(password,salt,64);
  return `${salt.toString('base64url')}.${hash.toString('base64url')}`;
}
export function verifyPassword(password, stored) {
  if (!stored || !password) return false;
  const [salt,hash]=stored.split('.');
  const actual=crypto.scryptSync(password,Buffer.from(salt,'base64url'),64);
  return crypto.timingSafeEqual(actual,Buffer.from(hash,'base64url'));
}
const secret=()=>{ const s=process.env.JWT_SECRET; if(!s || s.length<32) fail('CONFIG','JWT_SECRET must be at least 32 characters',500); return s; };
const enc=x=>Buffer.from(JSON.stringify(x)).toString('base64url');
export function token(userId) {
  const a=enc({alg:'HS256',typ:'JWT'}), b=enc({sub:userId,iat:Math.floor(Date.now()/1000),exp:Math.floor(Date.now()/1000)+86400});
  const sig=crypto.createHmac('sha256',secret()).update(`${a}.${b}`).digest('base64url');
  return `${a}.${b}.${sig}`;
}
export function userFromToken(db,bearer) {
  const t=bearer?.replace(/^Bearer /i,'');
  if (!t || t.split('.').length!==3) fail('UNAUTHORIZED','Valid bearer token required',401);
  const [a,b,s]=t.split('.');
  const expected=crypto.createHmac('sha256',secret()).update(`${a}.${b}`).digest('base64url');
  if (s.length!==expected.length || !crypto.timingSafeEqual(Buffer.from(s),Buffer.from(expected))) fail('UNAUTHORIZED','Invalid token',401);
  let claims; try { claims=JSON.parse(Buffer.from(b,'base64url').toString()); } catch { fail('UNAUTHORIZED','Invalid token',401); }
  if (claims.exp<=Date.now()/1000) fail('UNAUTHORIZED','Expired token',401);
  const user=db.prepare('SELECT id,name,email,synthetic FROM users WHERE id=?').get(claims.sub);
  if (!user) fail('UNAUTHORIZED','Unknown user',401);
  return user;
}
