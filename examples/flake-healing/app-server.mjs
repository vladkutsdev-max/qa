import http from 'node:http';

const sessions = new Map();

const HTML = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Flake Healing Multi-Class Demo</title></head>
<body>
  <main>
    <h1>Checkout Summary</h1>

    <!-- Class 1: Async API latency + positional CSS selector trap -->
    <section aria-label="Promo Section">
      <button class="btn secondary" type="button">Reset Basket</button>
      <label for="promo-input">Promo Code</label>
      <input id="promo-input" type="text" placeholder="SAVE20" />
      <button class="btn primary" type="button" id="apply-btn">Apply Promo</button>
      <p>Total: <strong data-testid="final-total">$40.00</strong></p>
    </section>

    <!-- Class 2: Hydration / async DOM re-render swapping button state -->
    <section aria-label="Shipping Options" id="shipping-root">
      <button type="button" id="confirm-ship" disabled>Confirm Shipping</button>
      <span data-testid="shipping-status">Hydrating...</span>
    </section>

    <!-- Class 3: Order-isolated vs shared-state counter -->
    <section aria-label="Basket Items">
      <button type="button" id="add-bag-item">Add Item To Basket</button>
      <span data-testid="basket-count">0</span>
    </section>
  </main>
  <script>
    const params = new URLSearchParams(window.location.search);
    const sid = params.get('sid') || 'default-shared';

    document.getElementById('apply-btn').addEventListener('click', async () => {
      const code = document.getElementById('promo-input').value;
      const resp = await fetch('/api/quote', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ code })
      });
      const data = await resp.json();
      document.querySelector('[data-testid="final-total"]').textContent = data.total;
    });

    // Simulate SPA hydration replacing shipping DOM nodes after 180ms
    setTimeout(() => {
      const root = document.getElementById('shipping-root');
      root.innerHTML = '<button type="button" id="confirm-ship">Confirm Shipping</button><span data-testid="shipping-status">Ready</span>';
      document.getElementById('confirm-ship').addEventListener('click', () => {
        document.querySelector('[data-testid="shipping-status"]').textContent = 'Confirmed';
      });
    }, 180);

    async function refreshBasket() {
      const r = await fetch('/api/basket?sid=' + encodeURIComponent(sid));
      const d = await r.json();
      document.querySelector('[data-testid="basket-count"]').textContent = String(d.count);
    }
    refreshBasket();

    document.getElementById('add-bag-item').addEventListener('click', async () => {
      const r = await fetch('/api/basket?sid=' + encodeURIComponent(sid), { method: 'POST' });
      const d = await r.json();
      document.querySelector('[data-testid="basket-count"]').textContent = String(d.count);
    });
  </script>
</body>
</html>`;

const server = http.createServer((req, res) => {
  const url = new URL(req.url || '/', 'http://127.0.0.1:4173');
  if (url.pathname === '/health') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end('{"ok":true}');
    return;
  }
  if (url.pathname === '/api/quote' && req.method === 'POST') {
    let body = '';
    req.on('data', (c) => { body += c; });
    req.on('end', () => {
      setTimeout(() => {
        const parsed = JSON.parse(body || '{}');
        const total = parsed.code === 'SAVE20' ? '$32.00' : '$40.00';
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ total }));
      }, 250);
    });
    return;
  }
  if (url.pathname === '/api/basket') {
    const sid = url.searchParams.get('sid') || 'default-shared';
    if (req.method === 'POST') {
      const next = (sessions.get(sid) || 0) + 1;
      sessions.set(sid, next);
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ count: next }));
      return;
    }
    if (req.method === 'DELETE') {
      sessions.delete(sid);
      res.writeHead(204);
      res.end();
      return;
    }
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end(JSON.stringify({ count: sessions.get(sid) || 0 }));
    return;
  }
  res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
  res.end(HTML);
});

server.listen(4173, '127.0.0.1');
