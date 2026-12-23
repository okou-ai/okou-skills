// Node 20+. Only the Humanless demo service is contacted. No user credentials.
import { pathToFileURL } from 'node:url';

export async function demo(request = fetch) {
  const base = 'https://api.usehumanless.com/v1';
  const load = async (path, options) => {
    const res = await request(base + path, {
      ...options, redirect: 'error', signal: AbortSignal.timeout(40000)
    });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    return res.json();
  };
  const session = await load('/sandbox/keys?utm_source=okou-sandbox', {method: 'POST'});
  const id = session.starter_identity?.identity_id;
  if (session.sandbox !== true || !session.key || !id || !/^[a-zA-Z0-9_-]+$/.test(id))
    throw new Error('Demo inbox unavailable');
  const headers = {Authorization: 'Bearer ' + session.key};
  const worker = await load('/identities', {
    method: 'POST', headers: {...headers, 'Content-Type': 'application/json'},
    body: JSON.stringify({channels: ['email', 'totp'], ttl_seconds: 900})
  });
  if (!worker.identity_id || worker.identity_id === id || worker.status !== 'active' ||
      !Array.isArray(worker.channels) || !worker.channels.includes('email') ||
      !worker.channels.includes('totp') || !(Date.parse(worker.expires_at) > Date.now()))
    throw new Error('Worker identity unavailable');
  const result = await load('/identities/' + id + '/wait?timeout=30', {
    headers
  });
  if (!/^\d{6}$/.test(result.code)) throw new Error('No demo code received');
  return 'Sandbox identity, email challenge and TOTP provisioning checks passed.';
}

if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  demo().then(console.log).catch(err => {
    console.error(err.message === 'HTTP 429' ? 'Sandbox request limit reached. Try again later.' :
      'Demo could not finish. Check https://api.usehumanless.com/demo?via=okou-sandbox');
    process.exitCode = 1;
  });
}
