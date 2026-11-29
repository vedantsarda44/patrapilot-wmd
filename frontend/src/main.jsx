import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import {
  ArrowRight, ArrowUpRight, ChatCircleText, Check, ClipboardText, FileText, PaperPlaneTilt,
  Plus, Printer, ShieldCheck, Trash, UploadSimple, WarningCircle, X,
} from '@phosphor-icons/react';
import '@fontsource-variable/outfit';
import { useCase } from './useCase';
import { CaseChat, fileAccept } from './CaseChat';
import { ExperienceRating } from './ExperienceRating';
import { QuestionPresets } from './chatQuestions';
import { nextAction } from './caseWorkflow';
import { PassportGlobe } from './PassportGlobe';
import './style.css';
import './workflow.css';
import './chat-questions.css';

const fieldNames = {
  applicant_name: 'Full name', date_of_birth: 'Date of birth', place_of_birth: 'Place of birth',
  father_name: 'Father’s name', mother_name: 'Mother’s name', spouse_name: 'Spouse’s name',
  present_address: 'Present address', pin: 'PIN code', application_type: 'Application type',
  scheme: 'Scheme', appointment_date: 'Appointment date', appointment_location: 'Appointment centre',
  employment_type: 'Employment', address_changed: 'Address changed', particulars_changed: 'Particulars changed',
  non_ecr: 'Non-ECR claim', non_ecr_basis: 'Non-ECR category', reissue_reason: 'Reissue reason',
  applicant_name_change: 'Applicant name change', relative_name_change: 'Family name change',
  rpo_address_jurisdiction: 'RPO jurisdiction', given_name: 'Given name', surname: 'Surname', expiry_over_three_years: 'Expired more than three years ago',
  citizenship_basis: 'Indian citizenship basis',
  minor_situation: 'Minor’s family or guardian situation',
  minor_parental_consent: 'Parental consent', minor_parent_passport_status: 'Parent passport status',
  minor_validity: 'Minor passport validity option',
  passport_number_readable: 'Passport number readable', passport_name_legible: 'Name legible',
  passport_photo_intact: 'Photograph intact', passport_damaged_beyond_recognition: 'Damage classification',
  old_passport_copy_available: 'Old passport copy available',
};

const documentNames = {
  application: 'Application', receipt: 'Appointment receipt', birth_certificate: 'Birth certificate',
  matriculation_certificate: 'Matriculation certificate', aadhaar: 'Aadhaar', old_passport: 'Previous passport',
  pan: 'PAN card', government_service_record: 'Government service record', driving_licence: 'Driving licence',
  voter_id: 'Election photo ID', life_insurance_policy: 'Life insurance policy', bank_passbook: 'Bank passbook',
  rent_agreement: 'Rent agreement', water_bill: 'Water bill', telephone_bill: 'Telephone bill',
  electricity_bill: 'Electricity bill', tax_assessment_order: 'Income tax assessment order', gas_connection: 'Gas connection',
  employer_address_certificate: 'Employer’s address certificate', spouse_passport: 'Spouse’s passport',
  parent_passport: 'Parent’s passport', annexure_c: 'Annexure C declaration', annexure_d: 'Annexure D declaration',
  other: 'Other document',
};

const fieldOrder = [
  'applicant_name', 'date_of_birth', 'place_of_birth', 'father_name', 'mother_name', 'spouse_name', 'present_address', 'pin',
];
const sections = ['Checklist', 'Documents', 'Consultation'];
const formatDate = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
const statusText = {
  no_matching_upload: 'No matching upload', candidate_documents_found: 'Candidate found',
  conditional: 'Depends on your answers', review_uploads: 'Check uploaded evidence',
};
const readingText = { complete: 'Fields read', partial: 'Partial reading', unreadable: 'Could not read', needs_review: 'Review the reading' };

