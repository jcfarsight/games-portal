// Runs at CloudFront before every request, so nothing on the site opens without the
// login. Only a SHA-256 hash of the login is kept here, never the password.
const crypto = require('crypto');

const LOGIN_HASH = '${login_hash}';

function handler(event) {
  const request = event.request;
  const sent = request.headers.authorization ? request.headers.authorization.value : '';
  if (crypto.createHash('sha256').update(sent).digest('hex') !== LOGIN_HASH) {
    return {
      statusCode: 401,
      statusDescription: 'Unauthorized',
      headers: {
        'www-authenticate': { value: 'Basic realm="Games portal", charset="UTF-8"' },
        'cache-control': { value: 'no-store' },
      },
    };
  }
  delete request.headers.authorization;
  return request;
}
