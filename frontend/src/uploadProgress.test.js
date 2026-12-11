import test from 'node:test';
import assert from 'node:assert/strict';
import { uploadProgressDetail } from './uploadProgress.js';

test('upload guidance explains the next step immediately', () => {
  assert.match(uploadProgressDetail({ label: 'Reading' }, 0), /show what I could find/);
});

test('slow scans get a clear wait and duplicate-upload nudge', () => {
  const message = uploadProgressDetail({ label: 'Reading' }, 1);
  assert.match(message, /Scans can take longer/);
  assert.match(message, /no need to upload the file again/);
});

test('long waits tell users to wait for an error before retrying', () => {
  assert.match(uploadProgressDetail({ label: 'Reading' }, 2), /wait for a result or an error before retrying/);
});

test('checklist refresh announces that reading has completed', () => {
  assert.match(uploadProgressDetail({ label: 'Updating your checklist' }, 2), /I’ve read the file/);
});
