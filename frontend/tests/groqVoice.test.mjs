import test from 'node:test';
import assert from 'node:assert/strict';
import { createAudioRecorder, requestTranscript } from '../src/groqVoice.mjs';

function fixture(transcribe, permission) {
  let stopped = 0, instance;
  const stream = { getTracks: () => [{ stop: () => stopped++ }] };
  class Recorder {
    static isTypeSupported() { return true; }
    constructor(_, options) { instance = this; this.mimeType = options.mimeType; this.state = 'inactive'; }
    start() { this.state = 'recording'; }
    stop() {
      this.state = 'inactive';
      this.ondataavailable?.({ data: new Blob(['sound'], { type: this.mimeType }) });
      this.onstop?.();
    }
  }
  const state = [], drafts = [];
  const host = { isSecureContext: true, MediaRecorder: Recorder,
    navigator: { mediaDevices: { getUserMedia: () => permission ? permission.then(() => stream) : Promise.resolve(stream) } } };
  const controller = createAudioRecorder({ host, transcribe, onState: s => state.push(s), onTranscript: s => drafts.push(s) });
  return { controller, state, drafts, stopped: () => stopped, instance: () => instance };
}

test('recording stops microphone and returns editable draft', async () => {
  const f = fixture(async () => 'Dabeli please');
  await f.controller.startRecording('auto');
  assert.equal(f.state.at(-1).phase, 'listening');
  f.controller.stopRecording();
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(f.stopped(), 1);
  assert.deepEqual(f.drafts, ['Dabeli please']);
  assert.equal(f.state.at(-1).phase, 'idle');
});

test('discard during transcription suppresses late result', async () => {
  let resolve;
  const f = fixture(() => new Promise(r => resolve = r));
  await f.controller.startRecording('hi-IN');
  f.controller.stopRecording();
  f.controller.abortRecording();
  resolve('ignored');
  await new Promise(r => setImmediate(r));
  assert.deepEqual(f.drafts, []);
  assert.equal(f.stopped(), 1);
});

test('discard while waiting for microphone releases late stream', async () => {
  let grant;
  const f = fixture(async () => '', new Promise(r => grant = r));
  const pending = f.controller.startRecording('auto');
  f.controller.abortRecording();
  grant();
  await pending;
  assert.equal(f.stopped(), 1);
  assert.equal(f.instance(), undefined);
});

test('transcription sends authenticated multipart audio without a forced content type', async () => {
  const text = await requestTranscript(new Blob(['audio'], { type: 'audio/webm' }), 'hi-IN', 'test-token', undefined,
    async (path, options) => {
      assert.equal(path, '/api/voice/transcribe');
      assert.equal(options.headers.Authorization, 'Bearer test-token');
      assert.equal(options.headers['Content-Type'], undefined);
      assert.equal(options.body.get('language'), 'hi');
      assert.equal(options.body.get('file').size, 5);
      return { ok: true, json: async () => ({text:'dosa'}) };
    });
  assert.equal(text, 'dosa');
});
