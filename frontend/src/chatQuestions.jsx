const STARTER_QUESTIONS = [
  'What does Non-ECR status mean?',
  'What should I bring to my appointment?',
  'How do I check a mismatch in my documents?',
];

const ECR_QUESTIONS = [
  'Am I eligible for Non-ECR?',
  'Which documents prove Non-ECR eligibility?',
  'How do I change ECR status on my passport?',
];

const CASE_QUESTIONS = [
  'What should I bring to my appointment?',
  'What should I check first?',
  'What does this mismatch mean?',
];

export function questionsFor(context) {
  if (!context) return STARTER_QUESTIONS;
  return /\bnon[\s-]*ecr\b|\becr\b|emigration\s+check/i.test(context) ? ECR_QUESTIONS : CASE_QUESTIONS;
}

export function QuestionPresets({ context, onAsk, label = 'Related questions', disabled = false, variant = '' }) {
  const questions = questionsFor(context);
  return <section className={`question-presets${variant ? ` question-presets-${variant}` : ''}`} aria-label={label}>
    <p>{label}</p>
    <div>{questions.map((question) => <button type="button" key={question}
      disabled={disabled} onClick={() => onAsk(question)}>{question}</button>)}</div>
  </section>;
}
