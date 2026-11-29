import { useEffect, useRef, useState } from 'react';
import { ArrowUp, ClipboardText, FileText, Paperclip, Trash, X } from '@phosphor-icons/react';
import { QuestionPresets } from './chatQuestions';
import { ExperienceRating } from './ExperienceRating';

export const fileAccept = '.pdf,.png,.jpg,.jpeg,.tiff,.webp,.bmp,application/pdf,image/*';

export function CaseChat({ state, documentNames, nameOf, review, renderSources, renderGuide, renderChecklist, welcome }) {
  const [message, setMessage] = useState('');
  const [attachments, setAttachments] = useState([]);
  const [sending, setSending] = useState(false);
  const [checklistOpen, setChecklistOpen] = useState(() => window.matchMedia('(min-width: 761px)').matches);
  const fileInput = useRef(null);
  const transcript = useRef(null);
  const nextAttachment = useRef(0);
  const uploadType = useRef('');
  const caseData = state.caseData;
  const latestMessage = caseData?.messages?.at(-1);
  const transcriptItems = [
    ...(caseData?.documents || []).map((doc) => ({ doc, time: doc.added_at || '', key: doc.id })),
    ...(caseData?.messages || []).map((turn, index) => ({ turn, time: turn.added_at || '', key: `turn-${index}` })),
  ].sort((a, b) => a.time.localeCompare(b.time));

  useEffect(() => {
    const container = transcript.current;
    if (!container || (!transcriptItems.length && !state.activity)) return;
    const anchor = state.activity ? container.querySelector('.chat-progress') :
      Array.from(container.querySelectorAll('.chat-message-assistant')).at(-1);
    if (anchor) {
      container.scrollTop += anchor.getBoundingClientRect().top - container.getBoundingClientRect().top - 12;
    } else {
      container.scrollTop = container.scrollHeight;
    }
  }, [caseData?.id, transcriptItems.length, state.activity?.label]);

  useEffect(() => {
    const wide = window.matchMedia('(min-width: 761px)');
    const update = (event) => setChecklistOpen(event.matches);
    wide.addEventListener('change', update);
    return () => wide.removeEventListener('change', update);
  }, []);

  function attach(type = '') {
    uploadType.current = type;
    fileInput.current?.click();
  }

  function selectFiles(event) {
    const added = Array.from(event.target.files, (file) => ({
      id: nextAttachment.current++, file, type: uploadType.current,
    }));
    setAttachments((previous) => [...previous, ...added]);
    event.target.value = '';
  }

  async function send(event) {
    event.preventDefault();
    const content = message.trim();
    if (state.busy || sending || (!content && !attachments.length)) return;
    setSending(true);
    try {
      for (const item of attachments) {
        if (!await state.upload(item.file, item.type || undefined)) return;
        setAttachments((previous) => previous.filter(({ id }) => id !== item.id));
      }
      if (content) {
        if (!caseData && !attachments.length && !await state.create()) return;
        if (await state.ask(content)) setMessage('');
      }
    } finally {
      setSending(false);
    }
  }

  async function ask(question) {
    if (state.busy || sending) return;
    if (!caseData && !await state.create()) return;
    await state.ask(question);
  }

  return <div className="chat-workflow">
    <aside className="chat-rail">
      <details open={checklistOpen} onToggle={(event) => setChecklistOpen(event.currentTarget.open)}>
        <summary><ClipboardText size={21} /> Case checklist</summary>
        {renderChecklist(attach)}
      </details>
    </aside>
    <section className="conversation-pane" aria-labelledby="chat-title">
      <header className="conversation-header">
        <h1 id="chat-title">Passport chat</h1>
        {caseData?.is_demo && <span className="case-caption">Fictional case</span>}
      </header>
      <div className="conversation-scroll" ref={transcript}>
        {!transcriptItems.length && !caseData && welcome}
        {transcriptItems.map(({ doc, turn, key }) => doc ? (
          <article className="conversation-attachment" key={key}>
            <FileText size={25} aria-hidden="true" />
            <div><strong>{nameOf(doc.type)}</strong><small>{doc.type === 'other' ? 'Choose the document type'
              : doc.status === 'complete' ? 'Fields read' : 'Check the fields I found'}</small></div>
            <button type="button" className="text-button" onClick={() => review(doc)}>Review reading</button>
            <button type="button" className="icon-button" title="Remove document" aria-label={`Remove ${nameOf(doc.type)}`}
              disabled={state.busy || sending} onClick={() => {
                if (window.confirm('Remove this document and clear this case’s conversation?')) state.removeDocument(doc.id);
              }}><Trash size={17} /></button>
          </article>
        ) : <article className={`chat-message chat-message-${turn.role}`} key={key}>
          <strong>{turn.role === 'user' ? 'You' : 'PatraPilot'}</strong>
          <p>{turn.content}</p>
          {renderSources(turn.sources)}
        </article>)}
        {latestMessage?.role === 'assistant' && <ExperienceRating caseData={caseData} state={state} />}
        {latestMessage?.role === 'assistant' && <QuestionPresets
          context={latestMessage?.content}
          label="Related questions" onAsk={ask} disabled={!!state.busy || sending} />}
        {renderGuide(attach, ask)}
        {state.activity && <p className="chat-progress" role="status">
          {state.activity.label} <strong>{state.activity.documentName}</strong>
        </p>}
      </div>
      <form className="chat-composer" onSubmit={send}>
        <input type="file" multiple ref={fileInput} hidden accept={fileAccept} onChange={selectFiles} />
        {!caseData?.messages?.length && <QuestionPresets context="" label="Try asking" variant="starter"
          onAsk={ask} disabled={!!state.busy || sending} />}
        {attachments.length > 0 && <ul className="pending-files" aria-label="Files to send">
          {attachments.map(({ id, file, type }) => <li key={id}>
            <FileText size={18} aria-hidden="true" />
            <span>{file.name}</span>
            <select aria-label={`Document type for ${file.name}`} value={type} disabled={sending}
              onChange={(event) => setAttachments((previous) => previous.map((item) =>
                item.id === id ? { ...item, type: event.target.value } : item))}>
              <option value="">Detect type</option>
              {Object.entries(documentNames).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            <button type="button" className="icon-button" aria-label={`Remove ${file.name}`} disabled={sending}
              onClick={() => setAttachments((previous) => previous.filter((item) => item.id !== id))}><X size={16} /></button>
          </li>)}
        </ul>}
        <div className="composer-controls">
          <button type="button" className="icon-button" aria-label="Attach documents" disabled={state.busy || sending}
            onClick={() => attach()}><Paperclip size={23} /></button>
          <textarea aria-label="Message PatraPilot" placeholder="Ask a question or attach a document…" rows="2"
            maxLength={3000} value={message} onChange={(event) => setMessage(event.target.value)} />
          <button type="submit" aria-label="Send" className="action primary"
            disabled={state.busy || sending || (!message.trim() && !attachments.length)}><ArrowUp size={22} /></button>
        </div>
      </form>
    </section>
  </div>;
}
