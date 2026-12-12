import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  ArrowRight, ArrowUpRight, Check, ClipboardText, FileText, PaperPlaneTilt,
  DownloadSimple, Plus, Printer, ShieldCheck, Trash, UploadSimple, WarningCircle, X,
} from '@phosphor-icons/react';
import '@fontsource-variable/outfit/wght.css';
import '@fontsource/instrument-serif/400.css';
import { useCase } from './useCase';
import { CaseChat, fileAccept } from './CaseChat';
import { ExperienceRating } from './ExperienceRating';
import { QuestionPresets } from './chatQuestions';
import { nextAction, nextActionSources } from './caseWorkflow';
import { buildPreparationSummary, isSummaryPersonalChoiceEnabled } from './preparationSummary.js';
import { PassportArrival } from './PassportGlobe';
import { chatModeIsConfirmed, hasEncryptedCaseStore, isReadOnlyPreview, isStatelessPreview } from './previewMode';
import './style.css';
import './workflow.css';
import './chat-questions.css';
import './patra-chat.css';

const fieldNames = {
  applicant_name: 'Full name', date_of_birth: 'Date of birth', place_of_birth: 'Place of birth',
  father_name: 'Father’s name', mother_name: 'Mother’s name', spouse_name: 'Spouse’s name',
  present_address: 'Present address', pin: 'PIN code', application_type: 'Application type',
  scheme: 'Scheme', appointment_date: 'Appointment date', appointment_location: 'Appointment centre',
  employment_type: 'Employment', address_changed: 'Address changed', particulars_changed: 'Particulars changed',
  non_ecr: 'Non-ECR claim', non_ecr_basis: 'Non-ECR category', reissue_reason: 'Reissue reason',
  applicant_name_change: 'Applicant name change', relative_name_change: 'Family name change',
  fresh_name_change_type: 'Fresh name-change description', reissue_name_change_type: 'Reissue name-change description',
  relative_name_change_type: 'Relative name-change description',
  reissue_particular_change_type: 'Other Reissue change',
  rpo_address_jurisdiction: 'RPO jurisdiction', given_name: 'Given name', surname: 'Surname', expiry_over_three_years: 'Expired more than three years ago',
  citizenship_basis: 'Indian citizenship basis',
  minor_situation: 'Minor’s family or guardian situation',
  minor_adoption_route: 'Adoption route',
  minor_parental_consent: 'Parental consent', minor_parent_passport_status: 'Parent passport status',
  minor_validity: 'Minor passport validity option',
  passport_number_readable: 'Passport number readable', passport_name_legible: 'Name legible',
  passport_photo_intact: 'Photograph intact', passport_damaged_beyond_recognition: 'Damage classification',
  old_passport_copy_available: 'Old passport copy available',
  objection_code: 'Objection code',
  tatkaal_background_screen: 'Tatkaal travel, legal and police screening',
  tatkaal_origin_screen: 'Tatkaal origin screening',
  tatkaal_fresh_category_screen: 'Tatkaal fresh-application categories',
  tatkaal_reissue_change_screen: 'Tatkaal reissue changes',
  tatkaal_minor_annexure_c_screen: 'Tatkaal minor Annexure C screening',
};

const documentNames = {
  application: 'Application', receipt: 'Appointment receipt', birth_certificate: 'Birth certificate',
  matriculation_certificate: 'Matriculation certificate', aadhaar: 'Aadhaar', old_passport: 'Previous passport',
  diploma_pass_certificate: 'Recognized diploma pass certificate', nursing_certificate: 'Nursing certificate',
  professional_degree_certificate: 'Professional degree certificate', immigration_visa: 'Permanent immigration visa',
  permanent_resident_card: 'Permanent resident card',
  passport_pages_travel_history: 'Passport pages for overseas-stay evidence', overseas_travel_statement: 'Overseas travel dates statement',
  continuous_discharge_certificate: 'Continuous Discharge Certificate (CDC)',
  pan: 'PAN card', government_service_record: 'Government service record', driving_licence: 'Driving licence',
  voter_id: 'Election photo ID', life_insurance_policy: 'Life insurance policy', bank_passbook: 'Bank passbook',
  rent_agreement: 'Rent agreement', water_bill: 'Water bill', telephone_bill: 'Telephone bill',
  electricity_bill: 'Electricity bill', tax_assessment_order: 'Income tax assessment order', gas_connection: 'Gas connection',
  employer_address_certificate: 'Employer’s address certificate', spouse_passport: 'Spouse’s passport',
  tatkaal_undertaking: 'Tatkaal scheme undertaking',
  parent_passport: 'Parent’s passport', marriage_certificate: 'Parents’ marriage certificate',
  annexure_c: 'Annexure C declaration', annexure_d: 'Annexure D declaration',
  adoption_deed: 'Court-attested adoption deed', adoption_declaration: 'Adoption declaration',
  objection_notice: 'Passport objection notice',
  other: 'Other document',
};

const fieldOrder = [
  'applicant_name', 'date_of_birth', 'place_of_birth', 'father_name', 'mother_name', 'spouse_name', 'present_address', 'pin',
];
const sections = ['Checklist', 'Documents', 'Consultation'];
const formatDate = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
const statusText = {
  no_matching_upload: 'No matching upload', candidate_documents_found: 'Possible match · verify original',
  conditional: 'Depends on your answers', review_uploads: 'Review uploaded evidence',
};
const readingText = { complete: 'Fields read', partial: 'Partial reading', unreadable: 'Could not read', needs_review: 'Review the reading' };

function titleOf(value) {
  return value ? value.replaceAll('_', ' ').replace(/^[a-z]/, (char) => char.toUpperCase()) : 'Document';
}

function positiveRetentionDays(health) {
  const days = health?.case_retention_days;
  return typeof days === 'number' && Number.isFinite(days) && days > 0 ? days : null;
}

function displayValue(field, value) {
  if (!value) return 'Undetected';
  if ((field === 'date_of_birth' || field === 'appointment_date') && /^\d{4}-\d{2}-\d{2}$/.test(value)) {
    const parsed = new Date(`${value}T00:00:00Z`);
    if (Number.isFinite(parsed.valueOf())) return formatDate.format(parsed);
  }
  return value;
}

function docFields(doc) {
  if (!doc) return {};
  const fields = Object.fromEntries(Object.entries(doc.fields).map(([key, item]) => [key, item.value]));
  const result = { ...fields, ...doc.corrections };
  if (doc.type === 'objection_notice' && !Object.hasOwn(result, 'objection_code')) result.objection_code = '';
  if (!Object.hasOwn(result, 'applicant_name') && doc.type !== 'spouse_passport' && result.holder_name) result.applicant_name = result.holder_name;
  if (!Object.hasOwn(result, 'present_address') && result.document_address) result.present_address = result.document_address;
  return result;
}

function recordSources(list = []) {
  return Array.from(new Map(list.map((source) => [source.id, source])).values());
}

function Sources({ items = [] }) {
  const references = recordSources(items);
  if (!references.length) return null;
  return <div className="source-list"><span className="sources-label">Official sources</span><ul className="sources">
    {references.map((source) => <li key={source.id}>
      <a href={source.url} target="_blank" rel="noreferrer" title={source.locator}>
        <span className="source-id">{source.id}</span><span>{source.title}</span><ArrowUpRight size={14} aria-hidden="true" />
      </a>
      {source.locator && <details className="source-locator"><summary>Reference note</summary><p>{source.locator}</p></details>}
    </li>)}
  </ul></div>;
}

