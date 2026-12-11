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
