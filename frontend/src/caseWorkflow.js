const intakeTypes = new Set(['application', 'receipt']);

export function nextAction(caseData, report, reviewed, fieldLabel) {
  const documents = caseData?.documents || [];
  if (!caseData) {
    return {
      kind: 'start', title: 'Start with your application or receipt',
      description: 'I’ll read the case details, show your checklist and ask for anything the document leaves out.',
    };
  }
  if (!report) {
    return { kind: 'loading', title: 'Preparing your checklist', description: 'Your case is being updated.' };
  }
  if (report.eligibility?.length) {
    return { kind: 'eligibility', title: 'Check your application route', description: report.eligibility[0].text };
  }
  const unread = [...documents].reverse().find((doc) =>
    (doc.type === 'other' || !Object.values(doc.fields).some((field) => field.value))
    && !reviewed.has(doc.id));
  if (unread) {
    return {
      kind: 'document', title: 'Review the last document I couldn’t identify or read',
      description: 'Check the document type and the fields I found. You can enter missing details or try a clearer copy.',
      document: unread, reviewKey: unread.id,
    };
  }

  const questions = report.questions || [];
  const hasIntake = documents.some((doc) => intakeTypes.has(doc.type));
  if (!hasIntake && documents.length > 0 && report.scope === 'pending' && questions.length && !reviewed.has('intake')) {
    return {
      kind: 'intake', title: 'Add your application or appointment receipt',
      description: 'Your supporting document is saved. I still need your application details to work out which checklist applies.',
      reviewKey: 'intake',
    };
  }

  const issue = report.findings.find((item, index) => {
    const key = findingKey(item, index);
    return !reviewed.has(key);
  });
  if (issue) {
    const index = report.findings.indexOf(issue);
    return {
      kind: 'difference', title: `Check your ${fieldLabel(issue.field).toLowerCase()}`,
      description: 'I found different values in your records. Compare them with the originals before changing anything.',
      issue, reviewKey: findingKey(issue, index),
    };
  }
  if (questions.length) {
    const initialQuestion = [
      'application_type', 'scheme', 'date_of_birth', 'citizenship_basis',
    ].map((field) => questions.find((item) => item.field === field)).find(Boolean) || questions[0];
    return {
      kind: 'questions', title: 'Confirm a few case details',
      description: report.requirements.length
        ? 'These answers help me show which remaining requirements apply.'
        : 'I’ll use your answers to find the applicable official checklist.',
      questions: [initialQuestion],
    };
  }
  const group = report.requirements.find((item) =>
    item.status === 'no_matching_upload' || item.status === 'review_uploads');
  if (group) {
    return {
      kind: 'evidence', title: `Do you have ${group.label.toLowerCase()}?`, group,
      description: group.status === 'review_uploads'
        ? 'There’s an upload for this requirement. Compare its details with the options below before relying on it.'
        : 'Open the listed options, then add whichever document you plan to use.',
    };
  }
  if (report.coverage_gaps.length) {
    return {
      kind: 'coverage', title: 'Confirm the remaining requirements',
      description: 'Some parts of this case need a check with Passport Seva. Open the official sources below.',
    };
  }
  return {
    kind: 'originals', title: 'Check the originals before your appointment',
    description: 'Review the listed issuer and document conditions for each upload you plan to use.',
  };
}

function findingKey(item, index) {
  const fields = [item.field, item.left.document_id, item.left.value, item.right.document_id, item.right.value];
  return JSON.stringify([index, ...fields]);
}
