import { useCallback, useEffect, useState } from "react";

export interface DayCycleState {
  phase?: string;
  sunrise_local?: string;
  sunset_local?: string;
  solar_noon_local?: string;
  daylight_fraction?: number;
}

interface UseWorldStatusOptions {
  // Removed editorModeRef
}

export const useWorldStatus = (
  apiBase: string,
  _options: UseWorldStatusOptions = {},
) => {
  const [worldTime, setWorldTime] = useState("-");
  const [weather, setWeather] = useState<string | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [worldPaused, setWorldPaused] = useState<boolean>(false);
  const [pauseUpdating, setPauseUpdating] = useState<boolean>(false);
  const [dayCycle, setDayCycle] = useState<DayCycleState | null>(null);

  useEffect(() => {
    let socket: WebSocket | null = null;
    let reconnectTimer: number | null = null;
    let disposed = false;

    const resolveWsUrl = (): string => {
      // Use same-origin proxy: ws(s)://<host>/api/worldstatus/time/ws
      const origin = window.location.origin.replace(/^http/, "ws");
      return `${origin}/api/worldstatus/time/ws`;
    };

    const handleMessage = (ev: MessageEvent<string>) => {
      try {
        const data = JSON.parse(ev.data ?? "{}");
        if (data.current_time) {
          setWorldTime(data.current_time);
          setBackendError(null);
        }
        if (typeof data.paused === "boolean") {
          setWorldPaused(data.paused);
        }
        if (data.day_cycle) {
          setDayCycle(data.day_cycle as DayCycleState);
        }
      } catch (error) {
        console.error("[WorldStatus] Failed to parse websocket payload", error);
      }
    };

    const connect = () => {
      if (disposed) return;
      const wsUrl = resolveWsUrl();
      socket = new WebSocket(wsUrl);
      socket.onopen = () => {
        setBackendError(null);
      };
      socket.onmessage = handleMessage;
      socket.onerror = () => {
        setBackendError("Lost connection to backend (websocket).");
      };
      socket.onclose = () => {
        if (disposed) {
          return;
        }
        setBackendError("Disconnected from backend (websocket).");
        reconnectTimer = window.setTimeout(connect, 2000);
      };
    };

    connect();

    return () => {
      disposed = true;
      if (reconnectTimer !== null) {
        window.clearTimeout(reconnectTimer);
      }
      if (socket && socket.readyState < WebSocket.CLOSING) {
        socket.close();
      }
    };
  }, [apiBase, setBackendError]);

  useEffect(() => {
    let active = true;
    fetch(`${apiBase}/worldstatus/pause`)
      .then((r) => r.json())
      .then((js) => {
        if (!active) return;
        const paused = js?.data?.paused;
        if (typeof paused === "boolean") {
          setWorldPaused(paused);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [apiBase]);

  useEffect(() => {
    let disposed = false;

    const loadCurrentWeather = () =>
      fetch(`${apiBase}/worldstatus/weather`)
        .then((r) => r.json())
        .then((js) => {
          if (disposed) return;
          const w = js?.data?.message;
          if (w) setWeather(w);
        })
        .catch(() => {});

    const es = new EventSource(`/api/worldstatus/weather/stream`);
    es.onopen = () => {
      void loadCurrentWeather();
    };
    es.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data);
        if (data.weather) setWeather(data.weather);
      } catch (error) {
        console.error("[WorldStatus] Weather SSE parse failure", error);
      }
    };
    es.addEventListener("heartbeat", () => {});
    es.onerror = () => {
      void loadCurrentWeather();
    };

    void loadCurrentWeather();

    return () => {
      disposed = true;
      es.close();
    };
  }, [apiBase]);

  const applyPauseState = useCallback(
    async (next: boolean) => {
      if (pauseUpdating) {
        return worldPaused === next;
      }
      const previous = worldPaused;
      if (previous === next) {
        return true;
      }
      setPauseUpdating(true);
      setWorldPaused(next);
      try {
        const res = await fetch(`${apiBase}/worldstatus/pause`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ paused: next }),
        });
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        const js = await res.json();
        const serverValue = js?.data?.paused;
        if (typeof serverValue === "boolean") {
          setWorldPaused(serverValue);
          return serverValue === next;
        }
        return true;
      } catch {
        setWorldPaused(previous);
        return false;
      } finally {
        setPauseUpdating(false);
      }
    },
    [apiBase, pauseUpdating, worldPaused],
  );

  return {
    worldTime,
    weather,
    backendError,
    setBackendError,
    worldPaused,
    setWorldPaused,
    pauseUpdating,
    dayCycle,
    applyPauseState,
  } as const;
};
