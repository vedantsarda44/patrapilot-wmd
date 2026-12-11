import test from 'node:test';
import assert from 'node:assert/strict';
import { buildPreparationSummary, isSummaryPersonalChoiceEnabled } from './preparationSummary.js';

const report = {
  knowledge_version: '2026-12-05.6',
  requirements: [{
    label: 'Date of birth evidence', status: 'candidate_documents_found', operator: 'any', minimum: 1,
    options: [{ label: 'Birth certificate', uploads: [{ status: 'candidate' }] }],
    sources: [{ id: 'GOV-08', title: 'Official DOB evidence', url: 'https://example.gov/dob' }],
  }],
  questions: [{ question: 'Confirm which name you want printed.' }],
  findings: [{ field: 'applicant_name', left: { value: 'PRIVATE OLD NAME' }, right: { value: 'PRIVATE NEW NAME' }, next_step: 'Compare both originals.' }],
  recommendations: [{ title: 'Optional backup', recommendation: 'Carry an existing supporting record if available.' }],
};
const caseData = { profile: {
  applicant_name: { value: 'PRIVATE APPLICANT' },
  date_of_birth: { value: '2001-04-19' },
  present_address: { value: 'PRIVATE HOME ADDRESS' },
} };
const fixedDate = new Date('2026-12-05T12:00:00.000Z');

test('default appointment summary omits names, DOB, address and raw mismatch values', () => {
  const summary = buildPreparationSummary(report, caseData, false, fixedDate);
  for (const privateValue of ['PRIVATE APPLICANT', '2001-04-19', 'PRIVATE HOME ADDRESS', 'PRIVATE OLD NAME', 'PRIVATE NEW NAME']) {
    assert.equal(summary.includes(privateValue), false);
  }
  assert.match(summary, /Possible matching upload/);
  assert.match(summary, /Compare both originals/);
  assert.match(summary, /OPTIONAL PREPARATION — NOT REQUIRED/);
  assert.match(summary, /https:\/\/example\.gov\/dob/);
});

test('personal details appear only after the explicit include choice', () => {
  const summary = buildPreparationSummary(report, caseData, true, fixedDate);
  assert.match(summary, /PERSONAL DETAILS — INCLUDED BY YOUR CHOICE/);
  assert.match(summary, /PRIVATE APPLICANT/);
  assert.match(summary, /PRIVATE HOME ADDRESS/);
});

test('export text normalizes control characters in applicant-provided profile values', () => {
  const unsafe = { profile: { applicant_name: { value: 'PRIVATE\nNAME\u0000INJECTED' } } };
  const summary = buildPreparationSummary(report, unsafe, true, fixedDate);
  assert.match(summary, /PRIVATE NAME INJECTED/);
  assert.equal(summary.includes('PRIVATE\nNAME'), false);
});

test('long guidance is not cut off at a short display limit', () => {
  const fullNote = `${'Additional context. '.repeat(45)}Keep this optional; the official requirement list remains separate.`;
  const summary = buildPreparationSummary({ recommendations: [{ title: 'Optional backup', recommendation: fullNote }] }, {});
  assert.ok(summary.includes('Keep this optional; the official requirement list remains separate.'));
});

test('personal-detail export choice applies only to the case where it was selected', () => {
  const choice = { caseId: 'case-one', enabled: true };
  assert.equal(isSummaryPersonalChoiceEnabled(choice, 'case-one'), true);
  assert.equal(isSummaryPersonalChoiceEnabled(choice, 'case-two'), false);
  assert.equal(isSummaryPersonalChoiceEnabled(choice, null), false);
});
