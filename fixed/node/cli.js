const { verifyCashfreeWebhook } = require('./verifyWebhook');
const i = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
try {
  verifyCashfreeWebhook(Buffer.from(i.body_b64, 'base64'), i.timestamp, i.signature, i.secret);
} catch (e) {
  if (e.message !== 'Webhook signature does not match') throw e;
  process.exitCode = 1;
}
