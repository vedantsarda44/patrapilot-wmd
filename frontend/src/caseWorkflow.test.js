import assert from 'node:assert/strict';
import test from 'node:test';
import { nextAction, nextActionSources, previewUploadFailureMessage } from './caseWorkflow.js';

const caseData = { documents: [] };
const baseReport = {
  eligibility: [],
  questions: [],
  requirements: [],
  findings: [],
  coverage_gaps: [],
  scope: 'partial',
};

test('a partial-case nudge names the first unresolved condition', () => {
  const gap = 'The selected reissue profile is not covered by this checklist.';
  const action = nextAction(caseData, { ...baseReport, coverage_gaps: [gap] }, new Set(), (field) => field);

  assert.equal(action.kind, 'coverage');
  assert.match(action.description, /only partly covered/);
  assert.ok(action.description.includes(gap));
  assert.match(action.description, /official sources below/i);
  assert.match(action.description, /Passport Seva/i);
});

test('case questions and unmatched requirements remain ahead of a coverage gap', () => {
  const gapReport = { ...baseReport, coverage_gaps: ['An unresolved branch remains.'] };
  assert.equal(nextAction(caseData, { ...gapReport, questions: [{ field: 'scheme' }] }, new Set(), (field) => field).kind, 'questions');
  assert.equal(nextAction(caseData, { ...gapReport, requirements: [{ status: 'no_matching_upload', label: 'Address proof' }] }, new Set(), (field) => field).kind, 'evidence');
});

test('a covered case gets the originals check instead of a partial-case nudge', () => {
  const action = nextAction(caseData, baseReport, new Set(), (field) => field);
  assert.equal(action.kind, 'originals');
});

test('partial-case nudges prefer official sources associated with the gap', () => {
  const relevant = { id: 'GOV-24', title: 'Passport Seva advisor', url: 'https://passportindia.gov.in/advisor' };
  const unrelated = { id: 'GOV-03', title: 'Fresh booklet', url: 'https://passportindia.gov.in/booklet' };
  const report = {
    ...baseReport,
    official_help: [unrelated, relevant],
    coverage_gap_source_ids: ['GOV-24'],
  };

  assert.deepEqual(nextActionSources(report, 'coverage'), [relevant]);
  assert.deepEqual(nextActionSources({ ...report, coverage_gap_source_ids: [] }, 'coverage'), [unrelated, relevant]);
});

test('a failed upload in the read-only preview directs users to the fictional sample', () => {
  assert.match(previewUploadFailureMessage(true, true), /failed file was not added/i);
  assert.match(previewUploadFailureMessage(true, true), /built-in fictional sample/i);
  assert.equal(previewUploadFailureMessage(true, false), '');
  assert.equal(previewUploadFailureMessage(false, true), '');
});
