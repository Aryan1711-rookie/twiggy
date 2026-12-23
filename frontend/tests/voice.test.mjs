import test from 'node:test';
import assert from 'node:assert/strict';
import { createVoiceSession, mergeDraft, speechText, responseLanguage, voiceSupport } from '../src/voice.mjs';

function setup({ supported = true, secure = true, accept = true } = {}) {
  const states=[], transcripts=[], recognizers=[], spoken=[];
  let cancels=0, timerId=0;
  const timers=new Map();
  class Recognition {
    constructor(){recognizers.push(this);}
    start(){this.started=true;this.onstart?.();}
    stop(){this.stopped=true;}
    abort(){this.aborted=true;}
    result(text, index=0){
      const results=[];
      results[index]=Object.assign([{transcript:text}],{isFinal:true});
      this.onresult?.({resultIndex:index,results});
    }
    end(){this.onend?.();}
  }
  class Utterance { constructor(text){this.text=text;} }
  const host={
    ...(supported?{webkitSpeechRecognition:Recognition}:{}),
    isSecureContext:secure,
    SpeechSynthesisUtterance:Utterance,
    speechSynthesis:{speak:u=>spoken.push(u),cancel:()=>cancels++,
      getVoices:()=>[{lang:'en-IN',localService:true},{lang:'hi-IN',localService:true}]}
  };
  const voice=createVoiceSession({host,
    onState:patch=>states.push(patch),
    onTranscript:text=>{transcripts.push(text);return accept;},
    setTimer:fn=>{const id=++timerId;timers.set(id,fn);return id;},
    clearTimer:id=>timers.delete(id),
  });
  return {voice,states,transcripts,recognizers,spoken,host,timers,cancels:()=>cancels};
}

test('detects prefixed SpeechRecognition and speech synthesis',()=>{
  const {host}=setup();
  assert.deepEqual(voiceSupport(host),{input:true,output:true});
  assert.deepEqual(voiceSupport({}),{input:false,output:false});
});

test('final transcript is delivered only after recognition ends; no submit behavior',()=>{
  const h=setup();
  assert.equal(h.voice.startRecording('hi-IN'),true);
  const rec=h.recognizers[0];
  assert.equal(rec.lang,'hi-IN');
  assert.equal(rec.continuous,false);
  assert.equal(rec.interimResults,false);
  rec.result('order one');
  assert.deepEqual(h.transcripts,[]);
  rec.result('order one',0); // repeated result index should not duplicate
  rec.result('dosa',1);
  h.voice.stopRecording();
  assert.equal(rec.stopped,true);
  rec.end();
  assert.deepEqual(h.transcripts,['order one dosa']);
  assert.match(h.states.at(-1).notice,/Review and edit/);
  assert.equal(h.timers.size,0);
});

test('cancel detaches stale callbacks and discards unsubmitted transcript',()=>{
  const h=setup();
  h.voice.startRecording();
  const rec=h.recognizers[0], oldEnd=rec.onend;
  rec.result('yes');
  h.voice.abortRecording();
  assert.equal(rec.aborted,true);
  oldEnd();
  assert.deepEqual(h.transcripts,[]);
});

test('recognition error discards even already recognized text',()=>{
  const h=setup();
  h.voice.startRecording();
  const rec=h.recognizers[0];rec.result('no peanuts');
  rec.onerror({error:'network'});
  assert.deepEqual(h.transcripts,[]);
  assert.match(h.states.at(-1).error,/could not connect/);
});

test('missing recognition, insecure context and no speech have useful fallbacks',()=>{
  const unsupported=setup({supported:false});
  assert.equal(unsupported.voice.startRecording(),false);
  assert.match(unsupported.states.at(-1).error,/not available/);
  const insecure=setup({secure:false});
  assert.equal(insecure.voice.startRecording(),false);
  assert.match(insecure.states.at(-1).error,/HTTPS/);
  const h=setup();
  h.voice.startRecording();
  h.recognizers[0].end();
  assert.match(h.states.at(-1).error,/No speech/);
});

test('bounded recording stops and timeouts release the mic',()=>{
  const h=setup();
  h.voice.startRecording();
  const rec=h.recognizers[0];
  [...h.timers.values()][0]();
  assert.equal(rec.stopped,true);
  [...h.timers.values()][0]();
  assert.equal(rec.aborted,true);
  assert.match(h.states.at(-1).error,/timed out/);
  assert.equal(h.timers.size,0);
});

test('speaking and listening are mutually exclusive; stop speaks only once',()=>{
  const h=setup();
  assert.equal(h.voice.speak('a','**hello**','en-IN'),true);
  assert.equal(h.spoken[0].text,'hello');
  assert.equal(h.spoken[0].voice.lang,'en-IN');
  assert.equal(h.voice.startRecording(),true);
  assert.equal(h.cancels(),1);
  assert.equal(h.voice.speak('b','test'),false);
  h.voice.stopAll();
  assert.equal(h.recognizers[0].aborted,true);
  assert.equal(h.voice.speak('c','नमस्ते'),true);
  assert.equal(h.spoken.at(-1).lang,'hi-IN');
  h.spoken.at(-1).onend();
  assert.equal(h.states.at(-1).speakingId,null);
});

test('dispose cancels voice and suppresses stale state updates',()=>{
  const h=setup();
  h.voice.startRecording();
  const rec=h.recognizers[0], end=rec.onend;
  const count=h.states.length;
  h.voice.dispose();end();
  assert.equal(h.states.length,count);
  assert.deepEqual(h.transcripts,[]);
  assert.equal(rec.aborted,true);
});

test('editable draft keeps existing constraints and refuses truncation',()=>{
  assert.equal(mergeDraft('no peanuts','order dosa'),'no peanuts order dosa');
  assert.equal(mergeDraft('  vegetarian','  please'),'  vegetarian please');
  assert.equal(mergeDraft('123','456',5),null);
  const h=setup({accept:false});
  h.voice.startRecording();h.recognizers[0].result('no peanuts');h.recognizers[0].end();
  assert.match(h.states.at(-1).error,/could not fit/);
  assert.equal(responseLanguage('hello','en-IN'),'en-IN');
  assert.equal(speechText('**Order**\n- dosa'),'Order\ndosa');
});
