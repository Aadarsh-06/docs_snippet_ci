const crypto = require('node:crypto');

/**
 * Returns the parsed event, or throws if the signature is wrong.
 * rawBody must be the exact Buffer received, not JSON.stringify(req.body).
 */
function verifyCashfreeWebhook(rawBody, timestamp, signature, secret) {
  const expected = crypto.createHmac('sha256', secret).update(timestamp).update(rawBody).digest('base64');
  const a = Buffer.from(expected);
  const b = Buffer.from(signature);
  if (a.length !== b.length || !crypto.timingSafeEqual(a, b)) {
    throw new Error('Webhook signature does not match');
  }
  return JSON.parse(rawBody.toString('utf8'));
}

module.exports = { verifyCashfreeWebhook };
