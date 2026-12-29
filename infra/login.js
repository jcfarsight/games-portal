// Runs at CloudFront before every request, so nothing in AWS opens without the login.
// Only a SHA-256 hash of the login is kept here, never the password.
const crypto = require('crypto');

const LOGIN_HASH = '${login_hash}';

// The one website whose pages may read the answers.
const PAGE_ORIGIN = '${page_origin}';

function answer(statusCode, statusDescription) {
  return {
    statusCode: statusCode,
    statusDescription: statusDescription,
    headers: {
      'access-control-allow-origin': { value: PAGE_ORIGIN },
      'access-control-allow-methods': { value: 'GET, POST' },
      'access-control-allow-headers': { value: 'authorization, content-type, x-amz-content-sha256' },
      'access-control-max-age': { value: '7200' },
      'cache-control': { value: 'no-store' },
    },
  };
}

function handler(event) {
  const request = event.request;
  // Before a browser sends the login to another site, it asks whether it may. That
  // question never carries the login, and it's answered here without going any further.
  if (request.method === 'OPTIONS') return answer(204, 'No Content');

  const sent = request.headers.authorization ? request.headers.authorization.value : '';
  if (crypto.createHash('sha256').update(sent).digest('hex') !== LOGIN_HASH) {
    return answer(401, 'Unauthorized');
  }
  delete request.headers.authorization;
  return request;
}
