import http from 'node:http';

const HTML = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Quote Checkout Demo</title></head>
<body>
  <main>
    <h1>Checkout Summary</h1>
    <button class="btn secondary" type="button">Reset Basket</button>
    <label for="promo-input">Promo Code</label>
    <input id="promo-input" type="text" placeholder="SAVE20" />
    <button class="btn primary" type="button" id="apply-btn">Apply Promo</button>
    <p>Total: <strong data-testid="final-total">$40.00</strong></p>
  </main>
  <script>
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
  </script>
</body>
</html>`;

const server = http.createServer((req, res) => {
  if (req.url === '/health') {
    res.writeHead(200, { 'Content-Type': 'application/json' });
    res.end('{"ok":true}');
    return;
  }
  if (req.url === '/api/quote' && req.method === 'POST') {
    let body = '';
    req.on('data', (c) => { body += c; });
    req.on('end', () => {
      // Simulate realistic backend quote latency (250ms) so fixed 100ms sleeps race intermittently
      setTimeout(() => {
        const parsed = JSON.parse(body || '{}');
        const total = parsed.code === 'SAVE20' ? '$32.00' : '$40.00';
        res.writeHead(200, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ total }));
      }, 250);
    });
    return;
  }
  res.writeHead(200, { 'Content-Type': 'text/html; charset=utf-8' });
  res.end(HTML);
});

server.listen(4173, '127.0.0.1');
