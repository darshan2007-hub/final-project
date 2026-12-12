import { io, Socket } from 'socket.io-client';
import { getSessionAuthToken, toBackendRole } from './ecosystemApi';
import { StakeholderRole } from '../types';

export interface DirectMessageContact {
  user_id: string;
  name: string;
  company: string;
  role: string;
  location: string;
  conversation_id: string | null;
  unread_count: number;
  last_message_preview: string;
  last_message_at: string | null;
}

export interface DirectMessageRecord {
  message_id: string;
  conversation_id: string;
  sender_user_id: string;
  sender_name: string;
  sender_role: string;
  recipient_user_id: string;
  recipient_name: string;
  recipient_role: string;
  shipment_id: string | null;
  body: string;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface DirectConversationDetail {
  conversation_id: string;
  peer: DirectMessageContact;
  messages: DirectMessageRecord[];
}

function buildHeaders(actorId: string, role: StakeholderRole): Record<string, string> {
  const token = getSessionAuthToken();
  return {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    'X-Dev-Actor': actorId,
    'X-Dev-Role': toBackendRole(role),
  };
}

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.message) message = String(data.message);
      else if (data?.detail) message = String(data.detail);
    } catch {
      // ignore non-json error
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

export async function fetchMessageContactsApi(
  actorId: string,
  role: StakeholderRole,
  search = ''
): Promise<DirectMessageContact[]> {
  const q = search.trim() ? `?search=${encodeURIComponent(search.trim())}` : '';
  const res = await fetch(`/api/v1/messages/contacts${q}`, {
    headers: buildHeaders(actorId, role),
  });
  return parseJson<DirectMessageContact[]>(res);
}

export async function fetchConversationMessagesApi(
  actorId: string,
  role: StakeholderRole,
  conversationId: string
): Promise<DirectConversationDetail> {
  const res = await fetch(`/api/v1/messages/conversations/${encodeURIComponent(conversationId)}`, {
    headers: buildHeaders(actorId, role),
  });
  return parseJson<DirectConversationDetail>(res);
}

export async function sendDirectMessageApi(
  actorId: string,
  role: StakeholderRole,
  payload: { recipient_user_id: string; body: string; shipment_id?: string | null }
): Promise<DirectMessageRecord> {
  const res = await fetch('/api/v1/messages/send', {
    method: 'POST',
    headers: buildHeaders(actorId, role),
    body: JSON.stringify(payload),
  });
  return parseJson<DirectMessageRecord>(res);
}

export async function markConversationReadApi(
  actorId: string,
  role: StakeholderRole,
  conversationId: string
): Promise<{
  conversation_id: string;
  reader_user_id: string;
  message_ids: string[];
  read_at: string;
  unread_count: number;
}> {
  const res = await fetch(
    `/api/v1/messages/conversations/${encodeURIComponent(conversationId)}/read`,
    {
      method: 'POST',
      headers: buildHeaders(actorId, role),
    }
  );
  return parseJson(res);
}

export async function fetchUnreadMessagesCountApi(
  actorId: string,
  role: StakeholderRole
): Promise<number> {
  const res = await fetch('/api/v1/messages/unread-count', {
    headers: buildHeaders(actorId, role),
  });
  const data = await parseJson<{ unread_count: number }>(res);
  return data.unread_count;
}

export function createMessagingSocket(): Socket | null {
  const token = getSessionAuthToken();
  if (!token) return null;
  return io('/', {
    path: '/socket.io',
    auth: { token },
    transports: ['polling', 'websocket'],
    reconnection: true,
    reconnectionAttempts: 10,
    reconnectionDelay: 1000,
    timeout: 15000,
  });
}
