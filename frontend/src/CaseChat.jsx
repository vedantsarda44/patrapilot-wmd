import { useEffect, useRef, useState } from 'react';
import { ArrowCounterClockwise, ArrowUp, CheckCircle, ClipboardText, FileText, Paperclip, Trash, X } from '@phosphor-icons/react';
import { QuestionPresets } from './chatQuestions';
import { ExperienceRating } from './ExperienceRating';
import { uploadProgressDetail } from './uploadProgress';
import { previewUploadFailureMessage } from './caseWorkflow.js';
import { chatModeIsConfirmed, getChatMode, hasEncryptedCaseStore, isReadOnlyPreview, isStatelessPreview, supportsReadOnlyDemoChat } from './previewMode.js';

export const fileAccept = '.pdf,.png,.jpg,.jpeg,application/pdf,image/png,image/jpeg';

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
  const [submissionError, setSubmissionError] = useState('');
  const [progressStage, setProgressStage] = useState(0);
  const fileInput = useRef(null);
  const transcript = useRef(null);
  const nextAttachment = useRef(0);
  const nextTurn = useRef(0);
  const uploadType = useRef('');
  const caseData = state.caseData;
  const modeConfirmed = chatModeIsConfirmed(state.health);
  const developmentCheckout = import.meta.env.DEV;
  const readOnlyPreview = isReadOnlyPreview(state.health);
  const statelessPreview = isStatelessPreview(state.health);
  const encryptedCaseStore = hasEncryptedCaseStore(state.health);
  const chatMode = getChatMode(state.health, caseData);
  const uploadsDisabled = developmentCheckout || !modeConfirmed || readOnlyPreview || state.health?.synthetic_only_uploads !== false;
  const fictionalOnlyMode = developmentCheckout || readOnlyPreview || state.health?.synthetic_only_uploads !== false;
  const retentionDays = positiveRetentionDays(state.health);
  const readOnlyDemo = readOnlyPreview && caseData?.is_demo === true;
  const caseAwareReadOnlyDemo = readOnlyDemo && supportsReadOnlyDemoChat(state.health);
  const generalChatOnly = chatMode === 'general';
  const previewUploadFailure = previewUploadFailureMessage(readOnlyPreview, attachments.some((item) => item.status === 'failed'));
  const uploadUnavailableMessage = !modeConfirmed
      ? 'Service and preview mode are not confirmed. Messages and uploads are paused; reload to check again. Do not send identity details.'
      : fictionalOnlyMode
        ? 'This mode is for fictional or public-source material only. No user file was accepted or analyzed. Open the built-in fictional sample to see document comparison; do not choose identity documents or enter identity numbers.'
      : 'This preview cannot receive files. Ask a general question or use the fictional sample; keep identity numbers out of chat.';
  const storageDisclosure = statelessPreview
    ? 'The fixed fictional sample is rebuilt for each request. PatraPilot does not save its case or chat. Each follow-up sends your question and up to six prior chat turns to this service; the thread stays in this tab until you leave, reload, or open a case. Hosting logs may have separate retention.'
    : !modeConfirmed
      ? 'Storage and preview mode are not confirmed. Messages and file uploads are paused; do not send identity details.'
      : caseAwareReadOnlyDemo && retentionDays
        ? `The fictional sample case is encrypted while stored and expires after ${retentionDays} days without activity. Each question and up to six prior chat turns are sent to this service for an answer; chat turns stay in this browser tab and are not saved with the case. Hosting logs or backups may have separate retention.`
        : caseAwareReadOnlyDemo
          ? 'The fictional sample case is encrypted while stored. Each question and up to six prior chat turns are sent to this service for an answer; chat turns stay in this browser tab and are not saved with the case. Hosting logs or backups may have separate retention.'
      : readOnlyPreview
        ? `${encryptedCaseStore ? `The fixed fictional sample is encrypted while stored${retentionDays ? ` and expires after ${retentionDays} days without activity` : ''}. ` : ''}Each general question and up to six prior chat turns are sent to this service for an answer. The thread stays in this tab and is not saved with the case; hosting logs or backups may have separate retention.`
      : encryptedCaseStore && retentionDays
        ? `Case records are encrypted while stored and expire after ${retentionDays} days without activity. Deletion removes the live database record but does not guarantee removal from unmanaged backups, logs, host copies, or browser downloads. Review the service privacy notice before sharing personal details.`
        : encryptedCaseStore
          ? 'Case records are encrypted while stored. Deletion removes the live database record but does not guarantee removal from unmanaged backups, logs, host copies, or browser downloads. Review the service privacy notice before sharing personal details.'
          : 'The service has not confirmed its case storage mode. Review its privacy notice before sharing personal details.';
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
    if (!container || (!transcriptItems.length && !generalThread.length && !state.activity && !state.busy && !sending)) return;
    const latestAssistantReply = latestMessage?.role === 'assistant' || Boolean(latestGeneralAssistant);
    const nextStep = latestAssistantReply && !state.activity && !state.busy && !sending
      ? container.querySelector('.workflow-guide') : null;
    if (nextStep) {
      const overflow = nextStep.getBoundingClientRect().bottom - container.getBoundingClientRect().bottom + 12;
      if (overflow > 0) container.scrollTop += overflow;
      return;
    }
    const anchor = state.activity || state.busy || sending
      ? container.querySelector('.chat-progress')
      : Array.from(container.querySelectorAll('.chat-message-user, .chat-message-assistant')).at(-1);
    if (anchor) {
      container.scrollTop += anchor.getBoundingClientRect().top - container.getBoundingClientRect().top - 12;
    } else {
      container.scrollTop = container.scrollHeight;
    }
  }, [caseData?.id, transcriptItems.length, generalThread.length, state.activity?.label, state.busy, sending]);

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
    if (chatMode !== 'general') return false;
    const content = question.trim();
    if (!content) return false;
    const history = generalThread.slice(-6).map(({ role, content: previous }) => ({ role, content: previous }));
    const turnId = `local-turn-${nextTurn.current++}`;
    setGeneralThread((previous) => [...previous, { id: turnId, role: 'user', content }]);
    const answer = await state.askGeneral(content, history);
    if (!answer?.answer) {
      setGeneralThread((previous) => previous.filter((turn) => turn.id !== turnId));
      setMessage(content);
      return false;
    }
    setGeneralThread((previous) => [...previous, {
      role: 'assistant', content: answer.answer, sources: answer.sources || [],
    }]);
    return true;
  }

  async function askInCase(question) {
    const content = question.trim();
    if (!content || chatMode !== 'case') return false;
    const history = caseAwareReadOnlyDemo
      ? generalThread.slice(-6).map(({ role, content: previous }) => ({ role, content: previous }))
      : undefined;
    const turnId = caseAwareReadOnlyDemo ? `local-turn-${nextTurn.current++}` : null;
    if (caseAwareReadOnlyDemo) setGeneralThread((previous) => [...previous, { id: turnId, role: 'user', content }]);
    const answer = caseAwareReadOnlyDemo
      ? await state.ask(content, history)
      : await state.ask(content);
    if (!answer?.answer) {
      if (turnId) setGeneralThread((previous) => previous.filter((turn) => turn.id !== turnId));
      setMessage(content);
      return false;
    }
    if (caseAwareReadOnlyDemo) setGeneralThread((previous) => [...previous, {
      role: 'assistant', content: answer.answer, sources: answer.sources || [],
    }]);
    return true;
  }

  async function send(event) {
    event.preventDefault();
    const content = message.trim();
    if (chatMode === 'paused') return;
    if (state.busy || sending || (!content && !attachments.length)) return;
    if (attachments.length && !uploadConsent) return;
    setSubmissionError('');
    setSending(true);
    let anyFailed = false;
    let anyUploaded = false;
    try {
      for (const item of attachments) {
        if (await uploadOne(item)) anyUploaded = true;
        else anyFailed = true;
      }
      if (anyFailed) {
        setSubmissionError(content
          ? 'Your question was not sent because one or more files were not added. Retry or remove the failed file, then send the question again.'
          : 'One or more files were not added. Retry or remove the failed file.');
        return;
      }
      if (content) {
        if (generalChatOnly) {
          if (await askPreview(content)) setMessage('');
        } else {
          // Upload creates the case inside useCase; this render snapshot can still be null.
          if (!caseData && !anyUploaded && !await state.create()) return;
          if (await askInCase(content)) setMessage('');
        }
      }
    } finally {
      setSending(false);
    }
  }

  async function ask(question) {
    if (chatMode === 'paused' || state.busy || sending) return;
    if (generalChatOnly) return askPreview(question);
    if (!caseData && !await state.create()) return;
    return askInCase(question);
  }

  function leaveSample() {
    if (state.busy || sending || typeof state.resetToWelcome !== 'function') return;
    setGeneralThread([]);
    setAttachments([]);
    setMessage('');
    setUploadConsent(false);
    state.clearError();
    state.clearNotice();
    state.resetToWelcome();
  }

  function retryServiceCheck() {
    window.location.reload();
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
        {caseData.is_demo && <div className="conversation-header-actions">
          <span className="case-caption">{readOnlyDemo ? 'Fictional · read-only' : 'Fictional case'}</span>
          {readOnlyDemo && <button type="button" className="text-button exit-sample" disabled={state.busy || sending}
            title={statelessPreview ? 'Clears this tab; the fixed sample is rebuilt for each request.' : 'Clears this tab only; it does not delete the stored sample.'}
            aria-label={statelessPreview
              ? 'Leave the fictional sample and clear this tab. The fixed sample is rebuilt for each request.'
              : 'Leave the fictional sample. This clears this tab only and does not delete the stored sample.'}
            onClick={leaveSample}>Leave sample</button>}
        </div>}
      </header>}
      {(state.error || state.notice || !modeConfirmed) && <div className="conversation-feedback">
        {!modeConfirmed && <div className="chat-feedback chat-feedback-mode" role={state.health?.status === 'unavailable' ? 'alert' : 'status'}>
          <div><strong>{state.health?.status === 'unavailable' ? 'Service check failed' : 'Confirming service mode'}</strong>
            <span>{state.health?.status === 'unavailable'
              ? 'Messages and file uploads are paused until the service confirms its privacy mode. Do not enter identity details.'
              : 'Messages, uploads, and new case creation are paused until storage and chat capabilities are confirmed.'}</span>
          </div>
          <button type="button" className="action secondary retry-service" onClick={retryServiceCheck}>
            <ArrowCounterClockwise size={16} aria-hidden="true" /> Retry service check
          </button>
        </div>}
        {state.error && <div className="chat-feedback chat-feedback-error" role="alert">
          <span>{state.error}{previewUploadFailure && ` ${previewUploadFailure}`}</span>
          <button type="button" className="icon-button" aria-label="Dismiss error" onClick={state.clearError}><X size={16} /></button>
        </div>}
        {state.notice && <div className="chat-feedback chat-feedback-notice" role="status">
          <span>{state.notice}</span><button type="button" className="icon-button" aria-label="Dismiss message" onClick={state.clearNotice}><X size={16} /></button>
        </div>}
      </div>}
      <div className="conversation-scroll" ref={transcript} role="log" aria-live="polite" aria-relevant="additions text">
        {!hasTranscript && !caseData && (typeof welcome === 'function' ? welcome(attach) : welcome)}
        {!hasTranscript && !caseData && <QuestionPresets context="" label="A good place to start" variant="starter"
          onAsk={ask} disabled={chatMode === 'paused' || !!state.busy || sending} />}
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
          context={latestMessage?.content || latestGeneralAssistant?.content} label="A useful next question" onAsk={ask} disabled={chatMode === 'paused' || !!state.busy || sending} />}
        {readOnlyPreview && !caseData && generalChatOnly && generalThread.length > 0 && <div className="preview-sample-entry">
          <span>Want to see a document comparison?</span>
          <button type="button" className="text-button" disabled={state.busy || sending}
            onClick={() => state.startDemo()}>Open the fictional sample</button>
        </div>}
        {renderGuide(attach, ask, readOnlyDemo || generalChatOnly)}
        {state.activity && <p className="chat-progress" role="status">
          <span className="progress-mark" aria-hidden="true" />{state.activity.label === 'Reading' ? 'Reading and checking' : state.activity.label}
          {state.activity.documentName && <> <strong>{state.activity.documentName}</strong></>}
          <span className="progress-detail">{uploadProgressDetail(state.activity, progressStage)}</span>
        </p>}
        {!state.activity && (state.busy || sending) && <p className="chat-progress chat-progress-answer" role="status">
          <span className="progress-mark" aria-hidden="true" />Waiting for a response from PatraPilot.
        </p>}
      </div>
      <form className="chat-composer" onSubmit={send}>
        <input type="file" multiple ref={fileInput} hidden accept={fileAccept} disabled={uploadsDisabled} onChange={selectFiles} />
        {uploadBlocked && <div className="chat-feedback chat-feedback-notice" role="status">
          <span>{uploadUnavailableMessage}</span>
          <button type="button" className="icon-button" aria-label="Dismiss upload notice" onClick={() => setUploadBlocked(false)}><X size={16} /></button>
        </div>}
        {submissionError && <div className="chat-feedback chat-feedback-error" role="alert">
          <span>{submissionError}</span>
          <button type="button" className="icon-button" aria-label="Dismiss submission message" onClick={() => setSubmissionError('')}><X size={16} /></button>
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
          <p>Your browser sends files to <strong>{window.location.host}/api</strong> for extraction. A proxy or hosting service may route them to the configured API host. Original bytes pass through API memory during extraction and are not saved to the encrypted case payload.</p>
          <label><input type="checkbox" checked={uploadConsent} onChange={(event) => setUploadConsent(event.target.checked)} />
            <span>I have read this processing notice and acknowledge the selected files will be sent for extraction.</span></label>
          <small>This acknowledgement is not a complete privacy notice or legal determination. Verify the actual service host, provider, retention and privacy terms before sending personal documents.</small>
          <details><summary>What is stored?</summary><p>{storageDisclosure}</p></details>
        </fieldset>}
        <div className={`composer-box${dropActive ? ' is-drop-active' : ''}`}>
          <div className="composer-controls">
            {uploadsDisabled
              ? <span className="files-off" role="status"><Paperclip size={18} aria-hidden="true" />
                {state.health ? 'Files off' : 'Checking files'}</span>
              : <button type="button" className="icon-button attach-button" aria-label="Add a PDF, PNG or JPEG document" disabled={state.busy || sending}
                onClick={() => attach()}><Paperclip size={19} aria-hidden="true" /><span className="attach-label">Add files</span></button>}
            <textarea aria-label="Message PatraPilot" placeholder={chatMode === 'paused'
              ? 'Messages paused until service mode is confirmed…'
              : generalChatOnly ? 'Ask a general question about Indian passports…' : 'Ask about a document or your next step…'}
              disabled={chatMode === 'paused'} rows="2"
              maxLength={3000} value={message} onChange={(event) => setMessage(event.target.value)} onPaste={onPaste}
              onKeyDown={(event) => {
                if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                  event.preventDefault();
                  event.currentTarget.form?.requestSubmit();
                }
              }} />
            <button type="submit" aria-label="Send message or add files" className="action primary send-button"
              disabled={chatMode === 'paused' || state.busy || sending || (!message.trim() && !attachments.length) || (attachments.length > 0 && !uploadConsent)}><ArrowUp size={21} /></button>
          </div>
          <p className="composer-hint"><span>{chatMode === 'paused'
            ? 'Messages are paused until service and privacy mode are confirmed.'
            : fictionalOnlyMode
            ? 'Fictional/public-source material only · uploads are disabled; do not enter identity documents or numbers.'
            : readOnlyPreview
            ? caseData?.is_demo
              ? caseAwareReadOnlyDemo ? 'Fictional sample · questions use its case context; each follow-up sends up to six prior turns. Keep identity details out.'
                : 'Fictional sample · general questions only; each follow-up sends up to six prior turns. Keep identity details out.'
              : 'Public preview · general questions or the fictional sample; up to six prior turns are sent with each follow-up. Keep identity details out.'
            : uploadsDisabled
              ? 'Files are off here; continue with a text question.'
            : 'PDF, PNG or JPEG · up to 8 MB each'}</span><span>{uploadsDisabled
              ? chatMode === 'paused' ? 'Retry service check above' : 'Enter to send'
              : 'Use Add files, drop here or paste an image · Enter to send'}</span></p>
        </div>
      </form>
    </section>
  </div>;
}
