import test from 'node:test';
import assert from 'node:assert/strict';
import { readEvents } from '../src/sse.mjs';

function streamBytes(text,chunkSize){const bytes=new TextEncoder().encode(text);return new ReadableStream({start(controller){for(let i=0;i<bytes.length;i+=chunkSize)controller.enqueue(bytes.slice(i,i+chunkSize));controller.close();}});}
test('handles arbitrary network chunk boundaries, UTF-8 rupees, keepalives and CRLF',async()=>{
  const frames=': keepalive\r\n\r\nevent: session\r\ndata: {"conversation_id":"abc"}\r\n\r\nevent: tool_start\ndata: {"tool":"view_cart"}\n\nevent: final\ndata: {"reply":"Total ₹272"}\n\nevent: done\ndata: {}\n\n';
  const expected=[['session',{conversation_id:'abc'}],['tool_start',{tool:'view_cart'}],['final',{reply:'Total ₹272'}],['done',{}]];
  for(const size of [1,2,7,64,1024]){const actual=[];await readEvents(streamBytes(frames,size),(event,data)=>actual.push([event,data]));assert.deepEqual(actual,expected);}
});
test('joins multiple data lines',async()=>{const actual=[];await readEvents(streamBytes('event: final\ndata: {\ndata: "reply": "ok"}\n\n',4),(e,d)=>actual.push([e,d]));assert.deepEqual(actual,[['final',{reply:'ok'}]]);});
test('rejects incomplete frame instead of pretending the order succeeded',async()=>{await assert.rejects(readEvents(streamBytes('event: final\ndata: {"reply":',3),()=>{}),/mid-message/);});
