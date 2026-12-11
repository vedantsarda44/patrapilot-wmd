import test from 'node:test';
import assert from 'node:assert/strict';
import { uploadNoticeFields } from './uploadNotice.js';

test('upload notice fields require an explicit checked acknowledgement', () => {
  assert.throws(() => uploadNoticeFields({ upload_notice_version: 'pp-upload-v1' }, false), /acknowledge/);
});

test('upload notice fields require a current version published by the API', () => {
  assert.throws(() => uploadNoticeFields({}, true), /could not be confirmed/);
  assert.throws(() => uploadNoticeFields({ upload_notice_version: 'bad version' }, true), /could not be confirmed/);
});

test('upload notice fields carry the exact server-published version', () => {
  assert.deepEqual(uploadNoticeFields({ upload_notice_version: 'pp-upload-v1' }, true), {
    upload_notice_acknowledged: 'true',
    upload_notice_version: 'pp-upload-v1',
  });
});
