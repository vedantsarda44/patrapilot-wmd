const fieldLabels = {
  applicant_name: 'Applicant name',
  date_of_birth: 'Date of birth',
  father_name: 'Father name',
  mother_name: 'Mother name',
  spouse_name: 'Spouse name',
  present_address: 'Present address',
  pin: 'PIN code',
  appointment_date: 'Appointment date',
  appointment_location: 'Appointment location',
};

const requirementStatus = {
  no_matching_upload: 'No matching upload in this case yet',
  candidate_documents_found: 'Possible match uploaded; check the original',
  review_uploads: 'Uploaded evidence needs review',
  conditional: 'Depends on answers still to confirm',
};

function clean(value, maxLength = 6000) {
  return String(value ?? '').replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, maxLength);
}

function fieldLabel(field) {
  return fieldLabels[field] || clean(field).replaceAll('_', ' ').replace(/^\w/, (letter) => letter.toUpperCase());
}

function unique(values) {
  return [...new Set(values.map((value) => clean(value)).filter(Boolean))];
}

function sourceList(report) {
  const sources = [
    ...(report.official_help || []),
    ...(report.requirements || []).flatMap((group) => group.sources || []),
    ...(report.eligibility || []).flatMap((item) => item.sources || []),
    ...(report.appointment || []).flatMap((item) => item.sources || []),
    ...(report.name_change_guidance || []).flatMap((item) => item.sources || []),
    ...(report.reissue_particular_guidance || []).flatMap((item) => item.sources || []),
    ...(report.case_objections || []).flatMap((item) => item.sources || []),
  ];
  return [...new Map(sources.filter((source) => source?.url)
    .map((source) => [source.id || source.url, source])).values()];
}

export function buildPreparationSummary(report = {}, caseData = {}, includePersonalDetails = false, generatedAt = new Date()) {
  const lines = [
    'PatraPilot — appointment-day preparation summary',
    `Generated: ${new Intl.DateTimeFormat('en-IN', { dateStyle: 'long', timeZone: 'Asia/Kolkata' }).format(generatedAt)}`,
    `Rules registry: ${clean(report.knowledge_version) || 'Not available'}`,
    '',
    'OFFICIAL REQUIREMENTS AND EVIDENCE',
  ];

  const groups = report.requirements || [];
  if (!groups.length) lines.push('The official checklist is not complete yet. Resolve the open questions below and check the linked sources.');
  for (const group of groups) {
    lines.push('', `${clean(group.label || group.purpose || group.id) || 'Requirement group'}`, `Status: ${requirementStatus[group.status] || clean(group.status) || 'Needs review'}`);
    if (group.operator === 'all') lines.push(`Bring all ${group.options?.length || 0} listed item(s).`);
    else if (group.minimum) lines.push(`Select ${group.minimum} applicable option(s).`);
    if (group.note) lines.push(clean(group.note));
    for (const option of group.options || []) {
      const uploads = option.uploads || [];
      const evidence = uploads.some((item) => item.status === 'candidate')
        ? 'Possible matching upload — compare it with the original.'
        : uploads.length ? 'Upload present — review it against the original.' : 'Not added to this case.';
      lines.push(`  • ${clean(option.label || option.type)} — ${evidence}`);
    }
  }

  const toCheck = unique([
    ...(report.questions || []).map((item) => item.question),
    ...(report.eligibility || []).map((item) => item.text),
    ...(report.findings || []).map((item) => `Review ${fieldLabel(item.field)}: ${item.next_step}`),
    ...(report.coverage_gaps || []),
  ]);
  lines.push('', 'STILL TO CHECK');
  if (toCheck.length) toCheck.forEach((item) => lines.push(`  • ${item}`));
  else lines.push('No open questions or flagged differences are recorded. This does not mean an authority has approved the application.');

  const routeNotes = [
    ...(report.name_change_guidance || []),
    ...(report.reissue_particular_guidance || []),
  ];
  if (routeNotes.length) {
    lines.push('', 'ROUTES TO CHECK');
    routeNotes.forEach((item) => {
      lines.push(`  • ${clean(item.title)}: ${clean(item.text)}`);
      if (item.optional_recommendation) lines.push(`    Optional preparation: ${clean(item.optional_recommendation)}`);
    });
  }

  if ((report.appointment || []).length) {
    lines.push('', 'AT THE APPOINTMENT');
    (report.appointment || []).forEach((item) => lines.push(`  • ${clean(item.text)}`));
  }

  lines.push('', 'OPTIONAL PREPARATION — NOT REQUIRED');
  const recommendations = report.recommendations || [];
  if (recommendations.length) recommendations.forEach((item) => lines.push(`  • ${clean(item.title)}: ${clean(item.recommendation)}`));
  else lines.push('No optional preparation notes are listed for this case.');

  const sources = sourceList(report);
  lines.push('', 'OFFICIAL SOURCES');
  if (sources.length) sources.forEach((source) => lines.push(`  • ${clean(source.title || source.id)} — ${clean(source.url)}`));
  else lines.push('No source links were returned for this case. Reopen the checklist in PatraPilot to review its sources.');

  if (includePersonalDetails) {
    const fields = Object.entries(caseData.profile || {}).filter(([, item]) => item?.value != null && clean(item.value));
    if (fields.length) {
      lines.push('', 'PERSONAL DETAILS — INCLUDED BY YOUR CHOICE');
      fields.forEach(([field, item]) => lines.push(`  • ${fieldLabel(field)}: ${clean(item.value, 600)}`));
    }
  }

  lines.push('', 'PatraPilot is an independent preparation tool. Possible matches are not proof of authenticity or acceptance. Check the originals and current official instructions; Passport authorities make the final decision.');
  if (!includePersonalDetails) lines.push('This summary omits applicant profile values by default.');
  lines.push('This file is saved on your device when downloaded. Keep it private and delete it when no longer needed.');
  return `${lines.join('\n')}\n`;
}

export function isSummaryPersonalChoiceEnabled(choice, caseId) {
  return Boolean(caseId && choice?.caseId === caseId && choice?.enabled === true);
}
