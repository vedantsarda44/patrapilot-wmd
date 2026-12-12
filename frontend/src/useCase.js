import { useCallback, useEffect, useRef, useState } from "react";
import { uploadNoticeFields } from "./uploadNotice.js";

const SESSION_KEY = "patrapilot.case-session.v1";

export function clearStoredCaseSession(storage, key = SESSION_KEY) {
  if (!storage || typeof storage.removeItem !== "function") return false;
  try {
    storage.removeItem(key);
    return true;
  } catch {
    return false;
  }
}

function readStoredSession() {
  if (typeof window === "undefined") return null;
  try {
    const saved = window.sessionStorage.getItem(SESSION_KEY);
    if (!saved) return null;
    const parsed = JSON.parse(saved);
    if (
      typeof parsed?.id === "string" &&
      parsed.id.length > 0 &&
      typeof parsed?.token === "string" &&
      parsed.token.length > 0
    ) {
      return { id: parsed.id, token: parsed.token };
    }
  } catch {
    // Storage can be disabled in private browsing; in-memory use still works.
  }
  try {
    window.sessionStorage.removeItem(SESSION_KEY);
  } catch {
    // Ignore unavailable storage.
  }
  return null;
}

function errorMessage(error) {
  if (error instanceof Error && error.message) return error.message;
  return "Something went wrong. Please try again.";
}

export function restoredSessionErrorMessage(error) {
  if (
    error?.status === 404 &&
    typeof error.message === "string" &&
    /case|token/i.test(error.message)
  ) {
    return "This saved case is no longer available. Start a new case to continue.";
  }
  return errorMessage(error);
}

function isAbort(error, signal) {
  return signal?.aborted || error?.name === "AbortError";
}

function ensureActive(signal) {
  if (!signal?.aborted) return;
  const cancelled = new Error("This request was superseded by a newer action.");
  cancelled.name = "AbortError";
  throw cancelled;
}

function publicCase(response) {
  if (!response || typeof response !== "object") return response;
  const caseData = { ...response };
  delete caseData.token;
  return caseData;
}

export function boundedChatHistory(history) {
  if (!Array.isArray(history)) return [];
  return history
    .filter((turn) =>
      (turn?.role === "user" || turn?.role === "assistant") &&
      typeof turn?.content === "string" &&
      turn.content.trim(),
    )
    .slice(-6)
    .map((turn) => ({ role: turn.role, content: turn.content.trim().slice(0, 1000) }));
}

export function chatRequestPayload(message, history) {
  const payload = { message };
  if (history !== undefined) payload.history = boundedChatHistory(history);
  return payload;
}

