import assert from 'node:assert/strict';
import test from 'node:test';
import { restoredSessionErrorMessage } from './useCase.js';

test('missing restored cases explain how to continue', () => {
  const error = Object.assign(new Error('Case could not be found.'), { status: 404 });

  assert.equal(
    restoredSessionErrorMessage(error),
    'This saved case is no longer available. Start a new case to continue.'
  );
});

test('restored-session network and non-case errors preserve their actionable detail', () => {
  const networkError = new Error('Could not reach PatraPilot. Check the connection and try again.');
  const notFound = Object.assign(new Error('The requested source could not be found.'), { status: 404 });

  assert.equal(restoredSessionErrorMessage(networkError), networkError.message);
  assert.equal(restoredSessionErrorMessage(notFound), notFound.message);
});