function Sheet({ name, fields, rows, highlighted, side }) {
  return <article className={`sheet sheet-${side}`} style={{ gridRow: `span ${rows.length + 2}` }}>
    <h2>{name}</h2>
    {rows.map((field) => <div className={`sheet-row${field === highlighted ? ' differing' : ''}`} key={field}>
      <span>{fieldNames[field] || titleOf(field)}</span>
      <strong>{displayValue(field, fields[field])}</strong>
    </div>)}
    <div className="sheet-bottom" />
  </article>;
}

function Comparison({ caseData, report, choose, upload, checklist, focusIndex, setFocusIndex }) {
  const docs = caseData.documents;
  const findings = report?.findings || [];
  const issue = findings[focusIndex] || findings[0];
  const profile = Object.fromEntries(Object.entries(caseData.profile).map(([field, item]) => [field, item.value]));
  const intake = docs.find((doc) => doc.type === 'application') || docs.find((doc) => doc.type === 'receipt');
  const first = issue ? docs.find((doc) => doc.id === issue.left.document_id) : intake;
  const second = issue ? docs.find((doc) => doc.id === issue.right.document_id) : docs.find((doc) => doc.id !== intake?.id);
  const left = first ? docFields(first) : profile;
  const right = docFields(second);
  if (issue) {
    left[issue.field] = issue.left.value;
    right[issue.field] = issue.right.value;
  }
  const names = [first ? documentNames[first.type] || titleOf(first.type) : 'Case profile',
    second ? documentNames[second.type] || titleOf(second.type) : 'Supporting document'];
  const rows = fieldOrder.filter((field) => left[field] || right[field]);
  if (!rows.length) rows.push('applicant_name', 'date_of_birth');
  const compactRows = [...new Set([...rows.slice(0, 3), ...(issue ? [issue.field] : [])])];

  return <>
    <header className="page-heading">
      <p className="case-context">
        {caseData.is_demo ? 'Fictional example' : 'Passport preparation'}
        {caseData.profile.appointment_date?.value && <><span aria-hidden="true"> · </span>
          Appointment <strong>{displayValue('appointment_date', caseData.profile.appointment_date.value)}</strong></>}
      </p>
      <h1>Compare your documents</h1>
    </header>
    {findings.length > 1 && <label className="issue-picker">Difference to review
      <select value={focusIndex < findings.length ? focusIndex : 0} onChange={(event) => setFocusIndex(Number(event.target.value))}>
        {findings.map((finding, index) => <option key={index} value={index}>{fieldNames[finding.field] || titleOf(finding.field)} ({index + 1} of {findings.length})</option>)}
      </select>
    </label>}
    <div className="comparison-grid">
      <Sheet name={names[0]} fields={left} rows={compactRows} highlighted={issue?.field} side="left" />
      {second ? <Sheet name={names[1]} fields={right} rows={compactRows} highlighted={issue?.field} side="right" /> :
        <article className="sheet add-sheet" style={{ gridRow: `span ${compactRows.length + 2}` }}>
          <div><FileText size={33} weight="thin" aria-hidden="true" /><h2>Supporting document</h2>
            <p>Add a document to compare it with your application.</p>
            <button className="action secondary" onClick={upload}><Plus size={17} /> Add document</button></div>
        </article>}
    </div>
    <div className="action-rail">
      <div className="rail-copy">
        <span className={issue ? 'status-icon warning' : 'status-icon quiet'}>
          {issue ? <WarningCircle size={24} weight="duotone" aria-hidden="true" /> : <Check size={20} aria-hidden="true" />}
        </span>
        <strong>{issue ? 'Check the original before confirming this detail' : second ? 'No difference flagged in comparable fields' : 'Keep preparing while you gather documents'}</strong>
      </div>
      <button className="action primary" onClick={issue ? () => choose(issue, second) : checklist}>
        {issue ? 'Review this difference' : 'Open checklist'} <ArrowRight size={21} aria-hidden="true" />
      </button>
    </div>
  </>;
}

function Modal({ title, close, children }) {
  const dialog = useRef(null);
  useEffect(() => {
    const element = dialog.current;
    if (!element.open) element.showModal();
    return () => { if (element.open) element.close(); };
  }, []);
  return <dialog ref={dialog} onCancel={(event) => { event.preventDefault(); close(); }} aria-labelledby="modal-title">
    <div className="modal-heading"><h2 id="modal-title">{title}</h2><button className="icon-button" aria-label="Close dialog" onClick={close}><X size={22} /></button></div>
    {children}
  </dialog>;
}