function titleOf(value) {
  return value ? value.replaceAll('_', ' ').replace(/^[a-z]/, (char) => char.toUpperCase()) : 'Document';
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
  return <ul className="sources" aria-label="Official sources">
    {references.map((source) => <li key={source.id}>
      <a href={source.url} target="_blank" rel="noreferrer" title={source.locator}>
        {source.title} <ArrowUpRight size={14} aria-hidden="true" />
      </a>
    </li>)}
  </ul>;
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
  const available = new Map(Object.entries(documentNames));
  for (const group of state.report?.requirements || []) {
    for (const option of group.options) if (!available.has(option.type)) available.set(option.type, option.label);
  }
  async function submit(event) {
    event.preventDefault();
    state.clearError();
    if (file && await state.upload(file, type || undefined)) after();
  }
  return <Modal title="Add a document" close={close}>
    <form className="modal-form" onSubmit={submit}>
      <label className="file-picker"><UploadSimple size={28} weight="duotone" />
        <span>{state.health?.local_expert_preview ? 'Choose a PDF or image' : 'Choose a fictional PDF or image'}</span>
        <span className="muted">Up to 8 MiB</span>
        <input required type="file" accept={fileAccept} disabled={state.busy} onChange={(event) => setFile(event.target.files[0])} />
      </label>
      <label>Document type<select value={type} onChange={(event) => setType(event.target.value)}>
        <option value="">Detect from the document</option>
        {Array.from(available, ([key, name]) => <option key={key} value={key}>{name}</option>)}
      </select></label>
      {state.error && <p className="inline-error" role="alert">{state.error}</p>}
      {state.activity && <p className="upload-progress" role="status">{state.activity.label} <strong>{state.activity.documentName}</strong></p>}
      <button className="action primary" type="submit" disabled={!!state.busy || !file}>{state.busy ? 'Reading document…' : 'Read document'} <ArrowRight size={19} /></button>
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
  non_ecr_basis: ['education', 'another basis'], applicant_name_change: ['yes', 'no'], relative_name_change: ['yes', 'no'],
  rpo_address_jurisdiction: ['inside', 'outside'],
  expiry_over_three_years: ['yes', 'no'],
  citizenship_basis: ['birth', 'registration', 'naturalisation', 'other'],
  minor_situation: ['ordinary', 'divorced parents', 'separated parents', 'one parent deceased', 'single parent',
    'born out of wedlock', 'adopted', 'surrogacy', 'legal guardian', 'child of government employee',
    'parents resident abroad', 'staying away from parents', 'naga origin', 'jammu and kashmir origin', 'other', 'unsure'],
  minor_parental_consent: ['both parents consent', 'one parent did not consent', 'consent not possible', 'unsure'],
  minor_parent_passport_status: ['one or both valid with spouse name endorsed', 'neither parent has a valid passport', 'unsure'],
  minor_validity: ['short validity', 'full validity', 'unsure'],
  passport_number_readable: ['yes', 'no', 'unsure'], passport_name_legible: ['yes', 'no', 'unsure'],
  passport_photo_intact: ['yes', 'no', 'unsure'], passport_damaged_beyond_recognition: ['yes', 'no', 'unsure'],
  old_passport_copy_available: ['yes', 'no', 'unsure'],
};

const choiceNames = {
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

function RequirementGroups({ groups, upload, compact = false }) {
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
          : <button className="text-button" type="button" onClick={() => upload(option.type)} aria-label={`Add ${option.label}`}><Plus size={16} /> Add</button>}
      </div>
    </li>)}</ul>
    <Sources items={group.sources} />
  </details>);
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

