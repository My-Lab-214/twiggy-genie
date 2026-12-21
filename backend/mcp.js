import { userFromToken, fail } from './security.js';
import * as c from './commerce.js';

const specs=[
  ['search_restaurants','Find eligible dishes and restaurants',{city:'string',cuisine:'string',query:'string',diet:'string',allergens:'array',max_price:'integer',min_rating:'number',spice_min:'integer',spice_max:'integer',max_eta:'integer',open_only:'boolean',limit:'integer',offset:'integer'}],
  ['get_menu','Get eligible dishes from one restaurant',{restaurant_id:'string'},['restaurant_id']],
  ['add_to_cart','Add, set, remove, or replace a cart dish',{dish_id:'string',quantity:'integer',operation:'string',active_budget:'integer'},['dish_id']],
  ['view_cart','View the current cart',{}],
  ['preview_order','Validate cart and create a short lived confirmation ID',{}],
  ['place_order','Place order with a preview confirmation ID and prior user approval',{confirmation_id:'string'},['confirmation_id']],
  ['track_order','Get simulated order state',{order_id:'string'},['order_id']],
  ['cancel_order','Cancel an eligible simulated order',{order_id:'string'},['order_id']],
  ['approve_high_value','Record additional approval for an order over ₹2,000',{confirmation_id:'string'},['confirmation_id']]
];
export const tools=specs.map(([name,description,fields,required=[]])=>({name,description,inputSchema:{type:'object',properties:Object.fromEntries(Object.entries(fields).map(([k,type])=>[k,type==='array'?{type:'array',items:{type:'string'}}:{type}])),required,additionalProperties:false},outputSchema:{type:'object',additionalProperties:true}}));
export function callTool(db,uid,name,a={}) {
  switch(name) {
    case 'search_restaurants': return c.search(db,uid,a);
    case 'get_menu': return c.menu(db,uid,a.restaurant_id);
    case 'add_to_cart': return c.mutateCart(db,uid,a);
    case 'view_cart': return c.cart(db,uid,{validate:false});
    case 'preview_order': return c.preview(db,uid);
    case 'place_order': return c.place(db,uid,a.confirmation_id);
    case 'track_order': return c.order(db,uid,a.order_id);
    case 'cancel_order': return c.cancel(db,uid,a.order_id);
    case 'approve_high_value': return c.approveHighValue(db,uid,a.confirmation_id);
    default: fail('UNKNOWN_TOOL','Unknown MCP tool',404);
  }
}
const rpcError=(id,code,message)=>({jsonrpc:'2.0',id,error:{code,message}});
export function handleMcp(db,authorization,body) {
  const user=userFromToken(db,authorization);
  if(!body || body.jsonrpc!=='2.0') return rpcError(body?.id??null,-32600,'Invalid JSON-RPC request');
  if(body.method==='notifications/initialized') return null;
  if(body.method==='initialize') return {jsonrpc:'2.0',id:body.id,result:{protocolVersion:'2025-06-18',capabilities:{tools:{listChanged:false}},serverInfo:{name:'twiggy-genie',version:'0.1.0'}}};
  if(body.method==='tools/list') return {jsonrpc:'2.0',id:body.id,result:{tools}};
  if(body.method==='ping') return {jsonrpc:'2.0',id:body.id,result:{}};
  if(body.method==='tools/call') {
    const name=body.params?.name,args=body.params?.arguments||{};
    const spec=tools.find(x=>x.name===name);
    if(!spec) return rpcError(body.id,-32602,'Unknown tool');
    if(Object.keys(args).some(k=>!spec.inputSchema.properties[k])||spec.inputSchema.required.some(k=>args[k]===undefined)||Object.entries(args).some(([k,v])=>{const t=spec.inputSchema.properties[k].type;return t==='array'?!Array.isArray(v):t==='integer'?!Number.isInteger(v):t==='number'?typeof v!=='number':typeof v!==t;})) return rpcError(body.id,-32602,'Invalid tool arguments');
    try { const data=callTool(db,user.id,name,args); return {jsonrpc:'2.0',id:body.id,result:{content:[{type:'text',text:JSON.stringify(data)}],structuredContent:data,isError:false}}; }
    catch(e) { return {jsonrpc:'2.0',id:body.id,result:{content:[{type:'text',text:JSON.stringify({code:e.code||'ERROR',message:e.message})}],isError:true}}; }
  }
  return rpcError(body.id,-32601,'Method not found');
}
