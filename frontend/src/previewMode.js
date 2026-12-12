export function healthCheckSucceeded(health) {
  return health?.status === 'ok';
}

export function confirmedStorageMode(health) {
  if (health?.case_storage_mode === 'stateless' || health?.case_storage_mode === 'encrypted_case_store') {
    return health.case_storage_mode;
  }
  return null;
}

export function chatModeIsConfirmed(health) {
  return healthCheckSucceeded(health) &&
    typeof health?.public_preview_read_only === 'boolean' &&
    typeof health?.synthetic_only_uploads === 'boolean' &&
    typeof health?.read_only_demo_chat === 'boolean' &&
    confirmedStorageMode(health) !== null;
}

export function isReadOnlyPreview(health) {
  return healthCheckSucceeded(health) && health?.public_preview_read_only === true;
}

export function isStatelessPreview(health) {
  return isReadOnlyPreview(health) && confirmedStorageMode(health) === 'stateless';
}

export function hasEncryptedCaseStore(health) {
  return healthCheckSucceeded(health) && confirmedStorageMode(health) === 'encrypted_case_store';
}

export function supportsReadOnlyDemoChat(health) {
  return isReadOnlyPreview(health) && health?.read_only_demo_chat === true;
}

export function getChatMode(health, caseData) {
  if (!chatModeIsConfirmed(health)) return 'paused';
  if (!isReadOnlyPreview(health)) return 'case';
  if (caseData?.is_demo === true && supportsReadOnlyDemoChat(health)) return 'case';
  return 'general';
}
