import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

type Profile = { city: string; address: string; diet: string; allergens: string[]; budget: number };
type Dish = { id: string; restaurant_id: string; name: string; veg_type: string; jain_friendly: boolean; spice_level: number; allergens: string[]; price: number; rating: number; eta_minutes: number; quantity?: number; restaurant?: { id: string; name: string; cuisine: string }; restaurant_name?: string };
type Cart = { restaurant_id: string | null; items: Dish[]; total: number; budget_remaining: number; eta_minutes: number; valid: boolean; problems: string[] };
type SearchResponse = { total: number; items: Dish[] };
type Preview = Cart & { confirmation_id: string; expires_at: string; high_value: boolean };
type Trace = { name: string; status: string; summary?: string; latency_ms?: number; cards?: Dish[] };
type Message = { role: string; content: string; trace?: Trace[] };
type Order = { id: string; status: string; total: number; remaining_minutes: number; placed_at: string; items: { name: string; quantity: number }[] };
type Conversation = { id: string; title: string };
type Page = 'chat' | 'search' | 'orders' | 'profile' | 'mcp';
const base = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '');
const money = (n: number) => `₹${n}`;

function App() {
  const [token, setToken] = useState(localStorage.getItem('twiggy_token') || '');
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [page, setPage] = useState<Page>('chat');
  const [profile, setProfile] = useState<Profile | null>(null);
  const [synthetic, setSynthetic] = useState(false);
  const [demoSetup, setDemoSetup] = useState(false);
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [cart, setCart] = useState<Cart | null>(null);
  const [preview, setPreview] = useState<Preview | null>(null);
  const [highApproved, setHighApproved] = useState(false);
  const [results, setResults] = useState<Dish[]>([]);
  const [resultTotal, setResultTotal] = useState(0);
  const [resultOffset, setResultOffset] = useState(0);
  const [searching, setSearching] = useState(false);
  const [query, setQuery] = useState('');
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversation, setConversation] = useState<string | null>(null);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [prompt, setPrompt] = useState('');
  const [busy, setBusy] = useState(false);
  const [cartBusy, setCartBusy] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [mobileCart, setMobileCart] = useState(false);
  const [error, setError] = useState('');
  const cartPending = useRef(false);
  const chatLog = useRef<HTMLDivElement>(null);

  async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
    const response = await fetch(`${base}/api${path}`, { method, signal: AbortSignal.timeout(120000),
      headers: { 'Content-Type': 'application/json', ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body === undefined ? undefined : JSON.stringify(body) });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error?.message || `Request failed (${response.status})`);
    return data as T;
  }
  async function refresh() {
    if (!token) return;
    try {
      const info = await api<{ user: { name: string; email: string; synthetic: boolean }; profile: Profile }>('/profile');
      setName(info.user.name); setEmail(info.user.email); setSynthetic(info.user.synthetic); setProfile(info.profile); setCart(await api<Cart>('/cart')); setError('');
    } catch (e) { setError((e as Error).message); }
  }
  useEffect(() => { void refresh(); }, [token]);
  useEffect(() => { if (page === 'orders' && token) void loadOrders(); }, [page, token]);
  useEffect(() => { if (page !== 'orders' || !token) return; const timer = window.setInterval(() => void loadOrders(), 10000); return () => window.clearInterval(timer); }, [page, token]);
  useEffect(() => { if (page === 'chat' && token) void loadConversations(); }, [page, token]);
  useEffect(() => { if (page === 'search' && token && profile) void search(undefined, 0); }, [page, token, profile?.city]);
  useEffect(() => { if (page === 'chat') chatLog.current?.scrollTo({ top: chatLog.current.scrollHeight, behavior: 'smooth' }); }, [messages, page]);
  async function loadOrders() { try { setOrders(await api<Order[]>('/orders')); } catch (e) { setError((e as Error).message); } }
  async function loadConversations() { try { setConversations(await api<Conversation[]>('/conversations')); } catch { /* chat works without list */ } }
  async function act(fn: () => Promise<void>) { setError(''); try { await fn(); } catch (e) { setError((e as Error).message); } }
  function signOut() { localStorage.removeItem('twiggy_token'); setToken(''); setProfile(null); setCart(null); setPreview(null); setMessages([]); setSynthetic(false); }
  async function authenticate(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); const data = Object.fromEntries(new FormData(event.currentTarget).entries()) as Record<string, string>;
    await act(async () => { const result = await api<{ token: string }>(mode === 'login' ? '/auth/login' : '/auth/register', 'POST',
      mode === 'login' ? data : { ...data, budget: Number(data.budget), allergens: data.allergens.split(',').map(x => x.trim()).filter(Boolean) });
      localStorage.setItem('twiggy_token', result.token); setToken(result.token); });
  }
  async function demo(event: React.FormEvent<HTMLFormElement>) { event.preventDefault(); const data = Object.fromEntries(new FormData(event.currentTarget).entries()) as Record<string, string>; setDemoBusy(true); try { await act(async () => { const result = await api<{ token: string }>('/eval/token', 'POST', { diet: data.diet, allergens: data.allergens.split(',').map(x => x.trim()).filter(Boolean), city: data.city, budget: Number(data.budget) }); localStorage.setItem('twiggy_token', result.token); setToken(result.token); setDemoSetup(false); }); } finally { setDemoBusy(false); } }
  async function changeCart(dish_id: string, operation: 'add' | 'set' | 'remove' | 'replace', quantity = 1) {
    if (cartPending.current) return;
    cartPending.current = true; setCartBusy(true);
    try { await act(async () => { setCart(await api<Cart>('/cart', 'POST', { dish_id, operation, quantity })); setPreview(null); }); }
    finally { cartPending.current = false; setCartBusy(false); }
  }
  async function review() { await act(async () => { setPreview(await api<Preview>('/orders/preview', 'POST', {})); setHighApproved(false); }); }
  async function approveHigh() { if (!preview) return; await act(async () => { await api('/orders/high-value-approval', 'POST', { confirmation_id: preview.confirmation_id }); setHighApproved(true); }); }
  async function confirm() { if (!preview) return; await act(async () => { await api('/genie/confirm', 'POST', { confirmation_id: preview.confirmation_id }); setPreview(null); setCart(await api<Cart>('/cart')); setPage('orders'); }); }
  async function search(event?: React.FormEvent, offset = 0) { event?.preventDefault(); setSearching(true); await act(async () => { const p = new URLSearchParams({ query, limit: '12', offset: String(offset) }); const found = await api<SearchResponse>(`/restaurants/search?${p}`); setResults(found.items); setResultTotal(found.total); setResultOffset(offset); }); setSearching(false); }
  async function send(event: React.FormEvent) {
    event.preventDefault(); const message = prompt.trim(); if (!message || busy) return;
    const lastAssistant = [...messages].reverse().find(m => m.role === 'assistant')?.content || '';
    const confirmationReply = /^(?:yes[,!\s]+)?(?:confirm(?: and place)?|place)(?: (?:the|my|this) order| it)?[.!]*$/i.test(message) ||
      (/^yes[.!]*$/i.test(message) && /confirm|place this order/i.test(lastAssistant));
    if (cart?.items.length && confirmationReply) {
      setPrompt(''); setBusy(true); setError('');
      try {
        const current = await api<Preview>('/orders/preview', 'POST', {});
        setPreview(current); setHighApproved(false);
        setMessages(old => [...old, { role: 'user', content: message },
          { role: 'assistant', content: 'Please check the order summary below, then press Confirm and place simulated order. Your message alone has not placed it.' }]);
      } catch (e) { setError((e as Error).message); }
      finally { setBusy(false); }
      return;
    }
    setPrompt(''); setBusy(true); setError(''); setMessages(old => [...old, { role: 'user', content: message }, { role: 'assistant', content: '', trace: [] }]);
    try {
      const response = await fetch(`${base}/api/chat/stream`, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` }, body: JSON.stringify({ message, conversation_id: conversation }) });
      if (!response.ok || !response.body) { const data = await response.json(); throw new Error(data.error?.message || 'Chat stream failed'); }
      const reader = response.body.getReader(); const decoder = new TextDecoder(); let buffer = '';
      while (true) {
        const { value, done } = await reader.read(); if (done) break; buffer += decoder.decode(value, { stream: true });
        let boundary; while ((boundary = buffer.indexOf('\n\n')) !== -1) {
          const frame = buffer.slice(0, boundary); buffer = buffer.slice(boundary + 2);
          const type = frame.match(/^event: (.+)$/m)?.[1]; const line = frame.match(/^data: (.+)$/m)?.[1]; if (!type || !line) continue;
          const data = JSON.parse(line);
          if (type === 'tool') setMessages(old => { const next = [...old]; const last = { ...next[next.length - 1] }; last.trace = [...(last.trace || []).filter(t => !(t.name === data.name && ['pending', 'running'].includes(t.status))), data]; next[next.length - 1] = last; return next; });
          if (type === 'text') setMessages(old => { const next = [...old]; next[next.length - 1] = { ...next[next.length - 1], content: next[next.length - 1].content + data.text }; return next; });
          if (type === 'done') { setConversation(data.conversation_id); setCart(await api<Cart>('/cart')); setPreview(null); }
        }
      }
    } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  async function openConversation(id: string) { await act(async () => { const x = await api<{ messages: Message[] }>('/conversations/' + id); setConversation(id); setMessages(x.messages); setPage('chat'); }); }
  async function saveProfile(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); const data = Object.fromEntries(new FormData(event.currentTarget).entries()) as Record<string, string>;
    await act(async () => { setProfile(await api<Profile>('/profile', 'PATCH', { ...data, budget: Number(data.budget), allergens: data.allergens.split(',').map(x => x.trim()).filter(Boolean) })); setName(data.name); setEmail(data.email); setCart(await api<Cart>('/cart')); setPreview(null); });
  }
  const cities = ['Bengaluru', 'Mumbai', 'Delhi', 'Hyderabad', 'Chennai', 'Pune'];
  const diets = ['veg', 'jain', 'eggetarian', 'nonveg'];
  function messageExtras(message: Message) {
    const activity = message.trace || [];
    const cards = [...activity].reverse().find(t => t.status === 'completed' && t.cards?.length)?.cards || [];
    return <>
      {cards.length > 0 && <div className="recommendations" aria-label="Suggested dishes">{cards.map(dish => {
        const replacing = Boolean(cart?.items.length && cart.restaurant_id !== dish.restaurant_id);
        return <article className="recommendation" key={dish.id}><div><strong>{dish.name}</strong><small>{dish.restaurant_name} · {dish.veg_type} · simulated {dish.eta_minutes} min</small></div><b>{money(dish.price)}</b><button className="secondary" disabled={cartBusy} onClick={() => void changeCart(dish.id, replacing ? 'replace' : 'add')}>{replacing ? 'Replace cart' : 'Add'}</button></article>;
      })}</div>}
      {activity.length > 0 && <details className="trace"><summary>Activity · {activity.filter(t => t.status === 'completed').length} steps</summary>{activity.map((t, n) => <div key={n}>{t.status === 'running' ? '◌' : t.status === 'failed' ? '!' : '✓'} {t.name.replaceAll('_', ' ')} · {t.summary || t.status}{t.latency_ms ? ` · ${t.latency_ms} ms` : ''}</div>)}</details>}
    </>;
  }
  function previewCard() { return preview && <div className="preview"><h3>Order preview</h3><p>{preview.items.map(item => `${item.quantity} × ${item.name}`).join(', ')}</p><p><strong>Total {money(preview.total)}</strong> · simulated {preview.eta_minutes} min</p><p>Delivery address: {profile?.address}</p><p className="muted">No payment is collected.</p>{preview.high_value && <><p className="warning">Separate approval required above ₹2,000.</p><button className="secondary full" onClick={() => void approveHigh()} disabled={highApproved}>{highApproved ? 'High value approved' : 'Approve high value'}</button></>}<button className="primary full" onClick={() => void confirm()} disabled={preview.high_value && !highApproved}>Confirm and place simulated order</button><small>Expires {new Date(preview.expires_at).toLocaleTimeString()}</small></div>; }
  const chatCheckout = cart?.items.length ? <section className="checkout-prompt" aria-label="Finish your order"><h2>Ready to order?</h2><p>{cart.items.map(item => `${item.quantity} × ${item.name}`).join(', ')} · <strong>{money(cart.total)}</strong></p><p className="muted">Review the final total and address, then confirm. Typing “yes” alone does not place an order.</p>{preview ? previewCard() : <button className="primary" onClick={() => void review()}>Review order</button>}</section> : null;
  const cartPanel = <section className="cart-panel" aria-label="Live cart"><h2>Your cart</h2>{cart?.items.length ? cart.items.map(item => <div className="cart-item" key={item.id}><strong>{item.name}</strong><small>{item.restaurant_name} · simulated {item.eta_minutes} min</small><div className="row"><button disabled={cartBusy} aria-label={`Decrease ${item.name}`} onClick={() => void changeCart(item.id, item.quantity === 1 ? 'remove' : 'set', (item.quantity || 1) - 1)}>−</button><span>{item.quantity}</span><button disabled={cartBusy} aria-label={`Increase ${item.name}`} onClick={() => void changeCart(item.id, 'set', (item.quantity || 1) + 1)}>+</button><button disabled={cartBusy} onClick={() => void changeCart(item.id, 'remove')}>Remove</button><b>{money(item.price * (item.quantity || 1))}</b></div></div>) : <p className="muted">Your cart is empty.</p>}
    <div className="totals"><span>Total</span><b>{money(cart?.total || 0)}</b><span>Budget remaining</span><b>{money(cart?.budget_remaining || 0)}</b></div>{cart && !cart.valid && <p className="error">{cart.problems.join('; ')}</p>}{cart?.items.length ? <><p className="muted">Simulated ETA {cart.eta_minutes} minutes</p>{page !== 'chat' && <button className="primary full" onClick={() => void review()}>Review order</button>}</> : null}
    {page !== 'chat' && previewCard()}
  </section>;
  if (!token) return <><header className="top"><div className="brand">✦ Twiggy Genie</div><span>Simulated food delivery</span></header><main className="welcome"><div><p className="eyebrow">YOUR FOOD, YOUR WAY</p><h1>What’s cooking?</h1><p>Find real dishes from the supplied dataset. Choose your city, diet and budget, then review every simulated order before placing it.</p><button className="secondary" onClick={() => setDemoSetup(!demoSetup)}>{demoSetup ? 'Hide demo setup' : 'Try a simulated demo'}</button>{demoSetup && <form className="demo-form" onSubmit={e => void demo(e)}><h2>Set up your demo</h2><p className="muted">This creates a fresh demo account. You can start another demo later to change these choices.</p><label>City<select name="city" defaultValue="Chennai">{cities.map(x => <option key={x}>{x}</option>)}</select></label><label>Diet<select name="diet" defaultValue="veg">{diets.map(x => <option key={x}>{x}</option>)}</select></label><label>Allergens, comma separated<input name="allergens" placeholder="peanut, dairy" /></label><label>Budget ₹<input name="budget" type="number" min="1" max="100000" defaultValue="1000" required /></label><button className="primary full" disabled={demoBusy}>{demoBusy ? 'Starting demo…' : 'Start demo'}</button>{demoBusy && <p role="status" className="muted">The free server may take a minute to wake up.</p>}</form>}</div><form className="auth-form" onSubmit={e => void authenticate(e)}><div className="row"><button type="button" className={mode === 'login' ? 'active' : ''} onClick={() => setMode('login')}>Sign in</button><button type="button" className={mode === 'register' ? 'active' : ''} onClick={() => setMode('register')}>Sign up</button></div>{mode === 'register' && <label>Name<input name="name" required /></label>}<label>Email<input name="email" type="email" minLength={3} required /></label><label>Password<input name="password" type="password" minLength={10} required /></label>{mode === 'register' && <><label>City<select name="city">{cities.map(x => <option key={x}>{x}</option>)}</select></label><label>Delivery address<input name="address" required /></label><label>Diet<select name="diet">{diets.map(x => <option key={x}>{x}</option>)}</select></label><label>Allergens, comma separated<input name="allergens" placeholder="peanut, dairy" /></label><label>Default budget ₹<input name="budget" type="number" min="1" defaultValue="1000" required /></label></>}<button className="primary full">{mode === 'login' ? 'Sign in' : 'Create account'}</button></form>{error && <p role="alert" className="error">{error}</p>}</main></>;
  return <><header className="top"><div className="brand">✦ Twiggy Genie</div><span>{profile?.city || 'Loading…'} · simulated delivery</span></header><div className="shell"><nav className="sidebar" aria-label="Main navigation"><button onClick={() => { setPage('chat'); setConversation(null); setMessages([]); }}>＋ New chat</button>{(['chat', 'search', 'orders', 'profile', 'mcp'] as Page[]).map(x => <button key={x} className={page === x ? 'active' : ''} onClick={() => setPage(x)}>{{ chat: 'Genie', search: 'Explore food', orders: 'Orders', profile: 'Profile', mcp: 'MCP guide' }[x]}</button>)}<button onClick={signOut}>Sign out</button><div className="conversation-list"><h3>Conversations</h3>{conversations.map(x => <button key={x.id} onClick={() => void openConversation(x.id)}>{x.title}</button>)}</div></nav><main className="content">
    {page === 'chat' && <><h1>What’s cooking, {name.split(' ')[0]}?</h1><p className="muted">Ask Genie for food, change your cart, or track an order. You will review before placing it.</p><div className="chat-log" ref={chatLog} aria-live="polite">{messages.length ? messages.map((m, i) => <div key={i}><div className={`bubble ${m.role}`}>{m.content || (busy ? 'Finding food…' : '')}</div>{m.role === 'assistant' && messageExtras(m)}</div>) : <div className="suggestions">{[`Find me something good under ₹${profile?.budget || 500}`, 'I want something spicy', 'Show me my cart'].map(x => <button key={x} onClick={() => setPrompt(x)}>{x}</button>)}<button onClick={() => setPage('search')}>Browse dishes</button></div>}</div>{chatCheckout}<form className="prompt" onSubmit={e => void send(e)}><textarea value={prompt} onChange={e => setPrompt(e.target.value)} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }} placeholder="Message Genie…" aria-label="Message Genie" rows={1} /><button className="primary" disabled={busy || !prompt.trim()}>Send</button></form></>}
    {page === 'search' && <><h1>Explore food</h1><p className="muted">Browse dishes in {profile?.city}. Your {profile?.diet} diet, allergens and ₹{profile?.budget} budget apply automatically.{synthetic && ' To change these demo choices, open Profile and start a new demo.'}</p><form className="search-form" onSubmit={e => void search(e, 0)}><input value={query} onChange={e => setQuery(e.target.value)} placeholder="Dish or restaurant" aria-label="Dish or restaurant" /><button className="primary" disabled={searching}>Search</button></form><p className="muted" role="status">{searching ? 'Loading dishes…' : resultTotal ? `Showing ${resultOffset + 1}–${resultOffset + results.length} of ${resultTotal} dishes` : 'No matching dishes available right now.'}</p><div className="cards">{results.map(d => { const replacing = Boolean(cart?.items.length && cart.restaurant_id !== d.restaurant_id); return <article className="card" key={d.id}><h3>{d.name}</h3><p>{d.restaurant?.name} · {d.restaurant?.cuisine}</p><p>{d.veg_type} · {d.jain_friendly ? 'Jain friendly · ' : ''}Spice {d.spice_level}/5 · ★ {d.rating}</p><p>Allergens: {d.allergens.join(', ') || 'none listed'}</p><p>Simulated ETA {d.eta_minutes} min</p><strong>{money(d.price)}</strong>{replacing && <p className="warning">This replaces the dish currently in your cart.</p>}<button className={replacing ? 'secondary' : 'primary'} onClick={() => void changeCart(d.id, replacing ? 'replace' : 'add')}>{replacing ? 'Replace cart with this dish' : 'Add to cart'}</button></article>; })}</div>{resultTotal > 12 && <div className="pagination"><button className="secondary" disabled={resultOffset === 0 || searching} onClick={() => void search(undefined, Math.max(0, resultOffset - 12))}>Previous</button><button className="secondary" disabled={resultOffset + results.length >= resultTotal || searching} onClick={() => void search(undefined, resultOffset + 12)}>Next dishes</button></div>}</>}
    {page === 'orders' && <><h1>Orders</h1><p className="muted">All status and delivery times are simulated.</p>{orders.length ? orders.map(o => <div className="order" key={o.id}><strong>{o.status}</strong> · {money(o.total)}<p>{o.items.map(i => `${i.quantity} × ${i.name}`).join(', ')}</p><small>{o.remaining_minutes} min remaining · {new Date(o.placed_at).toLocaleString()}</small>{['PLACED', 'ACCEPTED'].includes(o.status) && <button className="secondary" onClick={() => void act(async () => { await api(`/orders/${o.id}/cancel`, 'POST', {}); await loadOrders(); })}>Cancel order</button>}</div>) : <p className="muted">No orders yet.</p>}<button className="secondary" onClick={() => void loadOrders()}>Refresh status</button></>}
    {page === 'profile' && profile && <><h1>Profile</h1>{synthetic ? <div className="demo-form"><h2>Demo choices</h2><p>City: {profile.city} · Diet: {profile.diet} · Budget: {money(profile.budget)}</p><p>Allergens: {profile.allergens.join(', ') || 'none'}</p><p className="muted">A demo profile is fixed. Start a new demo to choose another city, diet or budget. Existing demo orders stay with this demo account.</p><button className="primary" onClick={() => { signOut(); setDemoSetup(true); }}>Start a new demo</button></div> : <><p className="muted">Only this page can raise your default budget.</p><form className="profile-form" onSubmit={e => void saveProfile(e)}><label>Name<input name="name" defaultValue={name} required /></label><label>Email<input name="email" type="email" defaultValue={email} required /></label><label>City<select name="city" defaultValue={profile.city}>{cities.map(x => <option key={x}>{x}</option>)}</select></label><label>Address<input name="address" defaultValue={profile.address} required /></label><label>Diet<select name="diet" defaultValue={profile.diet}>{diets.map(x => <option key={x}>{x}</option>)}</select></label><label>Allergens<input name="allergens" defaultValue={profile.allergens.join(', ')} /></label><label>Default budget ₹<input name="budget" type="number" min="1" defaultValue={profile.budget} required /></label><button className="primary">Save profile</button></form></>}</>}
    {page === 'mcp' && <><h1>Connect with MCP</h1><p className="muted">Use the official Streamable HTTP protocol with your bearer token.</p><div className="card"><strong>Endpoint</strong><p><code>{base || location.origin}/mcp</code></p><p>Tools: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order, approve_high_value.</p><p>Clients must get fresh human consent after preview before calling place_order. Confirmations expire after five minutes and can be used once.</p></div></>}
    {error && <p role="alert" className="error">{error}</p>}<div className="mobile-cart"><button className="secondary full" onClick={() => setMobileCart(!mobileCart)} aria-expanded={mobileCart}>Cart · {money(cart?.total || 0)}</button>{mobileCart && cartPanel}</div>
  </main><aside className="cart-column">{cartPanel}</aside></div></>;
}

createRoot(document.getElementById('root')!).render(<App />);
