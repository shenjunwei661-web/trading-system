/* WebSocket client for real-time data */

type WsCallback = (data: any) => void;

class WsClient {
  private ws: WebSocket | null = null;
  private url: string;
  private callbacks: Map<string, WsCallback[]> = new Map();
  private reconnectTimer: number | null = null;
  private pingTimer: number | null = null;

  constructor(path: string) {
    const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const host = window.location.host;
    this.url = `${protocol}//${host}${path}`;
  }

  connect() {
    if (this.ws?.readyState === WebSocket.OPEN) return;

    this.ws = new WebSocket(this.url);

    this.ws.onopen = () => {
      console.log(`[WS] Connected: ${this.url}`);
      this.pingTimer = window.setInterval(() => {
        this.send('ping');
      }, 15000);
    };

    this.ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.type === 'pong') return;
        const cbs = this.callbacks.get(msg.type) || [];
        cbs.forEach((cb) => cb(msg.data || msg));
      } catch { /* ignore parse errors */ }
    };

    this.ws.onclose = () => {
      if (this.pingTimer) clearInterval(this.pingTimer);
      this.scheduleReconnect();
    };

    this.ws.onerror = () => {
      this.ws?.close();
    };
  }

  private scheduleReconnect() {
    if (this.reconnectTimer) return;
    this.reconnectTimer = window.setTimeout(() => {
      this.reconnectTimer = null;
      this.connect();
    }, 3000);
  }

  send(data: string) {
    if (this.ws?.readyState === WebSocket.OPEN) {
      this.ws.send(data);
    }
  }

  on(type: string, cb: WsCallback) {
    if (!this.callbacks.has(type)) {
      this.callbacks.set(type, []);
    }
    this.callbacks.get(type)!.push(cb);
  }

  off(type: string, cb: WsCallback) {
    const cbs = this.callbacks.get(type);
    if (cbs) {
      this.callbacks.set(type, cbs.filter((c) => c !== cb));
    }
  }

  disconnect() {
    if (this.reconnectTimer) {
      clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.pingTimer) {
      clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
    this.ws?.close();
    this.ws = null;
  }
}

export function createMarketWs(symbol: string): WsClient {
  const ws = new WsClient(`/ws/market/${symbol}`);
  ws.connect();
  return ws;
}

export function createPositionsWs(): WsClient {
  const ws = new WsClient('/ws/positions');
  ws.connect();
  return ws;
}

export function createLogsWs(): WsClient {
  const ws = new WsClient('/ws/logs');
  ws.connect();
  return ws;
}