function UploadDialog({ state, close, after, initialType }) {
  const [file, setFile] = useState(null);
  const [type, setType] = useState(initialType || '');
  const [privacyConsent, setPrivacyConsent] = useState(false);
  const modeConfirmed = chatModeIsConfirmed(state.health);
  const developmentCheckout = import.meta.env.DEV;
  const readOnlyPreview = isReadOnlyPreview(state.health);
  const statelessPreview = isStatelessPreview(state.health);
  const encryptedCaseStore = hasEncryptedCaseStore(state.health);
  const uploadsDisabled = developmentCheckout || !modeConfirmed || readOnlyPreview || state.health?.synthetic_only_uploads !== false;
  const fictionalOnlyMode = developmentCheckout || readOnlyPreview || state.health?.synthetic_only_uploads !== false;
  const retentionDays = positiveRetentionDays(state.health);
  const uploadHandling = !modeConfirmed ? 'Service and preview mode are not confirmed; file uploads are paused.'
    : fictionalOnlyMode ? 'This mode is for fictional or public-source material only. User file uploads are disabled; do not select identity documents or enter identity numbers.'
    : statelessPreview ? 'File uploads are off. The fixed fictional sample is rebuilt for each request.'
      : readOnlyPreview ? 'The fixed fictional sample is read-only; file uploads are off in this preview.'
        : uploadsDisabled ? 'This preview blocks uploaded documents; the built-in fictional example uses fictional files.'
        : `The browser sends the file to ${window.location.host}/api for extraction; a proxy or host may route it to the configured API service. Original bytes pass through API memory during extraction and are not saved to the encrypted case payload.`;
  const available = new Map(Object.entries(documentNames));
  for (const group of state.report?.requirements || []) {
    for (const option of group.options) if (!available.has(option.type)) available.set(option.type, option.label);
  }
  async function submit(event) {
    event.preventDefault();
    state.clearError();
    if (!file || uploadsDisabled || !privacyConsent) return;
    if (await state.upload(file, type || undefined, privacyConsent)) after();
  }
  return <Modal title="Add a document" close={close}>
    <form className="modal-form" onSubmit={submit}>
      <label className="file-picker"><UploadSimple size={28} weight="duotone" />
        <span>{uploadsDisabled ? (!modeConfirmed ? 'Upload and privacy mode are not confirmed' : fictionalOnlyMode ? 'Fictional/public-source material only · user uploads disabled' : 'Uploads are turned off in this preview') : 'Choose a PDF or image'}</span>
        <span className="muted">Up to 8 MiB</span>
        <input required type="file" accept={fileAccept} disabled={state.busy || uploadsDisabled}
          onChange={(event) => { setFile(event.target.files[0]); setPrivacyConsent(false); }} />
      </label>
      <label>Document type<select value={type} onChange={(event) => setType(event.target.value)}>
        <option value="">Detect from the document</option>
        {Array.from(available, ([key, name]) => <option key={key} value={key}>{name}</option>)}
      </select></label>
      <section className="privacy-disclosure" aria-label="How document data is handled">
        {uploadsDisabled && <p><strong>{!modeConfirmed ? 'Upload and storage safeguards are not confirmed yet.' : fictionalOnlyMode ? 'Use fictional or public-source materials only.' : 'Uploads are off in this preview.'}</strong> {!modeConfirmed
          ? 'Do not send identity documents until the service handling is confirmed.'
          : fictionalOnlyMode
            ? 'The file picker is disabled in this mode. Do not select or submit identity documents or enter identity numbers.'
            : 'The fictional sample is read-only. Check this service’s privacy notice before sharing personal information; do not send identity documents or identity numbers.'}</p>}
        {!uploadsDisabled && <p>Your browser sends the file to <strong>{window.location.host}/api</strong> for extraction. A proxy or hosting service may route it to the configured API host. Original bytes pass through API memory during extraction and are not saved to the encrypted case payload. {retentionDays
          ? `Extracted case details and chat are encrypted while stored and expire after ${retentionDays} days without API activity.`
          : 'Extracted case details and chat are encrypted while stored.'} Deleting the case removes the live database record, but does not guarantee removal from unmanaged backups, logs, host copies or browser downloads.</p>}
        <details>
          <summary>How this file and case are handled</summary>
          <ul>
            <li>{uploadHandling}</li>
            <li>{statelessPreview
              ? 'PatraPilot does not save the sample case or chat. Each follow-up sends your question and up to six prior chat turns to this service; the thread stays in this tab until you leave, reload, or open a case.'
              : !modeConfirmed ? 'Storage, retention, and deletion details are unavailable until the API confirms service and preview mode.'
                : encryptedCaseStore && retentionDays
                  ? `Case records are encrypted while stored and expire after ${retentionDays} days without activity. Deletion removes the live database record but does not guarantee removal from unmanaged backups, logs, host copies, or browser downloads.`
                  : encryptedCaseStore ? 'Case records are encrypted while stored. Deleting a case removes the live database record but does not guarantee removal from unmanaged backups, logs, host copies, or browser downloads.'
                    : 'The service has not confirmed its case storage mode. Review its privacy notice before sharing personal information.'}</li>
            <li>{statelessPreview
              ? 'This stateless preview accepts no files and saves no sample or chat server-side; hosting logs may have separate retention. It does not send uploaded documents to hosted model providers.'
              : !modeConfirmed ? 'Do not send identity documents or identity numbers until service handling is confirmed.'
                : 'Backups, hosting logs, proxy buffers and host copies can have separate handling or retention. Hosted model consultation is restricted to explicitly synthetic cases and real-case documents are not sent to hosted model providers. Verify the actual API host, location and privacy notice before sharing personal information.'}</li>
          </ul>
        </details>
        {!uploadsDisabled && <label className="upload-dialog-consent"><input type="checkbox" required checked={privacyConsent}
          onChange={(event) => setPrivacyConsent(event.target.checked)} />
          <span>I have read this processing notice and acknowledge this file will be sent for extraction.</span>
        </label>}
        {!uploadsDisabled && <small className="upload-acknowledgement-note">This acknowledgement records the displayed notice. It is not proof of identity, a complete privacy notice, or a legal determination.</small>}
      </section>
      {state.error && <p className="inline-error" role="alert">{state.error}</p>}
      {state.activity && <p className="upload-progress" role="status">{state.activity.label} <strong>{state.activity.documentName}</strong></p>}
      <button className="action primary" type="submit" disabled={!!state.busy || !file || uploadsDisabled || !privacyConsent}>{state.busy ? 'Reading document…' : 'Read document'} <ArrowRight size={19} /></button>
    </form>
  </Modal>;
}

