export function uploadProgressDetail(activity, stage) {
  if (activity?.label === 'Updating your checklist') {
    return 'I’ve read the file. Now I’m matching what I found to your checklist.';
  }
  if (stage >= 2) {
    return 'This file is still processing. Keep this page open and wait for a result or an error before retrying.';
  }
  if (stage >= 1) {
    return 'Scans can take longer than text PDFs. Please keep this page open; there’s no need to upload the file again.';
  }
  return 'I’m reading the file, then I’ll show what I could find for you to check.';
}