function WorkflowGuide({ state, guide, upload, review, skip, showChecklist, ask, chat = false }) {
  const { kind, title, description, issue, document, group, reviewKey, questions } = guide;
  const documentAction = kind === 'start' || kind === 'intake';

  return <section className={`workflow-guide ${chat ? 'in-conversation' : ''}`} aria-label="Next step">
    <div className="guide-marker" aria-hidden="true">{chat ? <PaperPlaneTilt size={20} weight="fill" /> : <ArrowRight size={21} />}</div>
    <div className="guide-body">
      <div className="guide-copy" aria-live="polite">
        <h2>{title}</h2>
        <p>{description}</p>
      </div>
      {kind === 'questions' && <ProfileForm fields={questions} profile={state.caseData.profile}
        update={state.updateProfile} busy={state.busy} />}
      {kind === 'evidence' && <RequirementGroups groups={[group]} upload={upload} />}
      {['eligibility', 'coverage'].includes(kind) && <Sources items={kind === 'eligibility'
        ? state.report.eligibility[0].sources : state.report.official_help} />}
      <div className="guide-actions">
        {documentAction && <button disabled={state.busy} className="action primary" type="button"
          onClick={() => upload()}><Plus size={19} /> {chat ? 'Attach a document' : 'Add application or receipt'}</button>}
        {kind === 'start' && <button className="text-button" type="button" disabled={state.busy} onClick={() => state.create()}>Enter case details instead</button>}
        {kind === 'difference' && <button className="action primary" type="button" onClick={() => review(issue)}>Compare the two values <ArrowRight size={17} /></button>}
        {kind === 'document' && <button className="action primary" type="button" onClick={() => review(null, document)}>Review the reading <ArrowRight size={17} /></button>}
        {reviewKey && <button className="text-button" type="button" onClick={() => skip(reviewKey)}>
          {kind === 'intake' ? 'Enter case details instead' : 'Keep it for review and continue'}
        </button>}
        {kind === 'originals' && !chat && <button className="text-button" type="button" onClick={showChecklist}>Review the checklist <ArrowRight size={17} /></button>}
        {chat && kind === 'originals' && <button className="text-button" type="button" disabled={state.busy}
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

function ChatChecklist({ state, upload }) {
  const { report, caseData } = state;
  if (!caseData || !report) return <p className="muted">Add your application or enter case details to see your checklist.</p>;
  return <>
    <CaseOverview caseData={caseData} report={report} />
    {report.questions.length > 0 && <details className="profile-details">
      <summary>See all case questions</summary>
      <ProfileForm fields={report.questions} profile={caseData.profile} update={state.updateProfile} busy={state.busy} />
    </details>}
    {report.requirements.length > 0 && <RequirementGroups groups={report.requirements} upload={upload} compact />}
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

function WelcomeScene({ state, upload, demo, chat = false }) {
  const Heading = chat ? 'h2' : 'h1';
  const titleId = chat ? 'chat-welcome-title' : 'guided-welcome-title';
  return <section className={`welcome-scene ${chat ? 'chat-welcome' : 'guided-welcome'}`} aria-labelledby={titleId}>
    <div className="welcome-copy">
      <p className="welcome-eyebrow">Before your appointment</p>
      <Heading id={titleId}>Get ready for your passport appointment.</Heading>
      <p>Add your application or appointment receipt to see what to bring and which details to check.</p>
      <div className="welcome-actions">
        <button className="action primary" type="button" onClick={() => upload()} disabled={!!state.busy}>
          <UploadSimple size={21} /> Add application or receipt
        </button>
        <button className="text-button" type="button" disabled={!!state.busy} onClick={() => state.create()}>
          Enter case details instead
        </button>
      </div>
      <button className="text-button try-demo" type="button" disabled={!!state.busy} onClick={demo}>
        Try a fictional case <ArrowRight size={16} />
      </button>
      <p className="local-note"><ShieldCheck size={19} /> {state.health?.local_expert_preview
        ? 'Files are processed on this device.' : 'Use fictional documents in this preview.'}</p>
    </div>
    <PassportGlobe replay />
  </section>;
}

function App() {
  const state = useCase();
  const [view, setView] = useState(() => new URLSearchParams(window.location.search).get('view') === 'chat' ? 'chat' : 'guided');
  const [tab, setTab] = useState('Checklist');
  const [modal, setModal] = useState(null);
  const [focusIndex, setFocusIndex] = useState(0);
  const [reviewed, setReviewed] = useState({ caseId: null, keys: new Set() });
  const activeId = state.caseData?.id;
  const guide = nextAction(state.caseData, state.report, reviewed.caseId === activeId ? reviewed.keys : new Set(),
    (field) => fieldNames[field] || titleOf(field));

  function switchTab(next) {
    setTab(next);
    window.scrollTo(0, 0);
  }
  function switchView(next) {
    const url = new URL(window.location.href);
    if (next === 'chat') url.searchParams.set('view', 'chat');
    else url.searchParams.delete('view');
    window.history.replaceState(null, '', url);
    setView(next);
    setModal(null);
    window.scrollTo(0, 0);
  }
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
  const renderGuide = (attach, ask) => <WorkflowGuide state={state} guide={guide} upload={attach}
    review={review} skip={skip} showChecklist={() => switchTab('Checklist')} ask={ask} chat={view === 'chat'} />;

  async function demo() {
    if (await state.startDemo()) switchTab('Checklist');
  }

  return <div className={`app-shell mode-${view}`}>
    <a className="skip-link" href="#content">Skip to content</a>
    <header className="topbar">
      <button className="wordmark" onClick={() => switchTab('Checklist')} aria-label="PatraPilot home"><PaperPlaneTilt size={29} weight="fill" aria-hidden="true" /> PatraPilot</button>
      <nav className="view-switch" aria-label="Choose a version">
        <button aria-pressed={view === 'guided'} disabled={state.busy} onClick={() => switchView('guided')}><ClipboardText size={18} /> Guided workspace</button>
        <button aria-pressed={view === 'chat'} disabled={state.busy} onClick={() => switchView('chat')}><ChatCircleText size={18} /> Chat first</button>
      </nav>
    </header>
    <main id="content" aria-busy={!!state.busy}>
      {state.error && !modal && <div className="global-error" role="alert"><span>{state.error}</span><button className="icon-button" aria-label="Dismiss message" onClick={state.clearError}><X size={19} /></button></div>}
      {state.notice && !state.error && !modal && view === 'guided' && <div className="global-notice" role="status" aria-atomic="true"><span>{state.notice}</span><button className="icon-button" aria-label="Dismiss message" onClick={state.clearNotice}><X size={19} /></button></div>}
      {state.restoring ? <p className="restore-case" role="status">Opening your case…</p> : view === 'chat' ? <CaseChat state={state} documentNames={documentNames}
        nameOf={(type) => documentNames[type] || titleOf(type)} review={(document) => review(null, document)}
        renderSources={(items) => <Sources items={items} />} renderGuide={renderGuide}
        renderChecklist={(attach) => <ChatChecklist state={state} upload={attach} />}
        welcome={<WelcomeScene state={state} upload={upload} demo={demo} chat />} />
      : !activeId ? <WelcomeScene state={state} upload={upload} demo={demo} /> : <>
        <header className="guided-heading">
          <div><h1>Prepare for your appointment</h1><CaseOverview caseData={state.caseData} report={state.report} /></div>
          <button className="action secondary" type="button" onClick={upload} disabled={state.busy}><Plus size={18} /> Add document</button>
        </header>
        {tab !== 'Checklist' && renderGuide(upload)}
        <nav className="case-tabs" aria-label="Case tools">
          {sections.map((section) => <button type="button" key={section} aria-current={tab === section ? 'page' : undefined}
            onClick={() => switchTab(section)}>{section === 'Consultation' ? 'Ask a question' : section}</button>)}
          {tab === 'Checklist' && <button type="button" className="print-checklist" onClick={() => window.print()}><Printer size={18} /> Print</button>}
        </nav>
        {tab === 'Documents' ? <>
        <Comparison caseData={state.caseData} report={state.report} focusIndex={focusIndex} setFocusIndex={setFocusIndex} upload={upload}
          choose={review} checklist={() => switchTab('Checklist')} />
        <DocumentList state={state} upload={upload} edit={(document) => review(null, document)} />
        </> : tab === 'Checklist' ? <Checklist state={state} upload={upload} guide={renderGuide(upload)} /> : <Consultation state={state} />}
      </>}
    </main>
    <footer className="footer"><p>Independent passport preparation. Passport authorities decide document acceptance and issuance.</p>
      {activeId && <button className="action inline" disabled={state.busy} onClick={async () => {
        if (window.confirm('Delete this case, extracted details, and conversation?') && await state.deleteCase()) switchTab('Documents');
      }}>Delete case</button>}
    </footer>
    {modal?.kind === 'upload' && <UploadDialog state={state} close={close} initialType={modal.type} after={() => { setModal(null); switchTab('Checklist'); }} />}
    {modal?.kind === 'review' && <ReviewDialog state={state} issue={modal.issue} document={modal.document} close={close} openChecklist={() => { close(); switchTab('Checklist'); }} />}
  </div>;
}

createRoot(document.getElementById('root')).render(<App />);