export function useCase() {
  const [initialSession] = useState(readStoredSession);
  const sessionRef = useRef(initialSession);
  const lastResponseRef = useRef({ caseData: null, report: null, health: null });
  const actionSequenceRef = useRef(0);
  const refreshSequenceRef = useRef(0);
  const activeControllerRef = useRef(null);
  const [caseData, setCaseData] = useState(null);
  const [report, setReport] = useState(null);
  const [health, setHealth] = useState(null);
  const [busy, setBusy] = useState(false);
  const [restoring, setRestoring] = useState(Boolean(initialSession));
  const [error, setError] = useState(null);
  const [notice, setNotice] = useState(null);
  const [activity, setActivity] = useState(null);

  const rememberSession = useCallback((session) => {
    sessionRef.current = session;
    if (typeof window === "undefined") return;
    try {
      if (session) {
        window.sessionStorage.setItem(SESSION_KEY, JSON.stringify(session));
      } else {
        clearStoredCaseSession(window.sessionStorage);
      }
    } catch {
      // Keep the session in memory for this tab if storage is unavailable.
    }
  }, []);

  const commitCase = useCallback((value) => {
    if (lastResponseRef.current.caseData === value) return;
    setCaseData(value);
    lastResponseRef.current.caseData = value;
  }, []);

  const commitReport = useCallback((value) => {
    if (lastResponseRef.current.report === value) return;
    setReport(value);
    lastResponseRef.current.report = value;
  }, []);

  const commitHealth = useCallback((value) => {
    if (lastResponseRef.current.health === value) return;
    setHealth(value);
    lastResponseRef.current.health = value;
  }, []);

  const clearSessionState = useCallback(() => {
    refreshSequenceRef.current += 1;
    rememberSession(null);
    commitCase(null);
    commitReport(null);
  }, [commitCase, commitReport, rememberSession]);

  const apiRequest = useCallback(
    async (path, options = {}) => {
      const {
        method = "GET",
        json,
        formData,
        session,
        signal,
        caseScoped = false,
      } = options;
      const headers = {};
      if (session?.token) headers.Authorization = `Bearer ${session.token}`;
      const init = {
        method,
        headers,
        credentials: "same-origin",
        cache: "no-store",
        signal,
      };
      if (formData !== undefined) {
        init.body = formData;
      } else if (json !== undefined) {
        headers["Content-Type"] = "application/json";
        init.body = JSON.stringify(json);
      }

      let response;
      try {
        response = await fetch(path, init);
      } catch (fetchError) {
        if (isAbort(fetchError, signal)) throw fetchError;
        throw new Error("Could not reach PatraPilot. Check the connection and try again.");
      }

      let payload = null;
      let responseText = "";
      if (response.status !== 204) {
        responseText = await response.text();
        if (responseText) {
          try {
            payload = JSON.parse(responseText);
          } catch {
            payload = responseText;
          }
        }
      }
      if (!response.ok) {
        const detail =
          payload && typeof payload === "object"
            ? payload.detail || payload.message
            : payload;
        const missingCase =
          response.status === 404 && typeof detail === "string" && /case|token/i.test(detail);
        if (caseScoped && ([401, 403].includes(response.status) || missingCase)) {
          clearSessionState();
        }
        const failure = new Error(
          typeof detail === "string" && detail.trim()
            ? detail.trim().slice(0, 1_000)
            : `Request failed (${response.status}).`,
        );
        failure.status = response.status;
        throw failure;
      }
      return payload;
    },
    [clearSessionState],
  );

  const requireSession = useCallback(() => {
    const session = sessionRef.current;
    if (!session?.id || !session?.token) {
      throw new Error("Create or open a case before continuing.");
    }
    return session;
  }, []);

  const storeCreatedCase = useCallback(
    (response) => {
      if (!response || typeof response.id !== "string" || typeof response.token !== "string") {
        throw new Error("PatraPilot returned an incomplete case session.");
      }
      rememberSession({ id: response.id, token: response.token });
      const data = publicCase(response);
      commitCase(data);
      commitReport(null);
      return data;
    },
    [commitCase, commitReport, rememberSession],
  );

  const refreshCaseAndReport = useCallback(
    async (signal, actionId, session = sessionRef.current) => {
      if (!session?.id || !session?.token) return null;
      const refreshId = ++refreshSequenceRef.current;
      const path = `/api/cases/${encodeURIComponent(session.id)}`;
      const [nextCase, nextReport] = await Promise.all([
        apiRequest(path, { session, signal, caseScoped: true }),
        apiRequest(`${path}/report`, { session, signal, caseScoped: true }),
      ]);
      const stillCurrent =
        !signal?.aborted &&
        actionId === actionSequenceRef.current &&
        refreshId === refreshSequenceRef.current &&
        sessionRef.current?.id === session.id &&
        sessionRef.current?.token === session.token;
      if (!stillCurrent) return null;
      commitCase(publicCase(nextCase));
      commitReport(nextReport);
      return { caseData: publicCase(nextCase), report: nextReport };
    },
    [apiRequest, commitCase, commitReport],
  );

  const runAction = useCallback(
    async ({ success, work, refresh = true, documentName }) => {
      const actionId = ++actionSequenceRef.current;
      activeControllerRef.current?.abort();
      const controller = new AbortController();
      activeControllerRef.current = controller;
      setBusy(true);
      setActivity(documentName ? { label: 'Reading', documentName } : null);
      setError(null);
      setNotice(null);

      try {
        const result = await work(controller.signal);
        if (controller.signal.aborted || actionId !== actionSequenceRef.current) return result;
        if (refresh && sessionRef.current) {
          if (documentName) setActivity({ label: 'Updating your checklist', documentName });
          try {
            await refreshCaseAndReport(controller.signal, actionId);
          } catch (refreshError) {
            if (!controller.signal.aborted && actionId === actionSequenceRef.current) {
              setError(errorMessage(refreshError));
            }
            return result;
          }
        }
        if (actionId === actionSequenceRef.current && !controller.signal.aborted) {
          setNotice(success);
        }
        return result;
      } catch (actionError) {
        if (isAbort(actionError, controller.signal) || actionId !== actionSequenceRef.current) {
          return undefined;
        }
        setError(errorMessage(actionError));
        setNotice(null);
        return undefined;
      } finally {
        if (actionId === actionSequenceRef.current) {
          setBusy(false);
          setActivity(null);
          if (activeControllerRef.current === controller) activeControllerRef.current = null;
        }
      }
    },
    [refreshCaseAndReport],
  );

  const create = useCallback(
    (fields = {}) =>
      runAction({
        success: "Case created.",
        work: async (signal) => {
          if (!fields || typeof fields !== "object" || Array.isArray(fields)) {
            throw new Error("Case fields must be an object.");
          }
          const body = Object.keys(fields).length ? { fields } : {};
          const response = await apiRequest("/api/cases", {
            method: "POST",
            json: body,
            signal,
          });
          ensureActive(signal);
          return storeCreatedCase(response);
        },
      }),
    [apiRequest, runAction, storeCreatedCase],
  );

  const startDemo = useCallback(
    () =>
      runAction({
        success: "Fictional demo case ready.",
        work: async (signal) => {
          const response = await apiRequest("/api/demo", { method: "POST", signal });
          ensureActive(signal);
          return storeCreatedCase(response);
        },
      }),
    [apiRequest, runAction, storeCreatedCase],
  );

  const upload = useCallback(
    (file, documentType, noticeAcknowledged = false) => {
      if (health?.synthetic_only_uploads !== false) {
        setError(health
          ? "File uploads are disabled in this hosted preview. Use the built-in fictional example; do not upload identity documents."
          : "Upload safeguards could not be confirmed. Reload before adding a document.");
        return Promise.resolve(false);
      }
      return runAction({
        success: "Document added.",
        documentName: file?.name,
        work: async (signal) => {
          if (!file) throw new Error("Choose a document to upload.");
          const noticeFields = uploadNoticeFields(health, noticeAcknowledged);
          let session = sessionRef.current;
          if (!session?.id || !session?.token) {
            const created = await apiRequest("/api/cases", {
              method: "POST",
              json: {},
              signal,
            });
            ensureActive(signal);
            storeCreatedCase(created);
            session = sessionRef.current;
          }
          ensureActive(signal);
          if (typeof FormData === "undefined") {
            throw new Error("File uploads are unavailable in this browser.");
          }
          const form = new FormData();
          form.append("file", file, typeof file.name === "string" ? file.name : "upload");
          for (const [name, value] of Object.entries(noticeFields)) form.append(name, value);
          if (documentType) form.append("document_type", documentType);
          return apiRequest(`/api/cases/${encodeURIComponent(session.id)}/documents`, {
            method: "POST",
            formData: form,
            session,
            signal,
            caseScoped: true,
          });
        },
      });
    },
    [apiRequest, health?.synthetic_only_uploads, health?.upload_notice_version, runAction, storeCreatedCase],
  );

  const updateProfile = useCallback(
    (fields = {}) =>
      runAction({
        success: "Case profile updated.",
        work: async (signal) => {
          if (!fields || typeof fields !== "object" || Array.isArray(fields)) {
            throw new Error("Profile fields must be an object.");
          }
          const session = requireSession();
          return apiRequest(`/api/cases/${encodeURIComponent(session.id)}/profile`, {
            method: "PATCH",
            json: { fields },
            session,
            signal,
            caseScoped: true,
          });
        },
      }),
    [apiRequest, requireSession, runAction],
  );

  const correctDocument = useCallback(
    (documentId, fields = {}, documentType) =>
      runAction({
        success: "Document details updated.",
        work: async (signal) => {
          if (!documentId) throw new Error("Choose a document to update.");
          if (!fields || typeof fields !== "object" || Array.isArray(fields)) {
            throw new Error("Document corrections must be an object.");
          }
          const session = requireSession();
          const body = { fields };
          if (documentType) body.document_type = documentType;
          return apiRequest(
            `/api/cases/${encodeURIComponent(session.id)}/documents/${encodeURIComponent(documentId)}`,
            { method: "PATCH", json: body, session, signal, caseScoped: true },
          );
        },
      }),
    [apiRequest, requireSession, runAction],
  );

  const removeDocument = useCallback(
    (documentId) =>
      runAction({
        success: "Document removed.",
        work: async (signal) => {
          if (!documentId) throw new Error("Choose a document to remove.");
          const session = requireSession();
          await apiRequest(
            `/api/cases/${encodeURIComponent(session.id)}/documents/${encodeURIComponent(documentId)}`,
            { method: "DELETE", session, signal, caseScoped: true },
          );
          return true;
        },
      }),
    [apiRequest, requireSession, runAction],
  );

  const ask = useCallback(
    (message, history) =>
      runAction({
        work: async (signal) => {
          if (typeof message !== "string" || !message.trim()) {
            throw new Error("Write a question before sending.");
          }
          const session = requireSession();
          return apiRequest(`/api/cases/${encodeURIComponent(session.id)}/chat`, {
            method: "POST",
            json: chatRequestPayload(message.trim(), history),
            session,
            signal,
            caseScoped: true,
          });
        },
      }),
    [apiRequest, requireSession, runAction],
  );

  const askGeneral = useCallback(
    (message, history = []) =>
      runAction({
        refresh: false,
        work: async (signal) => {
          if (typeof message !== "string" || !message.trim()) {
            throw new Error("Write a question before sending.");
          }
          return apiRequest("/api/general-chat", {
            method: "POST",
            json: chatRequestPayload(message.trim(), history),
            signal,
          });
        },
      }),
    [apiRequest, runAction],
  );

  const rateExperience = useCallback(
    (rating) =>
      runAction({
        refresh: false,
        work: async (signal) => {
          if (!Number.isInteger(rating) || rating < 1 || rating > 5) {
            throw new Error("Choose a rating from 1 to 5 stars.");
          }
          const session = requireSession();
          const response = await apiRequest(
            `/api/cases/${encodeURIComponent(session.id)}/experience-rating`,
            { method: "PUT", json: { rating }, session, signal, caseScoped: true },
          );
          ensureActive(signal);
          const current = lastResponseRef.current.caseData;
          if (sessionRef.current?.id === session.id && current?.id === session.id) {
            commitCase({ ...current, experience_rating: response.experience_rating });
          }
          return response;
        },
      }),
    [apiRequest, commitCase, requireSession, runAction],
  );

  const deleteCase = useCallback(
    () =>
      runAction({
        success: "Case deleted.",
        refresh: false,
        work: async (signal) => {
          const session = requireSession();
          await apiRequest(`/api/cases/${encodeURIComponent(session.id)}`, {
            method: "DELETE",
            session,
            signal,
            caseScoped: true,
          });
          clearSessionState();
          return true;
        },
      }),
    [apiRequest, clearSessionState, requireSession, runAction],
  );

  const clearError = useCallback(() => setError(null), []);
  const clearNotice = useCallback(() => setNotice(null), []);
  const resetToWelcome = useCallback(() => {
    actionSequenceRef.current += 1;
    activeControllerRef.current?.abort();
    activeControllerRef.current = null;
    clearSessionState();
    setBusy(false);
    setRestoring(false);
    setActivity(null);
    setError(null);
    setNotice(null);
  }, [clearSessionState]);

  useEffect(() => {
    const healthController = new AbortController();
    apiRequest("/api/health", { signal: healthController.signal })
      .then((value) => {
        if (!healthController.signal.aborted) commitHealth(value);
      })
      .catch((healthError) => {
        if (!healthController.signal.aborted) {
          commitHealth({ status: "unavailable", detail: errorMessage(healthError) });
        }
      });

    const storedSession = sessionRef.current;
    if (storedSession?.id && storedSession?.token) {
      const actionId = ++actionSequenceRef.current;
      activeControllerRef.current?.abort();
      const controller = new AbortController();
      activeControllerRef.current = controller;
      setBusy(true);
      refreshCaseAndReport(controller.signal, actionId, storedSession)
        .catch((loadError) => {
          if (!isAbort(loadError, controller.signal) && actionId === actionSequenceRef.current) {
            setError(restoredSessionErrorMessage(loadError));
          }
        })
        .finally(() => {
          if (actionId === actionSequenceRef.current) {
            setBusy(false);
            setRestoring(false);
            if (activeControllerRef.current === controller) activeControllerRef.current = null;
          }
        });
    }

    return () => {
      healthController.abort();
      activeControllerRef.current?.abort();
      actionSequenceRef.current += 1;
    };
  }, [apiRequest, commitHealth, refreshCaseAndReport]);

  return {
    caseData,
    report,
    health,
    busy,
    restoring,
    activity,
    error,
    notice,
    isDemo: Boolean(caseData?.is_demo),
    create,
    startDemo,
    upload,
    updateProfile,
    correctDocument,
    removeDocument,
    ask,
    askGeneral,
    rateExperience,
    deleteCase,
    clearError,
    clearNotice,
    resetToWelcome,
  };
}
