import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { openDb } from './db.js';
import { seed } from '../scripts/seed.js';
import { userFromToken, fail, id, now } from './security.js';
import * as c from './commerce.js';
import { handleMcp } from './mcp.js';
import { chat } from './agent.js';

const base=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
export const db=openDb();
if (!db.prepare('SELECT id FROM restaurants LIMIT 1').get()) seed(db);
const json=(res,status,data,headers={})=>{res.writeHead(status,{'content-type':'application/json; charset=utf-8','cache-control':'no-store',...headers});res.end(JSON.stringify(data));};
const read=async(req)=>{let s='';for await(const x of req){s+=x;if(s.length>100000) fail('TOO_LARGE','Request too large',413);}try{return s?JSON.parse(s):{};}catch{fail('BAD_JSON','Invalid JSON');}};
const cors=()=>{ const origin=process.env.FRONTEND_ORIGIN; return origin?{'access-control-allow-origin':origin,'access-control-allow-headers':'authorization,content-type,mcp-protocol-version','access-control-allow-methods':'GET,POST,PATCH,DELETE,OPTIONS'}:{}; };
const evalHits=new Map();
const auth=req=>userFromToken(db,req.headers.authorization);
function route(req,url,body) {
  const p=url.pathname,m=req.method;
  if(p==='/api/health'&&m==='GET') return {status:'ok',dataset:{restaurants:db.prepare('SELECT COUNT(*) n FROM restaurants').get().n,dishes:db.prepare('SELECT COUNT(*) n FROM dishes').get().n}};
  if(p==='/api/auth/register'&&m==='POST') return c.createUser(db,body);
  if(p==='/api/auth/login'&&m==='POST') return c.login(db,body.email,body.password);
  if(p==='/api/eval/token'&&m==='POST') {
    if(!['diet','allergens','city','budget'].every(k=>Object.hasOwn(body,k))) fail('INVALID_INPUT','diet, allergens, city, and budget are required');
    const ip=req.socket.remoteAddress||'local',hit=evalHits.get(ip)||{n:0,until:Date.now()+60000};
    if(Date.now()>hit.until){hit.n=0;hit.until=Date.now()+60000;} if(++hit.n>30) fail('RATE_LIMIT','Try again in a minute',429);evalHits.set(ip,hit);
    return {token:c.createUser(db,body,{synthetic:true}).token};
  }
  const u=auth(req);
  if(p==='/api/profile'&&m==='GET') return {user:u,profile:c.profile(db,u.id)};
  if(p==='/api/profile'&&m==='PATCH') return c.updateProfile(db,u.id,body);
  if(p==='/api/restaurants/search'&&m==='GET') return c.search(db,u.id,Object.fromEntries(url.searchParams));
  if(/^\/api\/restaurants\/[^/]+\/menu$/.test(p)&&m==='GET') return c.menu(db,u.id,p.split('/')[3]);
  if(p==='/api/cart'&&m==='GET') return c.cart(db,u.id,{validate:false});
  if(p==='/api/cart'&&m==='POST') return c.mutateCart(db,u.id,body);
  if(p==='/api/orders/preview'&&m==='POST') return c.preview(db,u.id);
  if(p==='/api/orders/high-value-approval'&&m==='POST') return c.approveHighValue(db,u.id,body.confirmation_id);
  if(p==='/api/orders'&&m==='POST') return c.place(db,u.id,body.confirmation_id);
  if(p==='/api/orders'&&m==='GET') return c.orders(db,u.id);
  if(/^\/api\/orders\/[^/]+$/.test(p)&&m==='GET') return c.order(db,u.id,p.split('/')[3]);
  if(/^\/api\/orders\/[^/]+\/cancel$/.test(p)&&m==='POST') return c.cancel(db,u.id,p.split('/')[3]);
  if(p==='/api/conversations'&&m==='GET') return db.prepare('SELECT id,title,created_at FROM conversations WHERE user_id=? ORDER BY created_at DESC').all(u.id);
  if(p==='/api/conversations'&&m==='POST') {const cid=id();db.prepare('INSERT INTO conversations(id,user_id,title,created_at) VALUES(?,?,?,?)').run(cid,u.id,String(body.title||'New chat').slice(0,80),now());return {id:cid};}
  if(/^\/api\/conversations\/[^/]+$/.test(p)&&m==='GET') {const cid=p.split('/')[3],conv=db.prepare('SELECT * FROM conversations WHERE id=? AND user_id=?').get(cid,u.id);if(!conv)fail('NOT_FOUND','Conversation not found',404);return {...conv,messages:db.prepare('SELECT id,role,content,trace,created_at FROM messages WHERE conversation_id=? ORDER BY created_at').all(cid).map(x=>({...x,trace:x.trace?JSON.parse(x.trace):null}))};}
  if(p==='/api/chat'&&m==='POST') return chat(db,u,body);
  fail('NOT_FOUND','Endpoint not found',404);
}
export const server=http.createServer(async(req,res)=>{
  const headers=cors();
  if(req.method==='OPTIONS'){res.writeHead(204,headers);res.end();return;}
  try {
    const url=new URL(req.url,`http://${req.headers.host||'localhost'}`);
    if(url.pathname==='/mcp') {
      if(req.method!=='POST') fail('METHOD_NOT_ALLOWED','MCP uses POST',405);
      const result=handleMcp(db,req.headers.authorization,await read(req));
      if(!result){res.writeHead(202,headers);res.end();return;}
      return json(res,200,result,headers);
    }
    if(url.pathname.startsWith('/api/')) return json(res,200,await route(req,url,['POST','PATCH','PUT'].includes(req.method)?await read(req):{}),headers);
    let file=path.join(base,'frontend',url.pathname==='/'?'index.html':url.pathname);
    if(!file.startsWith(path.join(base,'frontend'))) fail('NOT_FOUND','Not found',404);
    const data=fs.readFileSync(file);const ext=path.extname(file);res.writeHead(200,{'content-type':{'.html':'text/html','.js':'text/javascript','.css':'text/css','.svg':'image/svg+xml'}[ext]||'application/octet-stream'});res.end(data);
  } catch(e) {json(res,e.status||500,{error:{code:e.code||'INTERNAL_ERROR',message:e.status?e.message:'Internal server error'}},headers);}
});
if(process.argv[1] && path.resolve(process.argv[1])===fileURLToPath(import.meta.url)) server.listen(Number(process.env.PORT||3000),()=>console.log(`Twiggy Genie http://localhost:${process.env.PORT||3000}`));
