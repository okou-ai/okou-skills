import assert from 'node:assert/strict';
import test from 'node:test';
import { demo } from './demo.mjs';
const session = {sandbox:true, key:'mock-only', starter_identity:{identity_id:'id_1'}};
const worker = {identity_id:'id_2',status:'active',channels:['email','totp'],
  expires_at:'2099-01-01T00:00:00Z',totp_secret:'private'};
test('demo uses only its own inbox and prints neither code nor key',async()=>{
  let count=0;
  const output=await demo(async(url,opts)=>{
    assert.equal(opts.redirect,'error');
    if (++count===1) {
      assert.equal(opts.method,'POST');
      assert.equal(url,'https://api.usehumanless.com/v1/sandbox/keys?utm_source=okou-sandbox');
      return Response.json(session);
    }
    if (count===2) {
      assert.equal(url,'https://api.usehumanless.com/v1/identities');
      assert.deepEqual(JSON.parse(opts.body).channels,['email','totp']);
      return Response.json(worker);
    }
    assert.equal(url,'https://api.usehumanless.com/v1/identities/id_1/wait?timeout=30');
    assert.equal(opts.headers.Authorization,'Bearer mock-only');
    return Response.json({code:'123456'});
  });
  assert.equal(count,3);
  assert.doesNotMatch(output,/123456|mock-only|private/);
});
test('fails on wrong environment, missing starter, rate limit and empty wait',async()=>{
  for(const body of [{...session,sandbox:false},{...session,starter_identity:null}])
    await assert.rejects(demo(async()=>Response.json(body)),/inbox unavailable/);
  await assert.rejects(demo(async()=>new Response('',{status:429})),/HTTP 429/);
  const run = identity => demo(async url => Response.json(url.includes('/sandbox/') ? session : identity));
  await assert.rejects(run(worker), /No demo code/);
  for (const invalid of [{channels:['email']}, {identity_id:'id_1'}, {expires_at:'2000-01-01T00:00:00Z'}])
    await assert.rejects(run({...worker,...invalid}), /Worker identity unavailable/);
});
