import { useEffect, useState } from 'react';
import './experience-rating.css';

export function ExperienceRating({ caseData, state }) {
  const savedRating = caseData?.experience_rating ?? null;
  const [selectedRating, setSelectedRating] = useState(savedRating);
  const [status, setStatus] = useState('');

  useEffect(() => {
    setSelectedRating(savedRating);
    setStatus('');
  }, [caseData?.id, savedRating]);

  if (!caseData || caseData.messages?.at(-1)?.role !== 'assistant') return null;

  async function save(event) {
    event.preventDefault();
    if (selectedRating === null || selectedRating === savedRating || state.busy) return;
    const result = await state.rateExperience(selectedRating);
    if (result?.experience_rating === selectedRating) setStatus('Your rating is saved.');
  }

  return <form className="experience-rating" onSubmit={save} aria-label="Rate your experience">
    <fieldset disabled={!!state.busy}>
      <legend>How was your experience with this reply?</legend>
      <p className="experience-rating-hint">Optional. You can change your rating later.</p>
      <div className="experience-rating-options">
        {[1, 2, 3, 4, 5].map((rating) => (
          <label className="experience-rating-option" key={rating}>
            <input
              type="radio"
              name={`experience-rating-${caseData.id}`}
              value={rating}
              checked={selectedRating === rating}
              onChange={() => {
                setSelectedRating(rating);
                setStatus('');
              }}
            />
            <span className={`experience-rating-star${selectedRating !== null && rating <= selectedRating ? ' is-filled' : ''}`} aria-hidden="true">
              {selectedRating !== null && rating <= selectedRating ? '★' : '☆'}
            </span>
            <span className="experience-rating-visually-hidden">{rating} {rating === 1 ? 'star' : 'stars'}</span>
          </label>
        ))}
      </div>
      {savedRating !== null && <p className="experience-rating-hint">Saved rating: {savedRating} out of 5 stars.</p>}
      <div className="experience-rating-actions">
        <button className="action secondary" type="submit" disabled={selectedRating === null || selectedRating === savedRating || !!state.busy}>
          {savedRating === null ? 'Save rating' : 'Update rating'}
        </button>
        <span className="experience-rating-status" role="status" aria-live="polite">{status}</span>
      </div>
    </fieldset>
  </form>;
}
