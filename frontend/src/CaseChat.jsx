import { useEffect, useRef, useState } from 'react';
import { gsap } from 'gsap';
import { ArrowCounterClockwise, ArrowUp, CheckCircle, ClipboardText, FileText, Paperclip, Trash, X } from '@phosphor-icons/react';
import { QuestionPresets } from './chatQuestions';
import { ExperienceRating } from './ExperienceRating';
import { uploadProgressDetail } from './uploadProgress';

export const fileAccept = '.pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg';

function healthCheckSucceeded(health) {
  return health?.status === 'ok';
}

function positiveRetentionDays(health) {
  const days = health?.case_retention_days;
  return typeof days === 'number' && Number.isFinite(days) && days > 0 ? days : null;
}

export function CaseChat({ state, documentNames, nameOf, review, renderSources, renderGuide,
  renderChecklist, welcome, checklistRequest = 0 }) {
  const [message, setMessage] = useState('');
  const [generalThread, setGeneralThread] = useState([]);
  const [attachments, setAttachments] = useState([]);
  const [sending, setSending] = useState(false);
  const [checklistOpen, setChecklistOpen] = useState(() => window.matchMedia('(min-width: 761px)').matches);
  const [dropActive, setDropActive] = useState(false);
  const [uploadBlocked, setUploadBlocked] = useState(false);
  const [uploadConsent, setUploadConsent] = useState(false);
  const [progressStage, setProgressStage] = useState(0);
  const [routeArrival, setRouteArrival] = useState(0);
  const fileInput = useRef(null);
  const transcript = useRef(null);
  const nextAttachment = useRef(0);
  const uploadType = useRef('');
  const caseData = state.caseData;
  const healthConfirmed = healthCheckSucceeded(state.health);
  const readOnlyGeneralChat = state.health?.public_preview_read_only === true;
  const statelessPreview = healthConfirmed && readOnlyGeneralChat;
  const uploadsDisabled = !healthConfirmed || readOnlyGeneralChat || state.health?.synthetic_only_uploads !== false;
  const retentionDays = positiveRetentionDays(state.health);
  const readOnlyDemo = readOnlyGeneralChat && caseData?.is_demo === true;
  const generalChatOnly = readOnlyGeneralChat && (!caseData || caseData.is_demo);
  const uploadUnavailableMessage = healthConfirmed
    ? 'This preview cannot receive files. Try the fictional case or ask a general question; keep identity numbers out of chat.'
    : 'Upload and storage safeguards are not confirmed yet. Reload before adding a document; do not send identity documents.';
  const storageDisclosure = statelessPreview
    ? 'The fixed fictional sample is rebuilt for each request. PatraPilot does not save its case or chat, and file uploads are off.'
    : !healthConfirmed
      ? 'Storage and retention details are unavailable until the health check succeeds. File uploads are paused; do not send identity documents.'
      : retentionDays
        ? `Extracted fields and chat are encrypted in this preview and expire after ${retentionDays} days without activity. You can delete the live case sooner; hosting logs or backups may have separate retention. This build does not send real-case documents to hosted model providers. For a remote service, verify its hosting and privacy notice before sending identity documents.`
        : 'Extracted fields and chat are encrypted while stored. You can delete the live case sooner; hosting logs or backups may have separate retention. This build does not send real-case documents to hosted model providers. For a remote service, verify its hosting and privacy notice before sending identity documents.';
  const latestMessage = caseData?.messages?.at(-1);
  const activityKey = state.activity
    ? `${state.activity.label}:${state.activity.documentName || ''}` : '';
  const transcriptItems = [
    ...(caseData?.documents || []).map((doc) => ({ doc, time: doc.added_at || '', key: doc.id })),
    ...(caseData?.messages || []).map((turn, index) => ({ turn, time: turn.added_at || '', key: `turn-${index}` })),
  ].sort((a, b) => a.time.localeCompare(b.time));
  const hasTranscript = transcriptItems.length > 0 || generalThread.length > 0;
  const latestGeneralAssistant = generalThread.at(-1)?.role === 'assistant' ? generalThread.at(-1) : null;

  useEffect(() => {
    const container = transcript.current;
    if (!container || (!transcriptItems.length && !generalThread.length && !state.activity)) return;
    const anchor = state.activity ? container.querySelector('.chat-progress') :
      Array.from(container.querySelectorAll('.chat-message-user')).at(-1) ||
      Array.from(container.querySelectorAll('.chat-message-assistant')).at(-1);
    if (anchor) {
      container.scrollTop += anchor.getBoundingClientRect().top - container.getBoundingClientRect().top - 12;
    } else {
      container.scrollTop = container.scrollHeight;
    }
  }, [caseData?.id, transcriptItems.length, generalThread.length, state.activity?.label]);

  useEffect(() => {
    if (caseData?.id) setGeneralThread([]);
  }, [caseData?.id]);

  useEffect(() => {
    const wide = window.matchMedia('(min-width: 761px)');
    const update = (event) => setChecklistOpen(event.matches);
    wide.addEventListener('change', update);
    return () => wide.removeEventListener('change', update);
  }, []);

  useEffect(() => {
    setProgressStage(0);
    if (!activityKey) return undefined;
    const stillReading = window.setTimeout(() => setProgressStage(1), 8_000);
    const takingLonger = window.setTimeout(() => setProgressStage(2), 20_000);
    return () => {
      window.clearTimeout(stillReading);
      window.clearTimeout(takingLonger);
    };
  }, [activityKey]);

  useEffect(() => {
    if (!routeArrival || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return undefined;
    const pane = transcript.current?.closest('.conversation-pane');
    if (!pane) return undefined;
    const context = gsap.context(() => {
      const path = pane.querySelector('.arrival-path');
      const copy = pane.querySelector('.welcome-copy');
      const routeArt = pane.querySelector('.route-art');
      const journey = pane.querySelector('.welcome-journey');
      const arrivalMessage = pane.querySelector('.arrival-message');
      const composer = pane.querySelector('.chat-composer .composer-box');
      const timeline = gsap.timeline({ defaults: { ease: 'power2.out' } });
      if (path) {
        const length = path.getTotalLength();
        gsap.set(path, { attr: { 'stroke-dasharray': length, 'stroke-dashoffset': length } });
        timeline.to(path, { attr: { 'stroke-dashoffset': 0 }, duration: .94, ease: 'sine.inOut' }, 0);
      }
      if (copy) timeline.to(copy, { autoAlpha: 0, y: -12, duration: .32 }, 0);
      if (routeArt) timeline.to(routeArt, { scale: .86, autoAlpha: .4, transformOrigin: '74% 48%', duration: .62 }, .08);
      if (journey) timeline.to(journey, { autoAlpha: 0, y: 8, duration: .28 }, .12);
      if (arrivalMessage) timeline.fromTo(arrivalMessage,
        { autoAlpha: 0, y: 16, scale: .97 },
        { autoAlpha: 1, y: 0, scale: 1, duration: .46, clearProps: 'transform' }, .42);
      if (composer) timeline.fromTo(composer,
        { boxShadow: '0 0 0 0 rgba(241, 199, 123, 0)' },
        { boxShadow: '0 0 0 6px rgba(241, 199, 123, .24)', duration: .24, yoyo: true, repeat: 1, clearProps: 'boxShadow' }, .72);
    }, pane);
    return () => context.revert();
  }, [routeArrival]);

  useEffect(() => {
    if (checklistRequest > 0) {
      setChecklistOpen(true);
      const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      window.requestAnimationFrame(() => document.querySelector('.chat-rail')?.scrollIntoView({
        behavior: reduceMotion ? 'auto' : 'smooth', block: 'nearest',
      }));
    }
  }, [checklistRequest]);

  function attach(type = '') {
    if (uploadsDisabled) {
      setUploadBlocked(true);
      return;
    }
    uploadType.current = type;
    fileInput.current?.click();
  }

  function appendFiles(files, type = '') {
    if (uploadsDisabled) {
      setUploadBlocked(true);
      return;
    }
    const added = Array.from(files || [], (file) => ({
      id: nextAttachment.current++, file, type, status: 'queued', error: '',
    }));
    if (added.length) {
      setUploadConsent(false);
      setAttachments((previous) => [...previous, ...added]);
    }
  }

  function selectFiles(event) {
    appendFiles(event.target.files, uploadType.current);
    event.target.value = '';
  }

  async function uploadOne(item) {
    setAttachments((previous) => previous.map((candidate) => candidate.id === item.id
      ? { ...candidate, status: 'uploading', error: '' } : candidate));
    state.clearError();
    const result = await state.upload(item.file, item.type || undefined, uploadConsent);
    if (result) {
      setAttachments((previous) => previous.filter((candidate) => candidate.id !== item.id));
      return true;
    }
    setAttachments((previous) => previous.map((candidate) => candidate.id === item.id
      ? { ...candidate, status: 'failed', error: 'This file was not added. Check the message above, then retry or remove it.' }
      : candidate));
    return false;
  }

  async function askPreview(question) {
    const content = question.trim();
    setGeneralThread((previous) => [...previous, { role: 'user', content }]);
    const answer = await state.askGeneral(content);
    if (!answer?.answer) return false;
    setGeneralThread((previous) => [...previous, {
      role: 'assistant', content: answer.answer, sources: answer.sources || [],
    }]);
    return true;
  }

  async function send(event) {
    event.preventDefault();
    const content = message.trim();
    if (state.busy || sending || (!content && !attachments.length)) return;
    if (attachments.length && !uploadConsent) return;
    setSending(true);
    let anyFailed = false;
    try {
      for (const item of attachments) {
        if (!await uploadOne(item)) anyFailed = true;
      }
      if (content) {
        if (generalChatOnly) {
          if (await askPreview(content)) setMessage('');
        } else {
          if (!state.caseData && !await state.create()) return;
          if (await state.ask(content)) setMessage('');
        }
      } else if (anyFailed) {
        state.clearNotice();
      }
    } finally {
      setSending(false);
    }
  }

  async function ask(question) {
    if (state.busy || sending) return;
    if (generalChatOnly) return askPreview(question);
    if (!caseData && !await state.create()) return;
    return state.ask(question);
  }

  function onPaste(event) {
    const files = Array.from(event.clipboardData?.files || []);
    if (!files.length) return;
    event.preventDefault();
    if (uploadsDisabled) {
      setUploadBlocked(true);
      return;
    }
    appendFiles(files);
  }

  function onDrop(event) {
    event.preventDefault();
    setDropActive(false);
    appendFiles(event.dataTransfer?.files);
  }

  return <div className={`chat-workflow${caseData ? '' : ' is-empty'}${dropActive ? ' is-drop-active' : ''}`} onDragOver={(event) => {
    event.preventDefault();
    setDropActive(true);
  }} onDragLeave={(event) => {
    if (!event.currentTarget.contains(event.relatedTarget)) setDropActive(false);
  }} onDrop={onDrop}>
    {caseData && <aside className="chat-rail">
      <details open={checklistOpen} onToggle={(event) => setChecklistOpen(event.currentTarget.open)}>
        <summary><ClipboardText size={20} /> Your case file</summary>
        {renderChecklist(attach)}
      </details>
    </aside>}
    <section className={`conversation-pane${caseData ? '' : ' is-empty'}`}
      aria-label={caseData ? undefined : 'Passport preparation conversation'}
      aria-labelledby={caseData ? 'chat-title' : undefined}>
      {caseData && <header className="conversation-header">
        <div><p className="conversation-kicker">PASSPORT PREPARATION</p><h1 id="chat-title">Your case, in conversation</h1></div>
        {caseData.is_demo && <span className="case-caption">{readOnlyDemo ? 'Fictional · read-only' : 'Fictional case'}</span>}
      </header>}
      {(state.error || state.notice) && <div className="conversation-feedback">
        {state.error && <div className="chat-feedback chat-feedback-error" role="alert">
          <span>{state.error}</span><button type="button" className="icon-button" aria-label="Dismiss error" onClick={state.clearError}><X size={16} /></button>
        </div>}
        {state.notice && <div className="chat-feedback chat-feedback-notice" role="status">
          <span>{state.notice}</span><button type="button" className="icon-button" aria-label="Dismiss message" onClick={state.clearNotice}><X size={16} /></button>
        </div>}
      </div>}
      <div className="conversation-scroll" ref={transcript} role="log" aria-live="polite" aria-relevant="additions text">
        {!hasTranscript && !caseData && (typeof welcome === 'function'
          ? welcome(attach, () => setRouteArrival((cycle) => cycle + 1)) : welcome)}
        {!hasTranscript && !caseData && <QuestionPresets context="" label="A good place to start" variant="starter"
          onAsk={ask} disabled={!!state.busy || sending} />}
        {!hasTranscript && !caseData && <aside className="first-step-nudge" aria-label="A note about getting started">
          <span aria-hidden="true">↳</span>
          <p>{uploadsDisabled
            ? <><strong>Ask in your own words.</strong> This preview keeps uploads off; the fictional case shows how document comparison works.</>
            : <><strong>Start with what you have.</strong> Official requirements stay separate from optional safety-net notes.</>}</p>
        </aside>}
        {generalThread.map((turn, index) => <article className={`chat-message chat-message-${turn.role}`} key={`general-${index}`}>
          {turn.role === 'assistant' && <span className="assistant-mark" aria-hidden="true">P</span>}
          <div className="chat-message-content"><strong>{turn.role === 'user' ? 'You' : 'PatraPilot'}</strong>
            <p>{turn.content}</p>{renderSources(turn.sources || [])}</div>
        </article>)}
        {transcriptItems.map(({ doc, turn, key }) => {
          if (doc) {
            const objection = state.report?.case_objections?.find((item) => item.document_id === doc.id);
            return <article className="conversation-attachment" key={key}>
              <span className={`document-mark document-mark-${doc.status || 'review'}`}><FileText size={20} aria-hidden="true" /></span>
              <div><strong>{nameOf(doc.type)}</strong><small>{doc.status === 'complete' ? 'Text found · check the fields below'
                : doc.status === 'partial' ? 'Some fields found · review before relying on them'
                  : doc.status === 'unreadable' ? 'Could not read · try a clearer scan or enter details in chat'
                    : 'Added · review the extracted details'}</small>
                {doc.type === 'objection_notice' && <span className="objection-code-hint">
                  {objection?.code ? <>Code read as <strong>{objection.code}</strong> · check it against the original</>
                    : 'No clear code read · check the original notice'}
                  <button type="button" className="text-button" disabled={!!state.busy || sending}
                    onClick={() => ask(objection?.code
                      ? `What does ${objection.code} say, and what should I check next?`
                      : 'What should I do if the code on my objection notice is unreadable?')}>
                    {objection?.code ? 'Explain this code' : 'Ask about this notice'}
                  </button>
                </span>}
              </div>
              {!readOnlyDemo && <button type="button" className="text-button" onClick={() => review(doc)}>Review</button>}
              {readOnlyDemo && <small>Read-only sample</small>}
              {!readOnlyDemo && <button type="button" className="icon-button" title="Remove document" aria-label={`Remove ${nameOf(doc.type)}`}
                disabled={state.busy || sending} onClick={() => {
                  if (window.confirm('Remove this document and clear messages that may quote it?')) state.removeDocument(doc.id);
                }}><Trash size={17} /></button>}
            </article>;
          }
          return <article className={`chat-message chat-message-${turn.role}`} key={key}>
            {turn.role === 'assistant' && <span className="assistant-mark" aria-hidden="true">P</span>}
            <div className="chat-message-content"><strong>{turn.role === 'user' ? 'You' : 'PatraPilot'}</strong>
              <p>{turn.content}</p>{renderSources(turn.sources)}</div>
          </article>;
        })}
        {latestMessage?.role === 'assistant' && <ExperienceRating caseData={caseData} state={state} />}
        {(latestMessage?.role === 'assistant' || latestGeneralAssistant) && <QuestionPresets
          context={latestMessage?.content || latestGeneralAssistant?.content} label="A useful next question" onAsk={ask} disabled={!!state.busy || sending} />}
        {renderGuide(attach, ask, readOnlyDemo || generalChatOnly)}
        {state.activity && <p className="chat-progress" role="status">
          <span className="progress-mark" aria-hidden="true" />{state.activity.label === 'Reading' ? 'Reading and checking' : state.activity.label}
          {state.activity.documentName && <> <strong>{state.activity.documentName}</strong></>}
          <span className="progress-detail">{uploadProgressDetail(state.activity, progressStage)}</span>
        </p>}
      </div>
      <form className="chat-composer" onSubmit={send}>
        <input type="file" multiple ref={fileInput} hidden accept={fileAccept} disabled={uploadsDisabled} onChange={selectFiles} />
        {uploadBlocked && <div className="chat-feedback chat-feedback-notice" role="status">
          <span>{uploadUnavailableMessage}</span>
          <button type="button" className="icon-button" aria-label="Dismiss upload notice" onClick={() => setUploadBlocked(false)}><X size={16} /></button>
        </div>}
        {attachments.length > 0 && <ul className="pending-files" aria-label="Files ready to add">
          {attachments.map(({ id, file, type, status, error }) => <li className={`pending-file is-${status}`} key={id}>
            <FileText size={18} aria-hidden="true" />
            <span className="pending-file-copy"><strong>{file.name}</strong><small>{status === 'uploading' ? 'Reading…'
              : status === 'failed' ? error : `${Math.max(1, Math.ceil(file.size / 1024))} KB · ready to add`}</small></span>
            <select aria-label={`Document type for ${file.name}`} value={type} disabled={sending}
              onChange={(event) => setAttachments((previous) => previous.map((item) =>
                item.id === id ? { ...item, type: event.target.value } : item))}>
              <option value="">Detect type</option>
              {Object.entries(documentNames).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            {status === 'failed' && <button type="button" className="retry-file" disabled={sending || !!state.busy}
              onClick={() => uploadOne({ id, file, type })}><ArrowCounterClockwise size={15} /> Retry</button>}
            {status === 'uploading' && <span className="file-status"><span className="progress-mark" />Reading</span>}
            {status === 'failed' && <span className="file-status file-status-failed">Not added</span>}
            {status === 'queued' && <span className="file-status"><CheckCircle size={15} /> Ready</span>}
            <button type="button" className="icon-button" aria-label={`Remove ${file.name}`} disabled={sending}
              onClick={() => {
                setAttachments((previous) => previous.filter((item) => item.id !== id));
                setUploadConsent(false);
              }}><X size={16} /></button>
          </li>)}
        </ul>}
        {attachments.length > 0 && <fieldset className="upload-consent">
          <legend>Before sending these files</legend>
          <p>PatraPilot at <strong>{window.location.host}</strong> receives them for extraction. Original file bytes are not saved in the case record.</p>
          <label><input type="checkbox" checked={uploadConsent} onChange={(event) => setUploadConsent(event.target.checked)} />
            <span>I have read this notice and want this service to process the selected files for extraction.</span></label>
          <details><summary>What is stored?</summary><p>{storageDisclosure}</p></details>
        </fieldset>}
        <div className={`composer-box${dropActive ? ' is-drop-active' : ''}`}>
          <div className="composer-controls">
            {uploadsDisabled
              ? <span className="files-off" role="status"><Paperclip size={18} aria-hidden="true" />
                {state.health ? 'Files off' : 'Checking files'}</span>
              : <button type="button" className="icon-button attach-button" aria-label="Add a PDF, PNG or JPEG document" disabled={state.busy || sending}
                onClick={() => attach()}><Paperclip size={19} aria-hidden="true" /><span className="attach-label">Add files</span></button>}
            <textarea aria-label="Message PatraPilot" placeholder={generalChatOnly
              ? 'Ask a general question about Indian passports…' : 'Ask about a document or your next step…'} rows="2"
              maxLength={3000} value={message} onChange={(event) => setMessage(event.target.value)} onPaste={onPaste}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }} />
            <button type="submit" aria-label="Send message or add files" className="action primary send-button"
              disabled={state.busy || sending || (!message.trim() && !attachments.length) || (attachments.length > 0 && !uploadConsent)}><ArrowUp size={21} /></button>
          </div>
          <p className="composer-hint"><span>{readOnlyGeneralChat
            ? caseData?.is_demo
              ? 'Fictional sample · read-only · ask a general question; do not include identity numbers.'
              : 'Public preview · ask generally or open the fictional sample; do not include identity numbers.'
            : uploadsDisabled
              ? state.health ? 'Files are off here; continue with a text question.'
                : 'Checking upload safeguards · files remain unavailable until confirmed.'
            : 'PDF, PNG or JPEG · up to 8 MB each'}</span><span>{uploadsDisabled
              ? 'Enter to send'
              : 'Use Add files, drop here or paste an image · Enter to send'}</span></p>
        </div>
      </form>
    </section>
  </div>;
}
