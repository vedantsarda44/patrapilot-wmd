import assert from 'node:assert/strict';
import test from 'node:test';
import { getChatMode } from './previewMode.js';

const statelessPreview = {
  status: 'ok', public_preview_read_only: true, synthetic_only_uploads: true,
  case_storage_mode: 'stateless', read_only_demo_chat: true,
};
const encryptedPreview = {
  status: 'ok', public_preview_read_only: true, synthetic_only_uploads: true,
  case_storage_mode: 'encrypted_case_store', read_only_demo_chat: true,
};
const encryptedPreviewWithoutDemoChat = { ...encryptedPreview, read_only_demo_chat: false };
const normalService = {
  status: 'ok', public_preview_read_only: false, synthetic_only_uploads: false,
  case_storage_mode: 'encrypted_case_store', read_only_demo_chat: false,
};

test('unavailable or incomplete health mode pauses all message submission', () => {
  assert.equal(getChatMode({ status: 'unavailable' }, null), 'paused');
  assert.equal(getChatMode({ ...normalService, read_only_demo_chat: undefined }, null), 'paused');
});

test('stateless preview without a sample uses general chat', () => {
  assert.equal(getChatMode(statelessPreview, null), 'general');
});

test('confirmed read-only demo chat uses its case context', () => {
  assert.equal(getChatMode(statelessPreview, { is_demo: true }), 'case');
});

test('confirmed encrypted read-only demo chat uses its case context', () => {
  assert.equal(getChatMode(encryptedPreview, { is_demo: true }), 'case');
});

test('read-only encrypted sample without demo-chat support uses general chat', () => {
  assert.equal(getChatMode(encryptedPreviewWithoutDemoChat, { is_demo: true }), 'general');
});

test('a verified normal service uses case chat', () => {
  assert.equal(getChatMode(normalService, { is_demo: false }), 'case');
});
