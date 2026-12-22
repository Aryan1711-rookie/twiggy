import test from 'node:test';
import assert from 'node:assert/strict';
import { streamChat, ApiError } from '../src/api.js';

function mockStream(t,frames,verify=()=>{}){const original=globalThis.fetch;t.after(()=>{globalThis.fetch=original;});globalThis.fetch=async(path,options)=>{verify(path,options);return new Response(frames,{headers:{'Content-Type':'text/event-stream'}});};}
test('chat sends bearer token and same conversation, with explicit yes as user message',async t=>{
  const events=[];mockStream(t,'event: final\ndata: {"reply":"Placed"}\n\nevent: done\ndata: {}\n\n',(path,opts)=>{assert.equal(path,'/api/agent/chat/stream');assert.equal(opts.headers.Authorization,'Bearer demo-token');assert.equal(opts.method,'POST');assert.deepEqual(JSON.parse(opts.body),{message:'yes',conversation_id:'conv-1'});});
  await streamChat('demo-token','yes','conv-1',undefined,(event,data)=>events.push([event,data]));assert.equal(events[0][0],'final');assert.equal(events[1][0],'done');
});
test('provider-rate-limit event is surfaced and not retried',async t=>{
  let calls=0;mockStream(t,'event: error\ndata: {"status_code":429,"message":"Provider rate limited","retry_after_seconds":30}\n\nevent: done\ndata: {}\n\n',()=>calls++);
  await assert.rejects(streamChat('demo-token','find dinner',null,undefined,()=>{}),e=>e instanceof ApiError&&e.status===429&&e.retryAfter===30);assert.equal(calls,1);
});
test('missing final event results in error, not success',async t=>{
  mockStream(t,'event: done\ndata: {}\n\n');await assert.rejects(streamChat('demo-token','yes','conv-1',undefined,()=>{}),/before Genie finished/);
});
