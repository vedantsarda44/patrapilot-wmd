import { useEffect, useRef, useState } from 'react';
import './experience-rating.css';

export function ExperienceRating({ caseData, state }) {
  const savedRating = caseData?.experience_rating ?? null;
  const [selectedRating, setSelectedRating] = useState(savedRating);
  const [status, setStatus] = useState(savedRating === null ? '' : 'Saved');
  const [saving, setSaving] = useState(false);
  const savingRef = useRef(false);

  useEffect(() => {
    setSelectedRating(savedRating);
    setStatus(savedRating === null ? '' : 'Saved');
    savingRef.current = false;
    setSaving(false);
  }, [caseData?.id, savedRating]);

  if (!caseData || caseData.messages?.at(-1)?.role !== 'assistant') return null;

  async function choose(rating) {
    if (savingRef.current || state.busy || rating === savedRating) return;
    savingRef.current = true;
    setSaving(true);
    setSelectedRating(rating);
    setStatus('Saving…');
    try {
      const result = await state.rateExperience(rating);
      if (result?.experience_rating === rating) setStatus('Saved');
      else setStatus('');
    } finally {
      savingRef.current = false;
      setSaving(false);
    }
  }

  return <section className="experience-rating" aria-label="Optional experience rating">
    <fieldset disabled={saving || !!state.busy}>
      <legend className="experience-rating-visually-hidden">Optional: rate your PatraPilot experience from one to five stars</legend>
      <span className="experience-rating-prompt" aria-hidden="true">Your experience</span>
      <div className="experience-rating-options">
        {[1, 2, 3, 4, 5].map((rating) => (
          <label className="experience-rating-option" key={rating}>
            <input
              type="radio"
              name={`experience-rating-${caseData.id}`}
              value={rating}
              checked={selectedRating === rating}
              onChange={() => choose(rating)}
            />
            <span className={`experience-rating-star${selectedRating !== null && rating <= selectedRating ? ' is-filled' : ''}`} aria-hidden="true">
              {selectedRating !== null && rating <= selectedRating ? '★' : '☆'}
            </span>
            <span className="experience-rating-visually-hidden">{rating} {rating === 1 ? 'star' : 'stars'}</span>
          </label>
        ))}
      </div>
      <span className="experience-rating-status" role="status" aria-live="polite">{status}</span>
    </fieldset>
  </section>;
}
