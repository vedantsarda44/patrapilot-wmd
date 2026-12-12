import assert from 'node:assert/strict';
import test from 'node:test';
import { questionsFor } from './chatQuestions.logic.js';

test('name mismatch answers get follow-ups about name records', () => {
  const questions = questionsFor(
    'Passport Seva says to enter your full name as you want it printed. A missing middle-name part is unresolved.'
  );

  assert.deepEqual(questions, [
    'Is a Gazette always required for a name difference?',
    'What if my father’s name differs on a school record?',
    'What if one record omits my middle name?',
  ]);
});

test('a name answer mentioning minor corrections does not switch to minor-case prompts', () => {
  const questions = questionsFor(
    'The Manual lists limited examples of minor corrections. A missing middle-name part is still unresolved.'
  );

  assert.equal(questions[0], 'Is a Gazette always required for a name difference?');
});

test('Tatkaal name-change follow-ups stay more specific than general name follow-ups', () => {
  const questions = questionsFor(
    'The current Tatkaal page lists any change in name as ineligible, while the booklet has different rows.'
  );

  assert.deepEqual(questions, [
    'Does Tatkaal cover a name change?',
    'Why do the official sources differ?',
  ]);
});

test('police-verification answers get verification-specific follow-ups', () => {
  const questions = questionsFor(
    'The Passport Office decides police-verification mode for this case; check the current status.'
  );

  assert.deepEqual(questions, [
    'What should I check if police verification is pending?',
    'Does this answer say when verification happens?',
    'Which part of my case affects police verification?',
  ]);
});

test('common Tatkaal and reissue answers do not fall through to mismatch prompts', () => {
  assert.match(questionsFor('Check the listed Tatkaal conditions with Passport Seva.')[0], /Tatkaal/);
  assert.match(questionsFor('This reissue row is conditional on the selected reason.')[0], /reissue/i);
});

test('partial-coverage answers get a source-check follow-up', () => {
  const questions = questionsFor('This case remains only partially covered; confirm the unresolved part with Passport Seva.');

  assert.deepEqual(questions, [
    'Which part of my case is still outside this checklist?',
    'Which official source should I check for this gap?',
    'What should I confirm with Passport Seva?',
  ]);
});

test('appointment answers get appointment-specific follow-ups', () => {
  assert.match(questionsFor('Check the appointment instructions before your visit.')[0], /checklist/);
});
