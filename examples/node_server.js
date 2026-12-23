const http = require('node:http');
const { verifyCashfreeWebhook } = require('../fixed/node/verifyWebhook');

const server = http.createServer(async (req, res) => {
  const chunks = [];
  for await (const c of req) chunks.push(c);
  try {
    const event = verifyCashfreeWebhook(Buffer.concat(chunks), req.headers['x-webhook-timestamp'] ?? '',
      req.headers['x-webhook-signature'] ?? '', process.env.CASHFREE_CLIENT_SECRET);
    console.log('verified', event.type);
    res.writeHead(200).end();
  } catch {
    res.writeHead(401).end('invalid signature');
  }
});
server.listen(Number(process.env.PORT ?? 3000), '127.0.0.1', () => console.log('port', server.address().port));
