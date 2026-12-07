import { api, post } from '../call-centre/api';
import { csrfToken } from '../../utils/apiSession';
import type { DeskTarget } from './types';

/** Saves on a coach's desk: the coach's own endpoints, or the director's, which name the coach. With an evidence file the
 * action goes as multipart form data: its fields as JSON in ``data``, the file in ``evidence``. */
export function saveOnDesk<T>(target: DeskTarget, action: 'caught-up' | 'do-not-call' | 'absence',
  payload: Record<string, unknown>, evidence: File | null = null) {
  const path = target.coach ? `coaches/desk/${action}/` : `coach/${action}/`;
  const fields = target.coach ? { ...payload, coach: target.coach } : payload;
  if (!evidence) return post<T>(path, '', fields);
  const form = new FormData();
  form.append('data', JSON.stringify(fields));
  form.append('evidence', evidence);
  return api<T>(path, { method: 'POST', headers: { 'X-CSRFToken': csrfToken() }, body: form });
}

/** Where a file attached on a desk downloads from: the director's endpoint (any desk) or the coach's (their own). */
export const evidenceUrl = (director: boolean, id: number) =>
  `/api/callcentre/${director ? 'coaches/desk' : 'coach'}/evidence/${id}/`;
