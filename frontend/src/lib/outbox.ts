"use client";

/** Offline evidence outbox (NFR-03): drafts and captured media persist in IndexedDB and sync when online.
 *  Each item carries a client_submission_id so the server de-duplicates retries. */
import { clear, createStore, del, entries, set } from "idb-keyval";
import { api, ApiError } from "./api";

export type OutboxItem = {
  id: string;
  projectId: string;
  projectName: string;
  meta: Record<string, any>;
  files: { name: string; type: string; blob: Blob }[];
  createdAt: string;
  lastError?: string;
  attempts: number;
};

const store = typeof window !== "undefined" ? createStore("fieldproof", "outbox") : (undefined as any);

export const newSubmissionId = () =>
  (crypto as any).randomUUID?.() || `${Date.now()}-${Math.random().toString(16).slice(2)}`;

export async function enqueue(item: Omit<OutboxItem, "attempts" | "createdAt">) {
  await set(item.id, { ...item, attempts: 0, createdAt: new Date().toISOString() }, store);
}

export async function listOutbox(): Promise<OutboxItem[]> {
  const all = (await entries(store)) as [string, OutboxItem][];
  return all.map(([, v]) => v).sort((a, b) => a.createdAt.localeCompare(b.createdAt));
}

export async function removeOutbox(id: string) {
  await del(id, store);
}

export async function sendItem(item: OutboxItem) {
  const form = new FormData();
  form.append("meta", JSON.stringify({ ...item.meta, client_submission_id: item.id }));
  item.files.forEach((f) => form.append("files", new File([f.blob], f.name, { type: f.type })));
  return api(`/api/projects/${item.projectId}/evidence`, { form });
}

/** Try to send every queued item. Network failures keep the item; validation errors are kept with the message. */
export async function flushOutbox(): Promise<{ sent: number; failed: number }> {
  let sent = 0, failed = 0;
  for (const item of await listOutbox()) {
    try {
      await sendItem(item);
      await removeOutbox(item.id);
      sent++;
    } catch (e: any) {
      failed++;
      await set(item.id, { ...item, attempts: item.attempts + 1, lastError: e instanceof ApiError ? e.message : "Network unavailable — will retry" }, store);
    }
  }
  return { sent, failed };
}

export async function clearOutbox() {
  await clear(store);
}