function ReviewDialog({ state, issue, document, close, openChecklist }) {
  const editable = document ? docFields(document) : {};
  const [field, setField] = useState(issue?.field || Object.keys(editable)[0] || 'applicant_name');
  const [editing, setEditing] = useState(!issue);
  const [documentType, setDocumentType] = useState(document?.type);
  const fieldReading = document?.fields?.[field];
  const ambiguousReading = fieldReading?.ambiguous === true;
  const hasCorrection = Object.hasOwn(document?.corrections || {}, field);
  const blankForUncertainRead = ambiguousReading && !hasCorrection;
  const candidates = Array.from(new Set([
    ...(Array.isArray(fieldReading?.candidates) ? fieldReading.candidates : []),
    ...(Array.isArray(fieldReading?.raw_values) ? fieldReading.raw_values : []),
    fieldReading?.raw,
  ].map((candidate) => {
    if (typeof candidate === 'string') return candidate.trim();
    if (typeof candidate?.raw === 'string') return candidate.raw.trim();
    if (typeof candidate?.value === 'string') return candidate.value.trim();
    return '';
  }).filter(Boolean)));
  const initial = blankForUncertainRead ? '' : issue?.right.value || '';
  const correctionValue = blankForUncertainRead ? '' : initial || editable[field] || '';
  async function submit(event) {
    event.preventDefault();
    const value = String(new FormData(event.currentTarget).get('correction') || '').trim();
    const previous = correctionValue;
    const fields = value !== previous ? { [field]: value || null } : {};
    const type = documentType !== document.type ? documentType : undefined;
    if (!type && !Object.keys(fields).length || await state.correctDocument(document.id, fields, type)) close();
  }
  const label = fieldNames[field] || titleOf(field);
  return <Modal title={issue ? `Review ${fieldNames[issue.field]?.toLowerCase() || 'this detail'}` : `Review ${documentNames[document.type] || titleOf(document.type)}`} close={close}>
    {issue && <><div className="review-values">
      <p><span>{documentNames[issue.left.document_type] || 'Case profile'}</span><strong>{displayValue(issue.field, issue.left.value)}</strong></p>
      <p><span>{documentNames[issue.right.document_type] || 'Supporting evidence'}</span><strong>{displayValue(issue.field, issue.right.value)}</strong></p>
    </div><p className="next-step-detail">{issue.next_step}</p></>}
    {document && editing && <form className="modal-form" onSubmit={submit}>
      <p className="muted">Use this editor to fix a reading error after checking the original.</p>
      {ambiguousReading && <div className="rule-block attn" aria-label="Uncertain OCR reading">
        <strong>Uncertain reading</strong>
        <p>Compare the reference text with your original document. No candidate is selected or saved automatically; enter the value you confirm, then choose Save.</p>
        {candidates.length > 0 ? <ul className="gap-list">{candidates.map((candidate, index) =>
          <li key={`${candidate}-${index}`}>{candidate}</li>)}</ul> : <p>No readable text candidate was retained for this field.</p>}
      </div>}
      {!issue && <>
        <label>Document type<select value={documentType} onChange={(event) => setDocumentType(event.target.value)}>
          {Object.entries({ [document.type]: titleOf(document.type), ...documentNames }).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
        </select></label>
        <label>Extracted field<select value={field} onChange={(event) => setField(event.target.value)}>
          {Object.keys({ applicant_name: null, date_of_birth: null, ...editable }).map((key) => <option key={key} value={key}>{fieldNames[key] || titleOf(key)}</option>)}
        </select></label>
      </>}
      <label>{label}<input key={field} name="correction" type={field === 'date_of_birth' || field === 'appointment_date' ? 'date' : 'text'} maxLength={500} defaultValue={correctionValue} /></label>
      {state.error && <p className="inline-error" role="alert">{state.error}</p>}
      <button className="action primary" disabled={!!state.busy} type="submit">Save extracted value</button>
    </form>}
    {issue && !editing && <div className="modal-actions">
      <button className="action primary" onClick={openChecklist}>View accepted alternatives <ArrowRight size={18} /></button>
      {document && <button className="action secondary" onClick={() => setEditing(true)}>Correct the extraction</button>}
    </div>}
  </Modal>;
}

const choices = {
  application_type: ['fresh', 'reissue'], scheme: ['normal', 'tatkaal'], employment_type: ['government', 'retired government', 'other'],
  address_changed: ['yes', 'no'], particulars_changed: ['yes', 'no'], non_ecr: ['yes', 'no'],
  non_ecr_basis: ['education', 'age_over_50', 'diploma', 'nursing', 'professional_degree', 'permanent_immigration_visa', 'overseas_stay_over_three_years', 'seaman_cdc', 'another_basis'], applicant_name_change: ['yes', 'no', 'unsure'], relative_name_change: ['yes', 'no', 'unsure'],
  fresh_name_change_type: ['marriage_surname', 'other_change', 'unsure'],
  reissue_name_change_type: ['marriage', 'divorce_or_separation', 'remarriage', 'phonetic_discrepancy', 'major_change', 'government_employee', 'spouse_name_addition', 'unsure'],
  relative_name_change_type: ['father_or_mother', 'spouse', 'unsure'],
  reissue_particular_change_type: ['no_additional_change', 'sex', 'appearance', 'date_of_birth', 'place_of_birth', 'signature', 'ecr_deletion', 'multiple_or_unsure'],
  rpo_address_jurisdiction: ['inside', 'outside', 'unsure'],
  expiry_over_three_years: ['yes', 'no'],
  citizenship_basis: ['birth', 'registration', 'naturalisation', 'other'],
  minor_situation: ['ordinary', 'divorced parents', 'separated parents', 'one parent deceased', 'single parent',
    'born out of wedlock', 'adopted', 'surrogacy', 'legal guardian', 'child of government employee',
    'parents resident abroad', 'staying away from parents', 'naga origin', 'jammu and kashmir origin', 'other', 'unsure'],
  minor_parental_consent: ['both parents consent', 'one parent did not consent', 'consent not possible', 'unsure'],
  minor_adoption_route: ['adopted by Indian parents', 'adopted by foreign parents', 'unsure'],
  minor_parent_passport_status: [
    'at least one parent has a valid passport with spouse name endorsed',
    'a parent has a valid passport but spouse name is not endorsed',
    'neither parent has a valid passport', 'unsure',
  ],
  minor_validity: ['short validity', 'full validity', 'unsure'],
  passport_number_readable: ['yes', 'no', 'unsure'], passport_name_legible: ['yes', 'no', 'unsure'],
  passport_photo_intact: ['yes', 'no', 'unsure'], passport_damaged_beyond_recognition: ['yes', 'no', 'unsure'],
  old_passport_copy_available: ['yes', 'no', 'unsure'],
  tatkaal_background_screen: ['no', 'yes', 'unsure'],
  tatkaal_origin_screen: ['no', 'yes', 'unsure'],
  tatkaal_fresh_category_screen: ['no', 'yes', 'unsure'],
  tatkaal_reissue_change_screen: ['no', 'yes', 'unsure'],
  tatkaal_minor_annexure_c_screen: ['no', 'yes', 'unsure'],
};

const choiceNames = {
  non_ecr_basis: {
    education: 'Matriculation or higher education', age_over_50: 'Above age 50', diploma: 'Qualifying NCVT / SCVT or recognized polytechnic diploma',
    nursing: 'Nursing qualification recognized under the Indian Nursing Council Act', professional_degree: 'Professional degree held by me',
    permanent_immigration_visa: 'Permanent immigration visa / permanent resident card', another_basis: 'Another category or unsure',
    overseas_stay_over_three_years: 'More than three years abroad (continuous or broken periods)',
    seaman_cdc: 'Seaman holding a Continuous Discharge Certificate (CDC)',
  },
  fresh_name_change_type: {
    marriage_surname: 'Surname change due to marriage', other_change: 'Another requested name change', unsure: 'Unsure',
  },
  reissue_name_change_type: {
    marriage: 'Name/surname change due to marriage', divorce_or_separation: 'Divorce or separation',
    remarriage: 'Remarriage', phonetic_discrepancy: 'Limited phonetic spelling discrepancy',
    major_change: 'Major name change', government_employee: 'Government/public-sector employee change',
    spouse_name_addition: 'Adding a spouse name', unsure: 'Unsure',
  },
  relative_name_change_type: {
    father_or_mother: 'Father or mother name', spouse: 'Spouse', unsure: 'Unsure',
  },
  reissue_particular_change_type: {
    no_additional_change: 'No additional non-name change',
    sex: 'Change in sex', appearance: 'Change of appearance', date_of_birth: 'Change or correction of date of birth',
    place_of_birth: 'Change or correction of place of birth', signature: 'Change in signature',
    ecr_deletion: 'ECR deletion', multiple_or_unsure: 'More than one change or unsure',
  },
  minor_parent_passport_status: {
    'at least one parent has a valid passport with spouse name endorsed': 'At least one valid parent passport shows the spouse-name endorsement',
    'a parent has a valid passport but spouse name is not endorsed': 'A parent passport is valid, but the spouse-name endorsement is missing',
    'neither parent has a valid passport': 'Neither parent has a valid passport',
    unsure: 'Unsure',
  },
  minor_adoption_route: {
    'adopted by Indian parents': 'Adopted by Indian parents',
    'adopted by foreign parents': 'Adopted by foreign parents',
    unsure: 'Unsure',
  },
  minor_validity: {
    'short validity': 'Regular minor passport validity',
    'full validity': 'Full validity (10 years)',
    unsure: 'Unsure',
  },
};

function ProfileForm({ fields, profile, update, busy, buttonLabel = 'Update checklist' }) {
  if (!fields.length) return null;
  const key = fields.map((item) => `${item.field}:${profile[item.field]?.value || ''}`).join('|');
  async function submit(event) {
    event.preventDefault();
    const entries = new FormData(event.currentTarget);
    await update(Object.fromEntries(Array.from(entries, ([field, value]) => [field, value.trim() || null])));
  }
  return <form key={key} className="profile-form" onSubmit={submit}>
    {fields.map(({ field, question }) => <label key={field}>
      {question || fieldNames[field] || titleOf(field)}
      {choices[field] ? <select name={field} defaultValue={profile[field]?.value || ''}>
        <option value="">Choose an answer</option>{choices[field].map((value) => <option key={value} value={value}>{choiceNames[field]?.[value] || titleOf(value)}</option>)}
      </select> : <input name={field} maxLength={500} type={field.endsWith('_date') || field === 'date_of_birth' ? 'date' : 'text'} defaultValue={profile[field]?.value || ''} />}
    </label>)}
    <button type="submit" className="action primary" disabled={!!busy}>{buttonLabel}</button>
  </form>;
}

function RequirementGroups({ groups, upload, compact = false, readOnly = false }) {
  return groups.map((group, index) => <details className="rule-block" key={group.id} open={!compact && index === 0 ? true : undefined}>
    <summary className="requirement-summary"><strong>{group.label}</strong><span className={`requirement-status ${group.status}`}>{statusText[group.status] || titleOf(group.status)}</span></summary>
    <p>{group.note}</p>
    <p className="count-note">{group.operator === 'all'
      ? (group.options.length > 1 ? 'Bring all listed items' : 'Bring the listed item')
      : `Select ${group.minimum === 1 ? 'one' : group.minimum} applicable ${group.minimum === 1 ? 'option' : 'options'}`}</p>
    <ul className="options-list">{group.options.map((option) => <li key={option.type}>
      <div><strong>{option.label}</strong>{option.qualifier && <p className="muted">{option.qualifier}</p>}</div>
      <div className="option-action">
        {option.uploads.length > 0 ? <span>{option.uploads.some((item) => item.status === 'candidate') ? 'Matching upload' : 'Review upload'}</span>
          : <button className="text-button" type="button" disabled={readOnly} onClick={() => upload(option.type)} aria-label={`Add ${option.label}`}><Plus size={16} /> Add</button>}
      </div>
    </li>)}</ul>
    <Sources items={group.sources} />
  </details>);
}

function NameChangeGuidance({ items = [], compact = false }) {
  if (!items.length) return null;
  return <section className="name-change-panel" aria-labelledby={compact ? 'name-change-check-rail' : 'name-change-check'}>
    <h3 id={compact ? 'name-change-check-rail' : 'name-change-check'}>Name-change route to check</h3>
    <p className="muted">These official booklet rows are shown for comparison. PatraPilot does not verify this evidence or mark the name-change packet ready.</p>
    {items.map((item, index) => <details className="rule-block attn" key={item.id} open={!compact && index === 0 ? true : undefined}>
      <summary>{item.title}</summary>
      <p>{item.text}</p>
      <Sources items={item.sources} />
    </details>)}
  </section>;
}

function ReissueParticularGuidance({ items = [], compact = false }) {
  if (!items.length) return null;
  return <section className="name-change-panel" aria-labelledby={compact ? 'reissue-particular-check-rail' : 'reissue-particular-check'}>
    <h3 id={compact ? 'reissue-particular-check-rail' : 'reissue-particular-check'}>Reissue change to check</h3>
    <p className="muted">These are references to the booklet’s change rows, separate from the required-document checklist. The Passport Office decides which route and evidence apply.</p>
    {items.map((item, index) => <details className="rule-block attn" key={item.id} open={!compact && index === 0 ? true : undefined}>
      <summary>{item.title}</summary>
      <p>{item.text}</p>
      {item.optional_recommendation && <p className="muted"><strong>Optional preparation from PatraPilot:</strong> {item.optional_recommendation}</p>}
      <Sources items={item.sources} />
    </details>)}
  </section>;
}

function Checklist({ state, upload, guide }) {
  const { report, caseData } = state;
  if (!report) return guide;
  return <>
    <div className="checklist-layout">
      <div className="checklist-main">
      <section className="workspace-panel" aria-labelledby="official-requirements">
        <h2 id="official-requirements">Official requirements</h2>
        {report.requirements.length === 0 && <p className="muted">{report.questions.length
          ? 'Answer the case questions above to see which documents apply.'
          : 'Check the official sources for the requirements for this case.'}</p>}
        {report.eligibility?.map((item, index) => <div className="rule-block attn" key={index}><h3>Eligibility to review</h3><p>{item.text}</p><Sources items={item.sources} /></div>)}
        <NameChangeGuidance items={report.name_change_guidance} />
        <ReissueParticularGuidance items={report.reissue_particular_guidance} />
        <RequirementGroups groups={report.requirements} upload={upload} />
        {report.appointment.length > 0 && <div className="rule-block"><h3>At the appointment</h3>
          {report.appointment.map((item, index) => <div key={index}><p>{item.text}</p><Sources items={item.sources} /></div>)}
        </div>}
        {report.findings.length > 0 && <div className="rule-block"><h3>Check before you go</h3>
          <ul className="gap-list">{report.findings.map((issue, index) => <li key={index}>
            <strong>{fieldNames[issue.field] || titleOf(issue.field)}</strong>
            <p>{displayValue(issue.field, issue.left.value)} and {displayValue(issue.field, issue.right.value)}</p>
            <p>{issue.next_step}</p>
          </li>)}</ul>
        </div>}
      </section>
      {report.recommendations.length > 0 && <section className="workspace-panel" aria-labelledby="optional-preparation">
        <h2 id="optional-preparation">Optional preparation from PatraPilot</h2>
        <p className="muted">Use these tips as backup after preparing the documents on your official checklist.</p>
        <ul className="gap-list">
          {report.recommendations.map((item) => <li key={item.id}>
            <strong>{item.title}</strong><p>{item.recommendation}</p>
          </li>)}
        </ul>
      </section>}
      </div>
      <aside className="checklist-aside">
        {guide}
        {(report.questions.length > 0 || Object.keys(caseData.profile).length > 0) && <section className="workspace-panel">
          <h2>Case details</h2>
          {report.questions.length > 0 && <details className="profile-details">
            <summary>See all questions</summary>
            <ProfileForm fields={report.questions} profile={caseData.profile} update={state.updateProfile} busy={state.busy} />
          </details>}
          {Object.keys(caseData.profile).length > 0 && <details className="profile-details">
            <summary>Review the extracted profile</summary>
            <ProfileForm fields={Object.keys(caseData.profile).map((field) => ({ field }))} profile={caseData.profile} update={state.updateProfile} busy={state.busy} />
          </details>}
        </section>}
        {report.coverage_gaps.length > 0 && <section className="workspace-panel"><h2>Still to check</h2>
          <ul className="gap-list">{report.coverage_gaps.map((gap) => <li key={gap}>{gap}</li>)}</ul>
          <Sources items={report.official_help} />
        </section>}
      </aside>
    </div>
  </>;
}

function Consultation({ state }) {
  const [message, setMessage] = useState('');
  const thread = state.caseData.messages;
  const latestMessage = thread.at(-1);
  async function submit(event) {
    event.preventDefault();
    if (message.trim() && await state.ask(message.trim())) setMessage('');
  }
  async function askPreset(question) {
    if (!state.busy) await state.ask(question);
  }
  return <>
    <header className="page-heading"><p className="case-context">{{ ollama: 'Local model', gemini: 'Gemini for fictional cases' }[state.health?.provider_mode] || 'Checklist mode'}</p><h1>Ask about your case</h1></header>
    <section className="workspace-panel consultation" aria-label="Case conversation">
      <div className="thread" aria-live="polite">
        {thread.length === 0 && <p>Ask what to bring, how to review a difference, or what to check first.</p>}
        {thread.map((turn, index) => <article key={index} className={`turn turn-${turn.role}`}>
          <strong>{turn.role === 'user' ? 'You' : 'PatraPilot'}</strong><p>{turn.content}</p><Sources items={turn.sources} />
        </article>)}
        {latestMessage?.role === 'assistant' && <ExperienceRating caseData={state.caseData} state={state} />}
        {(!latestMessage || latestMessage.role === 'assistant') && <QuestionPresets
          context={latestMessage?.content}
          label={thread.length ? 'Related questions' : 'Try asking'}
          onAsk={askPreset} disabled={!!state.busy} />}
      </div>
      <form className="chat-form" onSubmit={submit}>
        <label htmlFor="message">Your question</label>
        <textarea id="message" rows="2" maxLength={3000} value={message} onChange={(event) => setMessage(event.target.value)} placeholder="What should I check before my appointment?" required />
        <button className="action primary" type="submit" disabled={!!state.busy || !message.trim()}>{state.busy ? 'Checking…' : 'Ask PatraPilot'} <ArrowRight size={18} /></button>
      </form>
    </section>
  </>;
}

function DocumentList({ state, edit, upload }) {
  return <section className="document-list">
    <div className="section-heading"><h2>Documents you added</h2><button className="action secondary" onClick={upload}><Plus size={18} /> Add document</button></div>
    {state.caseData.documents.length === 0 && <p className="muted">Your uploaded documents will appear here.</p>}
    {state.caseData.documents.map((doc) => <div key={doc.id} className="document-row">
      <FileText size={24} weight="duotone" aria-hidden="true" />
      <div><strong>{documentNames[doc.type] || titleOf(doc.type)}</strong><p className="muted">{readingText[doc.status] || titleOf(doc.status)}</p>
        {doc.warnings.length > 0 && <details><summary>Reading notes</summary><ul>{doc.warnings.map((warning, index) => <li key={index}>{warning}</li>)}</ul></details>}
      </div>
      <button className="action inline" onClick={() => edit(doc)}>Review fields</button>
      <button className="icon-button" aria-label={`Remove ${documentNames[doc.type] || titleOf(doc.type)}`} onClick={() => {
        if (window.confirm('Remove this document and clear this case’s conversation?')) state.removeDocument(doc.id);
      }}><Trash size={20} /></button>
    </div>)}
  </section>;
}

function WorkflowGuide({ state, guide, upload, review, skip, showChecklist, ask, chat = false, readOnly = false }) {
  const { kind, title, description, issue, document, group, reviewKey, questions } = guide;
  const documentAction = kind === 'start' || kind === 'intake';
  const previewStart = readOnly && !state.caseData && kind === 'start';

  return <section className={`workflow-guide ${chat ? 'in-conversation' : ''}`} aria-label="Next step">
    <div className="guide-marker" aria-hidden="true">{chat ? <PaperPlaneTilt size={20} weight="fill" /> : <ArrowRight size={21} />}</div>
    <div className="guide-body">
      <div className="guide-copy" aria-live="polite">
        <h2>{previewStart ? 'Ask or open the fictional sample' : title}</h2>
        <p>{previewStart
          ? 'Ask a general passport question or use the preloaded sample to see how document comparison works.'
          : description}</p>
      </div>
      {kind === 'questions' && !readOnly && <ProfileForm fields={questions} profile={state.caseData.profile}
        update={state.updateProfile} busy={state.busy} />}
      {kind === 'evidence' && <RequirementGroups groups={[group]} upload={upload} readOnly={readOnly} />}
      {['eligibility', 'coverage'].includes(kind) && <Sources items={nextActionSources(state.report, kind)} />}
      <div className="guide-actions">
        {readOnly && !previewStart && <p className="muted">{state.caseData?.is_demo
          ? 'This fictional example is read-only in the hosted preview.'
          : 'This public preview is read-only. Ask a general question or walk through the fictional sample above.'}</p>}
        {!readOnly && documentAction && <button disabled={state.busy} className="action primary" type="button"
          onClick={() => upload()}><Plus size={19} /> {chat ? 'Attach a document' : 'Add application or receipt'}</button>}
        {!readOnly && kind === 'start' && <button className="text-button" type="button" disabled={state.busy} onClick={() => state.create()}>Enter case details instead</button>}
        {!readOnly && kind === 'difference' && <button className="action primary" type="button" onClick={() => review(issue)}>Compare the two values <ArrowRight size={17} /></button>}
        {!readOnly && kind === 'document' && <button className="action primary" type="button" onClick={() => review(null, document)}>Review the reading <ArrowRight size={17} /></button>}
        {!readOnly && reviewKey && <button className="text-button" type="button" onClick={() => skip(reviewKey)}>
          {kind === 'intake' ? 'Enter case details instead' : 'Keep it for review and continue'}
        </button>}
        {!readOnly && kind === 'originals' && !chat && <button className="text-button" type="button" onClick={showChecklist}>Review the checklist <ArrowRight size={17} /></button>}
        {!readOnly && chat && kind === 'originals' && <button className="text-button" type="button" disabled={state.busy}
          onClick={() => ask('What should I check before my appointment?')}>What should I check before the appointment?</button>}
      </div>
    </div>
  </section>;
}

function CaseOverview({ caseData, report }) {
  const count = caseData.documents.length;
  const details = [caseData.profile.application_type?.value, caseData.profile.scheme?.value].filter(Boolean);
  const unresolved = report?.findings?.length || 0;
  return <div className="case-overview">
    <span><FileText size={16} /> {count} {count === 1 ? 'document' : 'documents'} added</span>
    {details.length > 0 && <span>{details.map(titleOf).join(' · ')}</span>}
    {unresolved > 0 && <span className="overview-review"><WarningCircle size={17} /> {unresolved} {unresolved === 1 ? 'difference' : 'differences'} flagged</span>}
    {caseData.is_demo && <span>Fictional case</span>}
  </div>;
}

function PreparationSummary({ text, includePersonalDetails, setIncludePersonalDetails, download, print, persistentService = false }) {
  return <details className="rule-block appointment-summary">
    <summary>Appointment-day summary</summary>
    <p>This summary separates the official checklist, open checks and optional backups. Possible matches still need an original-document check.</p>
    <label className="summary-personal-toggle"><input type="checkbox" checked={includePersonalDetails}
      onChange={(event) => setIncludePersonalDetails(event.target.checked)} />
      <span>Include this case’s profile details, which may contain names, dates, addresses and sensitive answers. Off by default.</span>
    </label>
    <div className="summary-actions">
      <button className="action secondary" type="button" onClick={download}><DownloadSimple size={17} /> Download text</button>
      <button className="action secondary" type="button" onClick={print}><Printer size={17} /> Print / Save as PDF</button>
    </div>
    <details className="summary-preview"><summary>Preview summary</summary><pre>{text}</pre></details>
    <p className="muted">{persistentService
      ? 'Downloads and printing happen in this browser. They create a separate copy outside PatraPilot’s case encryption.'
      : 'Downloads and printing happen in this browser. They create a separate local copy.'}</p>
  </details>;
}

function ChatChecklist({ state, upload, summaryText, includePersonalDetails, setIncludePersonalDetails, downloadSummary, printSummary, readOnly = false }) {
  const { report, caseData } = state;
  const persistentService = hasEncryptedCaseStore(state.health);
  if (!caseData || !report) return <p className="muted">Add your application or enter case details to see your checklist.</p>;
  return <>
    <CaseOverview caseData={caseData} report={report} />
    <div className="checklist-legend" aria-label="How to read this checklist">
      <p><strong>Official requirements</strong><span>Use the cited checklist and case conditions as your main guide.</span></p>
      <p><strong>Optional safety-net notes</strong><span>Extra preparation only; these notes do not change the official checklist.</span></p>
    </div>
    <PreparationSummary text={summaryText} includePersonalDetails={includePersonalDetails}
      setIncludePersonalDetails={setIncludePersonalDetails} download={downloadSummary} print={printSummary}
      persistentService={persistentService} />
    {report.case_objections?.length > 0 && <details className="rule-block objection-checklist" open>
      <summary>Objection notice guidance</summary>
      {report.case_objections.map((item) => <article key={item.document_id || item.code || item.status}>
        <p><strong>{item.code || 'Code not confirmed'}</strong></p>
        <p>{item.text}</p><Sources items={item.sources} />
      </article>)}
      <p className="muted">This guidance covers only the visible code and the limited official entries reviewed. Follow the notice and confirm unclear points with its issuing Passport Office.</p>
    </details>}
    {report.questions.length > 0 && !readOnly && <details className="profile-details">
      <summary>See all case questions</summary>
      <ProfileForm fields={report.questions} profile={caseData.profile} update={state.updateProfile} busy={state.busy} />
    </details>}
    <NameChangeGuidance items={report.name_change_guidance} compact />
    <ReissueParticularGuidance items={report.reissue_particular_guidance} compact />
    {report.requirements.length > 0 && <RequirementGroups groups={report.requirements} upload={upload} compact readOnly={readOnly} />}
    {report.appointment.length > 0 && <details className="rule-block">
      <summary>At the appointment</summary>
      {report.appointment.map((item, index) => <div key={index}><p>{item.text}</p><Sources items={item.sources} /></div>)}
    </details>}
    {report.recommendations.length > 0 && <details className="rule-block">
      <summary>Optional preparation</summary>
      <ul className="gap-list">{report.recommendations.map((item) => <li key={item.id}><strong>{item.title}</strong><p>{item.recommendation}</p></li>)}</ul>
    </details>}
    {report.findings.length > 0 && <details className="rule-block">
      <summary>Differences to review</summary>
      <ul className="gap-list">{report.findings.map((item, index) => <li key={index}>
        <strong>{fieldNames[item.field] || titleOf(item.field)}</strong>
        <p>{displayValue(item.field, item.left.value)} and {displayValue(item.field, item.right.value)}</p><p>{item.next_step}</p>
      </li>)}</ul>
    </details>}
    {report.coverage_gaps.length > 0 && <details className="rule-block">
      <summary>Check with Passport Seva</summary>
      <ul className="gap-list">{report.coverage_gaps.map((gap) => <li key={gap}>{gap}</li>)}</ul>
      <Sources items={report.official_help} />
    </details>}
  </>;
}

function WelcomeScene({ state, upload, demo }) {
  const modeConfirmed = chatModeIsConfirmed(state.health);
  const developmentCheckout = import.meta.env.DEV;
  const readOnlyPreview = isReadOnlyPreview(state.health);
  const statelessPreview = isStatelessPreview(state.health);
  const encryptedCaseStore = hasEncryptedCaseStore(state.health);
  const uploadsDisabled = developmentCheckout || !modeConfirmed || readOnlyPreview || state.health?.synthetic_only_uploads !== false;
  const fictionalOnlyMode = developmentCheckout || readOnlyPreview || state.health?.synthetic_only_uploads !== false;
  const retentionDays = positiveRetentionDays(state.health);
  const uploadHandling = !modeConfirmed ? 'Service and preview mode are not confirmed. File uploads are paused.'
    : fictionalOnlyMode ? 'This mode is for fictional or public-source material only. User file uploads are disabled; do not select identity documents or enter identity numbers.'
    : statelessPreview ? 'File uploads are off. The fictional sample is rebuilt for each request.'
      : readOnlyPreview ? 'The fictional sample is read-only and file uploads are off in this preview.'
        : uploadsDisabled ? 'File uploads are off in this build; the sample uses fictional files.'
          : `The browser sends selected files to ${window.location.host}/api for extraction; a proxy or host may route them to the configured API service. Original bytes pass through API memory during extraction and are not saved to the encrypted case payload.`;
  const privacyDetails = <details className="privacy-brief">
    <summary>Privacy and file handling</summary>
    <ul>
      <li>PatraPilot is independent and not affiliated with Passport Seva or the Government of India. Passport officials decide eligibility, document acceptance and issuance.</li>
      <li>{uploadHandling}</li>
      {statelessPreview
        ? <li>PatraPilot does not save the fictional sample case or chat. Each follow-up sends your question and up to six prior chat turns to this service; the thread stays in this tab until you leave, reload, or open a case. Hosting logs may have separate retention.</li>
        : encryptedCaseStore
          ? <li>{retentionDays
            ? readOnlyPreview
              ? `The fictional sample case is encrypted while stored and expires after ${retentionDays} days without activity. Hosting logs or backups may have separate retention.`
              : `Case profiles, extracted details, corrections and chat are encrypted while stored. Cases expire after ${retentionDays} days without API activity. Deletion removes the live database record but does not guarantee removal from unmanaged backups, logs, host copies, or browser downloads.`
            : readOnlyPreview ? 'The fictional sample case is encrypted while stored. Hosting logs or backups may have separate retention.'
              : 'Case profiles, extracted details, corrections and chat are encrypted while stored. Deletion removes the live database record but does not guarantee removal from unmanaged backups, logs, host copies, or browser downloads.'}</li>
          : <li>{modeConfirmed
            ? 'The service has not confirmed its case storage mode. Review its privacy notice before sharing personal information.'
            : 'Storage, retention and deletion details are unavailable until the API and preview mode are confirmed.'}</li>}
      {readOnlyPreview && state.health?.read_only_demo_chat === true && !statelessPreview &&
        <li>For this fixed read-only sample, each question and up to six prior chat turns are sent to this service. Chat turns stay in this tab and are not saved with the encrypted case; hosting logs or backups may have separate retention.</li>}
      {readOnlyPreview && !statelessPreview && state.health?.read_only_demo_chat !== true &&
        <li>General questions send the question and up to six prior chat turns to this service for an answer. That thread stays in this tab and is not saved with the case; hosting logs or backups may have separate retention.</li>}
      <li>{fictionalOnlyMode
        ? 'This mode has no approved public real-document handling. User uploads are disabled and hosted model consultation is limited to explicitly synthetic cases.'
        : uploadsDisabled ? 'File uploads are unavailable in this service mode.'
          : 'Hosted model consultation is restricted to explicitly synthetic cases; real-case documents are not sent to hosted model providers. Verify the actual API host and its privacy terms.'}</li>
      <li>{fictionalOnlyMode
        ? 'This mode is limited to fictional or public-source material. File uploads are disabled; do not select identity documents or enter identity numbers.'
        : uploadsDisabled ? 'Do not send identity documents or identity numbers while file handling is unavailable.'
          : 'Verify the actual API host, provider, service location, privacy notice and retention terms before sending personal documents.'}</li>
    </ul>
  </details>;
  return <section className="welcome-scene chat-welcome chat-intake" aria-labelledby="chat-welcome-title">
    <div className="intake-illustration"><PassportArrival /></div>
    <div className="welcome-copy">
      <p className="welcome-eyebrow">Independent passport preparation</p>
      <h1 id="chat-welcome-title">What would you like to work through?</h1>
      <p>{uploadsDisabled
        ? !modeConfirmed
          ? 'Service mode is unconfirmed. Messages and the sample are paused until storage and chat capabilities are checked.'
          : fictionalOnlyMode
            ? 'Ask about Non-ECR, a document mismatch, or an appointment. Open the built-in fictional sample to see the document flow; this mode accepts only fictional/public-source material and no user files.'
          : readOnlyPreview
            ? 'Ask about Non-ECR, a document mismatch, or an appointment. You can also open the fictional sample; keep identity details out of this preview.'
            : 'Ask about Non-ECR, a document mismatch, or an appointment. You can also explore the fictional sample while file uploads are off.'
        : 'Ask about Non-ECR, a document mismatch, or an appointment. Add an application or receipt when you want to compare details.'}</p>
      <div className="welcome-actions">
        {!uploadsDisabled && <button className="action primary" type="button" onClick={() => upload()} disabled={!!state.busy}>
          <UploadSimple size={18} aria-hidden="true" /> Add a document <ArrowRight size={16} aria-hidden="true" />
        </button>}
        {uploadsDisabled && modeConfirmed && <button className="action primary" type="button" onClick={demo} disabled={!!state.busy}>
          <FileText size={17} aria-hidden="true" /> Open the fictional sample <ArrowRight size={16} aria-hidden="true" />
        </button>}
        {!uploadsDisabled && <button className="action secondary" type="button" onClick={demo} disabled={!!state.busy}>
          Explore a fictional case
        </button>}
      </div>
      <p className="intake-principle"><strong>Official requirements first.</strong> Optional safety-net notes are labeled separately.</p>
      <p className="local-note"><ShieldCheck size={16} aria-hidden="true" /> {uploadsDisabled
        ? !modeConfirmed ? 'Service mode is unconfirmed. Messages, uploads, and new cases are paused.'
          : fictionalOnlyMode ? 'Fictional/public-source material only · uploads off · do not enter identity documents or numbers.'
          : statelessPreview ? 'Fixed fictional sample · uploads off · general questions only until you open the sample.'
            : readOnlyPreview ? 'Fictional sample · read-only · uploads off.'
              : 'File uploads are off in this build.'
        : 'Your selected file goes to the configured service for extraction. Review the upload notice before sending.'}</p>
      {privacyDetails}
    </div>
  </section>;
}

function App() {
  const state = useCase();
  const [modal, setModal] = useState(null);
  const [checklistRequest, setChecklistRequest] = useState(0);
  const [summaryPersonalChoice, setSummaryPersonalChoice] = useState({ caseId: null, enabled: false });
  const [reviewed, setReviewed] = useState({ caseId: null, keys: new Set() });
  const activeId = state.caseData?.id;
  const persistentService = hasEncryptedCaseStore(state.health) && !isReadOnlyPreview(state.health);
  const readOnlyDemo = isReadOnlyPreview(state.health) && state.caseData?.is_demo === true;
  const guide = nextAction(state.caseData, state.report, reviewed.caseId === activeId ? reviewed.keys : new Set(),
    (field) => fieldNames[field] || titleOf(field));
  const includeSummaryPersonalDetails = isSummaryPersonalChoiceEnabled(summaryPersonalChoice, activeId);
  const summaryText = state.report && state.caseData
    ? buildPreparationSummary(state.report, state.caseData, includeSummaryPersonalDetails)
    : '';

  function switchTab() { setChecklistRequest((value) => value + 1); }
  function open(next) { state.clearError(); setModal(next); }
  function close() { if (!state.busy) { state.clearError(); setModal(null); } }
  const upload = (type) => open({ kind: 'upload', type: typeof type === 'string' ? type : '' });
  function review(issue, document) {
    const source = document || state.caseData?.documents.find((doc) => doc.id === issue?.right.document_id);
    open({ kind: 'review', issue, document: source });
  }
  function skip(key) {
    setReviewed((previous) => ({
      caseId: activeId,
      keys: new Set([...(previous.caseId === activeId ? previous.keys : []), key]),
    }));
  }
  const renderGuide = (attach, ask, readOnly = false) => <WorkflowGuide state={state} guide={guide} upload={attach}
    review={review} skip={skip} showChecklist={switchTab} ask={ask} chat readOnly={readOnly} />;

  async function demo() {
    await state.startDemo();
  }

  function downloadSummary() {
    const url = URL.createObjectURL(new Blob([summaryText], { type: 'text/plain;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = 'patrapilot-appointment-summary.txt';
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 0);
  }

  function printSummary() {
    const previous = document.body.dataset.patraPrint;
    const reset = () => {
      if (previous === undefined) delete document.body.dataset.patraPrint;
      else document.body.dataset.patraPrint = previous;
    };
    window.addEventListener('afterprint', reset, { once: true });
    document.body.dataset.patraPrint = 'summary';
    try { window.print(); } catch { reset(); }
  }

  return <div className="app-shell mode-chat">
    <a className="skip-link" href="#content">Skip to content</a>
    <header className="topbar">
      {state.caseData
        ? <button type="button" className="wordmark" onClick={switchTab} aria-label="Open your case file">
          <PaperPlaneTilt size={29} weight="fill" aria-hidden="true" /> PatraPilot
        </button>
        : <span className="wordmark"><PaperPlaneTilt size={29} weight="fill" aria-hidden="true" /> PatraPilot</span>}
      <p className="topbar-promise">Independent guidance. Official sources. Your next clear step.</p>
    </header>
    <main id="content" aria-busy={!!state.busy}>
      {state.error && modal && <div className="global-error" role="alert"><span>{state.error}</span><button className="icon-button" aria-label="Dismiss message" onClick={state.clearError}><X size={19} /></button></div>}
      {state.restoring ? <p className="restore-case" role="status">Opening your case…</p> : <CaseChat state={state} documentNames={documentNames}
        nameOf={(type) => documentNames[type] || titleOf(type)} review={(document) => review(null, document)}
        renderSources={(items) => <Sources items={items} />} renderGuide={renderGuide}
        renderChecklist={(attach) => <ChatChecklist state={state} upload={attach} summaryText={summaryText}
          includePersonalDetails={includeSummaryPersonalDetails}
          setIncludePersonalDetails={(enabled) => setSummaryPersonalChoice({ caseId: activeId, enabled })}
          downloadSummary={downloadSummary} printSummary={printSummary} readOnly={readOnlyDemo} />}
        welcome={(attach) => <WelcomeScene state={state} upload={attach} demo={demo} />}
        checklistRequest={checklistRequest} />}
      {summaryText && <section className="appointment-summary-print" aria-hidden="true"><h1>PatraPilot — appointment-day preparation summary</h1><pre>{summaryText}</pre></section>}
    </main>
    <footer className="footer"><p>Passport authorities make the final decision.</p>
      {activeId && persistentService && !readOnlyDemo && <button className="action inline" disabled={state.busy} onClick={async () => {
        if (window.confirm('Delete this case, extracted details, and conversation?') && await state.deleteCase()) switchTab('Documents');
      }}>Delete case</button>}
    </footer>
    {modal?.kind === 'upload' && <UploadDialog state={state} close={close} initialType={modal.type} after={() => setModal(null)} />}
    {modal?.kind === 'review' && <ReviewDialog state={state} issue={modal.issue} document={modal.document} close={close} openChecklist={() => { close(); switchTab('Checklist'); }} />}
  </div>;
}

createRoot(document.getElementById('root')).render(<App />);
