import { storageKey } from "./api";

export interface Session { pid: string; nickname: string; preQuiz?: boolean; postQuiz?: boolean; practice?: boolean }

export function loadSession(code: string): Session | null {
  try {
    return JSON.parse(localStorage.getItem(storageKey(code)) || "null");
  } catch {
    return null;
  }
}

export function saveSession(code: string, s: Session) {
  localStorage.setItem(storageKey(code), JSON.stringify(s));
}

export function facilitatorKey(code: string) {
  return `riparia:fac:${code}`;
}
