export const STARTER_QUESTIONS = [
  'What does Non-ECR status mean?',
  'What should I bring to my appointment?',
  'How do I check a mismatch in my documents?',
];

const ECR_QUESTIONS = [
  'Am I eligible for Non-ECR?',
  'Which documents prove Non-ECR eligibility?',
  'How do I change ECR status on my passport?',
];

const MINOR_QUESTIONS = [
  'Does a signed Annexure D replace parent attendance?',
  'Does every minor need two photo IDs?',
];

const NAME_PART_QUESTIONS = [
  'Is a Gazette always required for a name difference?',
  'What if my father’s name differs on a school record?',
  'What if one record omits my middle name?',
];

const DOB_CUTOFF_QUESTIONS = [
  'Is a birth certificate mandatory for everyone born after 2000?',
  'What is the exact DOB cutoff?',
];

const ADDRESS_TIMELINE_QUESTIONS = [
  'Do I need bills covering the whole year?',
  'What if the office asks about one period?',
];

const TATKAAL_NAME_CHANGE_QUESTIONS = [
  'Does Tatkaal cover a name change?',
  'Why do the official sources differ?',
];

const POLICE_VERIFICATION_QUESTIONS = [
  'What should I check if police verification is pending?',
  'Does this answer say when verification happens?',
  'Which part of my case affects police verification?',
];

const TATKAAL_QUESTIONS = [
  'Which official Tatkaal conditions should I check?',
  'What if I’m unsure about an exclusion?',
  'Which documents apply to my Tatkaal case?',
];

const REISSUE_QUESTIONS = [
  'Which reissue reason did I select?',
  'Do I need to check any changed particulars?',
  'Which official reissue row should I review?',
];

const COVERAGE_GAP_QUESTIONS = [
  'Which part of my case is still outside this checklist?',
  'Which official source should I check for this gap?',
  'What should I confirm with Passport Seva?',
];

const APPOINTMENT_QUESTIONS = [
  'Which items on my checklist are required?',
  'What should I confirm with the appointment centre?',
  'Where can I review the official sources?',
];

const CASE_QUESTIONS = [
  'What should I bring to my appointment?',
  'What should I check first?',
  'What does this mismatch mean?',
];

export function questionsFor(context) {
  if (!context) return STARTER_QUESTIONS;
  if (/\btatkaal\b/i.test(context) && /any change in name|name change/i.test(context)) {
    return TATKAAL_NAME_CHANGE_QUESTIONS;
  }
  if (/previous year|12 months/i.test(context) && /present address|places? (?:you )?stayed/i.test(context)) {
    return ADDRESS_TIMELINE_QUESTIONS;
  }
  if (/exact cutoff of 1 october 2023/i.test(context) && /birth certificate/i.test(context)) {
    return DOB_CUTOFF_QUESTIONS;
  }
  if (/middle[-\s]+name|given name|name part|parent'?s name|parent-name|father'?s name|mother'?s name|name mismatch|name difference/i.test(context)) {
    return NAME_PART_QUESTIONS;
  }
  if (/\bpolice[-\s]?verification\b|\bpre[-\s]?pv\b|\bpost[-\s]?pv\b/i.test(context)) {
    return POLICE_VERIFICATION_QUESTIONS;
  }
  if (/\bnon[\s-]*ecr\b|\becr\b|emigration\s+check/i.test(context)) return ECR_QUESTIONS;
  if (/\bminor\b|\bchild(?:ren)?\b|annexure\s*d/i.test(context)) return MINOR_QUESTIONS;
  if (/\btatkaal\b/i.test(context)) return TATKAAL_QUESTIONS;
  if (/\breissue\b|\bre-issue\b/i.test(context)) return REISSUE_QUESTIONS;
  if (/not covered|partial|coverage gap|outside (?:the )?(?:current )?scope|not implemented/i.test(context)) {
    return COVERAGE_GAP_QUESTIONS;
  }
  if (/\bappointment\b|\bappointment centre\b|\bappointment center\b/i.test(context)) {
    return APPOINTMENT_QUESTIONS;
  }
  return CASE_QUESTIONS;
}
