import { questionsFor } from './chatQuestions.logic.js';

export { questionsFor };

export function QuestionPresets({ context, onAsk, label = 'Related questions', disabled = false, variant = '' }) {
  const questions = questionsFor(context);
  return <section className={`question-presets${variant ? ` question-presets-${variant}` : ''}`} aria-label={label}>
    <p>{label}</p>
    <div>{questions.map((question) => <button type="button" key={question}
      disabled={disabled} onClick={() => onAsk(question)}>{question}</button>)}</div>
  </section>;
}
