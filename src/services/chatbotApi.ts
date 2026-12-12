import { Shipment, StakeholderRole } from '../types';
import { ChatRequestPayload, ChatResponsePayload } from '../types/chatbot';
import { ensureBackendShipmentSeeded } from './backendApi';
import { getSessionAuthToken } from './ecosystemApi';

function toBackendRole(role: StakeholderRole): string {
  switch (role) {
    case 'customs':
      return 'customs_broker';
    case 'shipping_liner':
      return 'shipping_line';
    default:
      return role;
  }
}

export class ChatbotApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status = 500, code?: string) {
    super(message);
    this.name = 'ChatbotApiError';
    this.status = status;
    this.code = code;
  }
}

async function parseErrorResponse(res: Response): Promise<ChatbotApiError> {
  try {
    const body = (await res.json()) as {
      message?: string;
      detail?: string;
      error_code?: string;
    };
    const msg =
      body.message ||
      body.detail ||
      `Request failed (${res.status} ${res.statusText}).`;
    return new ChatbotApiError(msg, res.status, body.error_code);
  } catch {
    return new ChatbotApiError(
      `Chatbot service returned HTTP ${res.status}.`,
      res.status
    );
  }
}

export async function sendChatMessage(
  payload: ChatRequestPayload,
  actorId: string,
  role: StakeholderRole,
  shipmentForAutoSeed?: Shipment
): Promise<ChatResponsePayload> {
  const sendOnce = async (): Promise<Response> => {
    const controller = new AbortController();
    const timer = window.setTimeout(() => controller.abort(), 30000);
    const token = getSessionAuthToken();
    try {
      return await fetch('/api/v1/chat', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
          'X-Dev-Actor': actorId,
          'X-Dev-Role': toBackendRole(role),
        },
        body: JSON.stringify({
          ...(payload.shipment_id ? { shipment_id: payload.shipment_id } : {}),
          question: payload.question,
          ...(payload.conversation_id ? { conversation_id: payload.conversation_id } : {}),
        }),
        signal: controller.signal,
      });
    } finally {
      window.clearTimeout(timer);
    }
  };

  let res: Response;
  try {
    res = await sendOnce();
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') {
      throw new ChatbotApiError(
        'The assistant took too long to respond. Please retry in a moment.',
        504,
        'TIMEOUT'
      );
    }
    throw new ChatbotApiError(
      'Unable to reach the LogiTHON Chatbot backend. Ensure the FastAPI server is running.',
      0,
      'NETWORK_ERROR'
    );
  }

  // Seed demo workspace shipment once cleanly if not yet initialized in backend JSON store
  if (res.status === 404 && payload.shipment_id && shipmentForAutoSeed) {
    const seeded = await ensureBackendShipmentSeeded(shipmentForAutoSeed, actorId, role);
    if (seeded) {
      res = await sendOnce();
    }
  }

  if (!res.ok) {
    throw await parseErrorResponse(res);
  }

  return (await res.json()) as ChatResponsePayload;
}

export async function downloadAuthorizedDocument(
  downloadUrl: string,
  filename: string,
  actorId: string,
  role: StakeholderRole
): Promise<void> {
  const token = getSessionAuthToken();
  const res = await fetch(downloadUrl, {
    headers: {
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      'X-Dev-Actor': actorId,
      'X-Dev-Role': toBackendRole(role),
    },
  });
  if (!res.ok) {
    throw await parseErrorResponse(res);
  }
  const blob = await res.blob();
  const url = window.URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  window.URL.revokeObjectURL(url);
}
