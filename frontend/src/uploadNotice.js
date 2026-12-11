export function uploadNoticeFields(health, acknowledged) {
  if (acknowledged !== true) {
    throw new Error("Review and acknowledge the upload notice before sending this file.");
  }
  const version = health?.upload_notice_version;
  if (typeof version !== "string" || !/^[a-z0-9-]{1,32}$/.test(version)) {
    throw new Error("The current upload notice could not be confirmed. Reload before sending a file.");
  }
  return {
    upload_notice_acknowledged: "true",
    upload_notice_version: version,
  };
}
