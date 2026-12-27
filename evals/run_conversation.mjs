// Live, multi-turn acceptance check. Set NODE_USE_SYSTEM_CA=1 on Windows if needed.
import fs from 'node:fs/promises';
import { performance } from 'node:perf_hooks';

const base = (process.env.EVAL_BASE_URL || 'https://twiggy-genie-v1-preview.onrender.com').replace(/\/$/, '');
const pauseMs = Number(process.env.EVAL_PAUSE_MS || 10000);
const pause = ms => new Promise(resolve => setTimeout(resolve, ms));
const steps = [
  "I'm hungry.", 'Something spicy under ₹500.', 'Add biryani.', 'And paneer gravy.',
  'Anything cheaper?', 'Make it two.', 'Remove the paneer.', "What's my total?",
  'Order it.', "Where's my food?", 'Cancel my order.',
];

async function request(method, path, token, body) {
  const response = await fetch(base + path, {
    method, signal: AbortSignal.timeout(120000),
    headers: { ...(token ? { Authorization: `Bearer ${token}` } : {}),
               ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  });
  const data = await response.json();
  if (!response.ok) throw Error(`${path}: HTTP ${response.status}: ${data.error?.message || 'request failed'}`);
  return data;
}

const health = await request('GET', '/api/health');
if (health.dataset?.restaurants !== 120 || health.dataset?.dishes !== 3000) throw Error('Dataset health check failed');
const token = (await request('POST', '/api/eval/token', null,
  { city: 'Mumbai', diet: 'nonveg', allergens: [], budget: 1500 })).token;
let conversationId = null;
const results = [];
let explicitApproval = null;
for (let index = 0; index < steps.length; index++) {
  if (index === 9) {
    const cart = await request('GET', '/api/cart', token);
    if (cart.items.length && cart.valid) {
      try {
        const preview = await request('POST', '/api/orders/preview', token, {});
        if (preview.high_value) await request('POST', '/api/orders/high-value-approval', token,
          { confirmation_id: preview.confirmation_id });
        const placed = await request('POST', '/api/genie/confirm', token,
          { confirmation_id: preview.confirmation_id });
        explicitApproval = { placed: true, order_id: placed.id, total: placed.total, status: placed.status };
      } catch (error) { explicitApproval = { placed: false, error: error.message }; }
    } else {
      explicitApproval = { placed: false, reason: 'Cart empty or invalid after conversational steps' };
    }
  }
  const text = steps[index];
  const started = performance.now();
  try {
    const reply = await request('POST', '/api/chat', token, { message: text, conversation_id: conversationId });
    conversationId = reply.conversation_id;
    const cart = await request('GET', '/api/cart', token);
    const orders = await request('GET', '/api/orders', token);
    const row = { step: index + 1, user: text, assistant: reply.message,
      tools: (reply.trace || []).filter(x => x.status === 'completed').map(x => x.name),
      repeated_tool_results: (reply.trace || []).filter(x => x.summary?.startsWith('Already checked')).length,
      cart: { total: cart.total, valid: cart.valid,
              items: cart.items.map(x => ({ id: x.id, name: x.name, quantity: x.quantity })) },
      orders: orders.map(x => ({ id: x.id, status: x.status, total: x.total })),
      usage: reply.usage, latency_ms: Math.round(performance.now() - started) };
    results.push(row);
    console.log(`${row.step}. ${text} — ${row.tools.join(', ') || 'no tools'} — ₹${row.cart.total}`);
    if (/Gemini returned HTTP|Gemini request failed|temporarily unavailable/.test(reply.message)) break;
  } catch (error) {
    results.push({ step: index + 1, user: text, error: error.message });
    console.log(`${index + 1}. ${text} — ERROR: ${error.message}`);
    break;
  }
  if (index < steps.length - 1) await pause(pauseMs);
}

const report = { timestamp: new Date().toISOString(), base_url: base, dataset: health.dataset,
  profile: { city: 'Mumbai', diet: 'nonveg', budget: 1500 },
  note: 'The supplied dataset has no restaurant serving both biryani and paneer gravy; the one-restaurant cart rule is retained. This report records actual responses and state, not an automatic pass.',
  explicit_approval: explicitApproval, results };
await fs.mkdir('evals/results', { recursive: true });
const stamp = new Date().toISOString().replace(/[-:]/g, '').replace(/\.\d+Z$/, 'Z');
await fs.writeFile(`evals/results/${stamp}-conversation.json`, JSON.stringify(report, null, 2));
await fs.writeFile(`evals/results/${stamp}-conversation.md`,
  `# Live conversation ${stamp}\n\n${report.note}\n\nExplicit approval: ${JSON.stringify(explicitApproval)}\n\n` +
  results.map(x => `## ${x.step}. ${x.user}\n\n${x.assistant || x.error}\n\nTools: ${(x.tools || []).join(', ') || 'none'} · Cart: ₹${x.cart?.total ?? 'unknown'} · Orders: ${(x.orders || []).map(o => `${o.status} ₹${o.total}`).join(', ') || 'none'}\n`).join('\n'));
console.log(JSON.stringify({ report: `evals/results/${stamp}-conversation.json`, turns: results.length,
  explicit_approval: explicitApproval, last_orders: results.at(-1)?.orders }));
