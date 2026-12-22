import assert from 'node:assert/strict';
import test from 'node:test';
import { demo } from './demo.mjs';
const session = {sandbox:true, key:'mock-only', starter_identity:{identity_id:'id_1'}};
test('demo uses only its own inbox and prints neither code nor key',async()=>{
  let count=0;
  const output=await demo(async(url,opts)=>{
    assert.equal(opts.redirect,'error');
    if (++count===1) {
      assert.equal(opts.method,'POST');
      assert.equal(url,'https://api.usehumanless.com/v1/sandbox/keys?utm_source=okou-sandbox');
      return Response.json(session);
    }
    assert.equal(url,'https://api.usehumanless.com/v1/identities/id_1/wait?timeout=30');
    assert.equal(opts.headers.Authorization,'Bearer mock-only');
    return Response.json({code:'123456'});
  });
  assert.equal(count,2);
  assert.doesNotMatch(output,/123456|mock-only/);
});
test('fails on wrong environment, missing starter, rate limit and empty wait',async()=>{
  for(const body of [{...session,sandbox:false},{...session,starter_identity:null}])
    await assert.rejects(demo(async()=>Response.json(body)),/inbox unavailable/);
  await assert.rejects(demo(async()=>new Response('',{status:429})),/HTTP 429/);
  await assert.rejects(demo(async()=>Response.json(session)),/No demo code/);
});
