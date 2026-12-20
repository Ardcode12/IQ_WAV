import { create } from 'zustand';
import type { WsProgressMessage, ConstellationPoint } from '../types';

interface JobState {
  // Active WebSocket connections keyed by job_id
  connections: Map<string, WebSocket>;
  // Progress per job_id
  progress: Record<string, number>;
  // Status per job_id
  status: Record<string, string>;
  // Stage per job_id
  stage: Record<string, string>;
  // Latest message per job_id
  lastMessage: Record<string, WsProgressMessage>;
  // Live constellation points (updated during demod)
  constellation: ConstellationPoint[];
  // Live PSD data
  livePsdFreqs: number[];
  livePsdPowers: number[];

  connectJob: (jobId: string) => void;
  disconnectJob: (jobId: string) => void;
  disconnectAll: () => void;
  setConstellation: (pts: ConstellationPoint[]) => void;
}

const WS_BASE = import.meta.env.VITE_WS_BASE_URL || 'ws://localhost:8000';

export const useJobStore = create<JobState>((set, get) => ({
  connections: new Map(),
  progress: {},
  status: {},
  stage: {},
  lastMessage: {},
  constellation: [],
  livePsdFreqs: [],
  livePsdPowers: [],

  connectJob: (jobId: string) => {
    const { connections } = get();
    if (connections.has(jobId)) return; // Already connected

    const ws = new WebSocket(`${WS_BASE}/ws/jobs/${jobId}`);

    ws.onmessage = (event) => {
      try {
        const msg: WsProgressMessage = JSON.parse(event.data);
        if (msg.type === 'ping') return;

        set((state) => ({
          progress: { ...state.progress, [jobId]: msg.progress ?? state.progress[jobId] ?? 0 },
          status:   { ...state.status,   [jobId]: msg.status ?? state.status[jobId] ?? 'queued' },
          stage:    { ...state.stage,    [jobId]: msg.stage  ?? state.stage[jobId] ?? '' },
          lastMessage: { ...state.lastMessage, [jobId]: msg },
        }));

        // Update live constellation on demod complete
        if (msg.type === 'complete' && msg.stage === 'demod' && msg.result?.constellation) {
          set({ constellation: msg.result.constellation as ConstellationPoint[] });
        }
      } catch {
        // ignore malformed messages
      }
    };

    ws.onclose = () => {
      const conns = new Map(get().connections);
      conns.delete(jobId);
      set({ connections: conns });
    };

    const conns = new Map(get().connections);
    conns.set(jobId, ws);
    set({ connections: conns });
  },

  disconnectJob: (jobId: string) => {
    const { connections } = get();
    const ws = connections.get(jobId);
    ws?.close();
    const conns = new Map(connections);
    conns.delete(jobId);
    set({ connections: conns });
  },

  disconnectAll: () => {
    const { connections } = get();
    connections.forEach((ws) => ws.close());
    set({ connections: new Map(), progress: {}, status: {}, stage: {} });
  },

  setConstellation: (pts) => set({ constellation: pts }),
}));
