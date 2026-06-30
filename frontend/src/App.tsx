import React, { useState, useRef, useEffect, useCallback } from "react";
import WorldView from "./world/map/WorldView";
import { GridDataProvider } from "./world/map/GridDataProvider";
import {
  DebugPanel,
  DebugStats,
  InspectorHoverInfo,
  DebugPanelHandle,
} from "./ui/DebugPanel";
import type { GridData, FacilityMarker, TileWorldSnapshot, AgentRenderState } from "./types";
import { WeatherIconFactory, WeatherType } from "./ui/WeatherIcon";
import { AgentsListWindow, AgentSummary } from "./ui/AgentsListWindow";
import { AgentInfoWindow } from "./ui/agentinfowindow/AgentInfoWindow";
import RelationshipWebWindow from "./ui/relationship/RelationshipWebWindow";
import ConversationsWindow from "./ui/ConversationsWindow";
import { ConversationToast } from "./ui/ConversationToast";
import { RelationshipUpdateToast } from "./ui/RelationshipUpdateToast";
import { useConversations } from "./hooks/useConversations";
//import "./ui/worldStatusToggle.css";
import TopActionBar from "./ui/TopActionBar";
import { SettingsWindow } from "./ui/SettingsWindow";
import { SaveLoadWindow } from "./ui/SaveLoadWindow";
import { ErrorBoundary } from "./ui/ErrorBoundary";
import { useWorldStatus } from "./hooks/useWorldStatus";
import { useSettingsControls } from "./hooks/useSettingsControls";
import { useAgentsRenderer } from "./hooks/useAgentsRenderer";

const DEFAULT_CELL_SIZE = 8;

type RelationshipWebNodeClickDetail = {
  user_id?: number;
  tab?: string;
};

type InspectorOverlaySnapshot = {
  hoverInfo: InspectorHoverInfo | null;
  mousePos: { x: number; y: number } | null;
  canvasWidth?: number;
  canvasHeight?: number;
};

type TrackingPathDebugData = {
  movementPath: [number, number][];
  currentPosition: [number, number] | null;
  pathIndex: number | null;
  targetPosition: [number, number] | null;
};

const isRelationshipWebNodeClickEvent = (
  event: Event,
): event is CustomEvent<RelationshipWebNodeClickDetail> => {
  if (!("detail" in event)) {
    return false;
  }
  const detail = (event as CustomEvent<RelationshipWebNodeClickDetail>).detail;
  return typeof detail === "object" && detail !== null;
};

export default function App() {
  const [gridData, setGridData] = useState<GridData | null>(null);
  const [facilities, setFacilities] = useState<FacilityMarker[]>([]);
  const [stats, setStats] = useState<DebugStats | null>(null); // TODO: wire Pixi stats
  const [showAgentsWindow, setShowAgentsWindow] = useState(false);
  const [showAgentInfoWindow, setShowAgentInfoWindow] = useState(false);
  const [showRelationshipWeb, setShowRelationshipWeb] = useState(false);
  const [showConversationsWindow, setShowConversationsWindow] = useState(false);
  const [showSaveLoadWindow, setShowSaveLoadWindow] = useState(false);
  const [relationshipWebFocusId, setRelationshipWebFocusId] = useState<
    number | null
  >(null);
  const [selectedAgent, setSelectedAgent] = useState<AgentSummary | null>(null);
  const [agentsList, setAgentsList] = useState<AgentSummary[]>([]); // 全部 agent summary 列表
  const [recencyMap, setRecencyMap] = useState<Record<number, number>>({});
  const [trackingAgentId, setTrackingAgentId] = useState<number | null>(null);
  const [cameraLocked, setCameraLocked] = useState<boolean>(false); // 顯示鎖定 (tracking)
  const [centerOnAgentId, setCenterOnAgentId] = useState<number | null>(null); // One-time center request
  const [trackingPathDebug, setTrackingPathDebug] =
    useState<TrackingPathDebugData | null>(null);
  const [worldSnapshot, setWorldSnapshot] = useState<TileWorldSnapshot | null>(
    null,
  );
  const worldLoadSourceRef = useRef<"backend" | "error" | null>(null);
  // TODO: Implement Pixi camera controls for centerOn functionality
  const debugPanelRef = useRef<DebugPanelHandle | null>(null);
  const API_BASE = "/api"; // use Vite proxy to avoid CORS

  const {
    showInspector,
    showDebugPanel,
    settingsWindowOpen,
    openSettingsWindow,
    closeSettingsWindow,
    toggleInspector,
    toggleDebugPanel,
    fullscreenMode,
    showNotifications,
    toggleNotifications,
    showTrackingGuide,
    toggleTrackingGuide,
    showPathGuide,
    togglePathGuide,
  } = useSettingsControls();

  const {
    worldTime,
    weather,
    backendError,
    setBackendError,
    worldPaused,
    pauseUpdating,
    dayCycle,
    applyPauseState,
  } = useWorldStatus(API_BASE);

  // Use agents renderer hook to get agent positions
  const { agents: renderedAgents } = useAgentsRenderer({
    apiBase: API_BASE,
    pollIntervalMs: 50,
    enableSmoothing: true,
  });

  // Grid configuration (exposed early for hooks)
  const overlayButtonSize = 80;
  const overlayButtonGap = 12;
  const overlayButtonBarTop = 12;
  const debugPanelTopOffset = overlayButtonBarTop + overlayButtonSize + 24;

  const handleGridReady = useCallback((grid: GridData) => {
    setGridData(grid);
  }, []);

  const handleWorldLoadStatus = useCallback(
    (info: {
      source: "backend" | "error";
      message?: string;
      metadata?: Record<string, unknown>;
    }) => {
      worldLoadSourceRef.current = info.source;
      if (info.source === "backend") {
        setBackendError((prev) =>
          prev && prev.startsWith("World map load failed") ? null : prev,
        );
      } else if (info.source === "error") {
        const display = info.message
          ? `World map load failed: ${info.message}`
          : "World map load failed. Please ensure the backend is running and world_map.json exists.";
        setBackendError(display);
      }
    },
    [setBackendError],
  );

  const handleWorldSnapshot = useCallback((snapshot: any) => {
    if (
      snapshot &&
      typeof snapshot.width === "number" &&
      typeof snapshot.height === "number"
    ) {
      void snapshot;
    }
    setWorldSnapshot(snapshot as any); // preserve palette + tiles2D
  }, []);

  // 輪詢 agent summary (提供 prev/next & 快速補齊資料)
  useEffect(() => {
    let cancelled = false;
    const load = () => {
      fetch(`${API_BASE}/agent/`)
        .then((r) => r.json())
        .then((js) => {
          if (cancelled) return;
          const list: AgentSummary[] = Array.isArray(js?.data) ? js.data : [];
          setAgentsList(list);
          // 若當前選取 agent 只有 ID 變更但缺少 name，補齊
          setSelectedAgent((curr) => {
            if (!curr) return curr;
            const match = list.find(
              (a: AgentSummary) => a.user_id === curr.user_id,
            );
            if (!match) return curr; // 交由後續切換處理
            // 若需要補齊 name/age/action_state
            if (
              curr.name !== match.name ||
              curr.age !== match.age ||
              curr.action_state !== match.action_state
            ) {
              return {
                ...curr,
                name: match.name,
                age: match.age,
                action_state: match.action_state,
              };
            }
            return curr;
          });
        })
        .catch(() => {});
    };
    load();
    const timer = setInterval(load, 12000);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [API_BASE]);

  const handleInspectorOverlayUpdate = useCallback(
    (payload: InspectorOverlaySnapshot | null) => {
      debugPanelRef.current?.updateOverlay(payload);
    },
    [],
  );

  const handleOpenAgentsWindow = useCallback(() => {
    setShowAgentsWindow(true);
    setShowAgentInfoWindow(false);
  }, []);

  const handleOpenRelationshipWeb = useCallback(() => {
    setShowRelationshipWeb(true);
  }, []);

  const handleOpenConversationsWindow = useCallback(() => {
    setShowConversationsWindow(true);
  }, []);

  // State for initial conversation selection when opening from toast
  const [initialConversationId, setInitialConversationId] = useState<number | null>(null);

  // Handle clicking on conversation toast notification
  const handleConversationToastClick = useCallback((conversationId: number) => {
    setInitialConversationId(conversationId);
    setShowConversationsWindow(true);
  }, []);

  // Reset initial conversation ID when window closes
  const handleCloseConversationsWindow = useCallback(() => {
    setShowConversationsWindow(false);
    setInitialConversationId(null);
  }, []);

  // Use conversations hook for toast notifications
  const { latestEvent: conversationEvent, latestRelationshipEvent } = useConversations({
    apiBase: API_BASE,
    enableWebSocket: true,
  });

  const handleSelectAgent = useCallback((ag: AgentSummary) => {
    // Close agents window first to avoid z-index conflicts
    setShowAgentsWindow(false);
    setSelectedAgent(ag);
    setShowAgentInfoWindow(true);
    setRecencyMap((prev) => ({ ...prev, [ag.user_id]: Date.now() }));
  }, []);

  // Handle agent click from WorldView (convert AgentRenderState to AgentSummary)
  const handleAgentClick = useCallback(
    (agent: AgentRenderState) => {
      const summary: AgentSummary = {
        user_id: agent.id,
        name: agent.name,
        age: agent.age,
        action_state: agent.action_state,
      };
      handleSelectAgent(summary);
    },
    [handleSelectAgent],
  );

  // Relationship web node click -> open agent info window
  useEffect(() => {
    const handler = (event: Event) => {
      if (!isRelationshipWebNodeClickEvent(event)) {
        return;
      }
      const detail = event.detail ?? {};
      const id =
        typeof detail.user_id === "number" ? detail.user_id : undefined;
      if (id === undefined) return;

      // Close relationship web first to avoid z-index conflicts
      setShowRelationshipWeb(false);

      const ag = agentsList.find((a) => a.user_id === id);
      if (ag) {
        handleSelectAgent(ag);
      } else {
        setSelectedAgent({
          user_id: id,
          name: `Agent ${id}`,
          age: undefined,
          action_state: "",
        });
        setShowAgentInfoWindow(true);
      }
      if (detail.tab === "relationship") {
        // 延遲設定 activeTab 需要透過自訂事件傳給 AgentInfoWindow (簡單做法: 全域 flag)
        setTimeout(() => {
          window.dispatchEvent(
            new CustomEvent("agent-info-force-tab", {
              detail: { tab: "relationship" },
            }),
          );
        }, 30);
      }
    };
    window.addEventListener("relationship-web-node-click", handler);
    return () =>
      window.removeEventListener("relationship-web-node-click", handler);
  }, [agentsList, handleSelectAgent]);

  const orderedAgentIds = useCallback(() => {
    // 以 agentsList 的原始順序 (可視需求改為名字排序) 暫定使用列表順序
    return agentsList.map((a) => a.user_id);
  }, [agentsList]);

  const gotoRelativeAgent = useCallback(
    (currentId: number, delta: number) => {
      const ids = orderedAgentIds();
      if (!ids.length) return;
      const idx = ids.indexOf(currentId);
      if (idx === -1) return; // 尚未在列表
      const nextIdx = (idx + delta + ids.length) % ids.length;
      const targetId = ids[nextIdx];
      const match = agentsList.find((a) => a.user_id === targetId);
      if (match) {
        handleSelectAgent(match);
      } else {
        // fallback minimal
        setSelectedAgent({
          user_id: targetId,
          name: `Agent ${targetId}`,
          age: undefined,
          action_state: "",
        });
        setShowAgentInfoWindow(true);
      }
      setTrackingAgentId(null);
    },
    [agentsList, orderedAgentIds, handleSelectAgent],
  );

  // 解除鎖定: 連續 3 次方向/移動鍵輸入解除 tracking
  useEffect(() => {
    if (!cameraLocked || trackingAgentId == null) return;
    let activeDir: string | null = null;
    let startTime = 0;
    let unlocking = false;
    const dirOf = (k: string): string | null => {
      if (["ArrowUp", "w", "W"].includes(k)) return "up";
      if (["ArrowDown", "s", "S"].includes(k)) return "down";
      if (["ArrowLeft", "a", "A"].includes(k)) return "left";
      if (["ArrowRight", "d", "D"].includes(k)) return "right";
      return null;
    };
    const keydown = (e: KeyboardEvent) => {
      const dir = dirOf(e.key);
      if (!dir) return;
      if (e.shiftKey) {
        // Shift + 方向立即解鎖
        setCameraLocked(false);
        setTrackingAgentId(null);
        return;
      }
      if (activeDir && dir !== activeDir) {
        activeDir = dir;
        startTime = performance.now();
        return;
      }
      if (!activeDir) {
        activeDir = dir;
        startTime = performance.now();
      }
    };
    const keyup = (e: KeyboardEvent) => {
      const dir = dirOf(e.key);
      if (!dir) return;
      if (dir === activeDir) {
        const duration = performance.now() - startTime;
        if (duration >= 900 && !unlocking) {
          unlocking = true;
          setCameraLocked(false);
          setTrackingAgentId(null);
        }
        activeDir = null;
      }
    };
    window.addEventListener("keydown", keydown);
    window.addEventListener("keyup", keyup);
    return () => {
      window.removeEventListener("keydown", keydown);
      window.removeEventListener("keyup", keyup);
    };
  }, [cameraLocked, trackingAgentId]);

  const handleToggleWorldPause = useCallback(() => {
    void applyPauseState(!worldPaused);
  }, [applyPauseState, worldPaused]);

  useEffect(() => {
    if (trackingAgentId == null) {
      setTrackingPathDebug(null);
      return;
    }

    let cancelled = false;

    const toCoord = (value: unknown): [number, number] | null => {
      if (!Array.isArray(value) || value.length < 2) return null;
      const x = Number(value[0]);
      const y = Number(value[1]);
      if (!Number.isFinite(x) || !Number.isFinite(y)) return null;
      return [x, y];
    };

    const loadTrackingPath = async () => {
      try {
        const resp = await fetch(`${API_BASE}/agent/${trackingAgentId}/movement/path`);
        if (!resp.ok || cancelled) return;
        const js = await resp.json();
        if (cancelled) return;

        const data = js?.data ?? {};
        const rawPath = Array.isArray(data.movement_path) ? data.movement_path : [];
        const movementPath = rawPath
          .map((step: unknown) => toCoord(step))
          .filter((step: [number, number] | null): step is [number, number] => step !== null);
        const currentPosition = toCoord(data.current_position);
        const pathIndex = typeof data.path_index === "number" ? data.path_index : null;
        const targetPosition = toCoord(data.target_position);

        setTrackingPathDebug({
          movementPath,
          currentPosition,
          pathIndex,
          targetPosition,
        });
      } catch {
        // Keep last value for debugging continuity when a poll fails.
      }
    };

    void loadTrackingPath();
    const timer = window.setInterval(() => {
      void loadTrackingPath();
    }, 50);

    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [API_BASE, trackingAgentId]);

  const normalizeWeather = (value: string | null): WeatherType => {
    if (!value) return undefined;
    const canonical = value
      .trim()
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, "_")
      .replace(/_{2,}/g, "_")
      .replace(/^_|_$/g, "");
    const map: Record<string, WeatherType> = {
      sunny: "sunny",
      clear: "sunny",
      clear_day: "sunny",
      daylight: "sunny",
      cloudy: "cloudy",
      overcast: "cloudy",
      rainy: "rainy",
      rain: "rainy",
      showers: "rainy",
      windy: "windy",
      breezy: "windy",
      gusty: "windy",
      clear_night: "clear_night",
      night_clear: "clear_night",
      clear_midnight: "clear_night",
    };
    return map[canonical] ?? undefined;
  };

  const WeatherSlot: React.FC<{ weather: string | null }> = ({ weather }) => {
    const normalized = normalizeWeather(weather);
    if (!normalized) {
      return <div style={{ fontSize: 10, opacity: 0.6 }}>--</div>;
    }
    return (
      <WeatherIconFactory key={normalized} weather={normalized} size={36} />
    );
  };

  return (
    <div style={{ width: "100vw", height: "100vh", margin: 0, padding: 0 }}>
      {/* High-performance Canvas Camera System */}
      {gridData && worldSnapshot && (
        <WorldView
          snapshot={worldSnapshot}
          facilities={facilities}
          agents={renderedAgents}
          trackedMovementPath={trackingPathDebug?.movementPath ?? null}
          trackedCurrentPosition={trackingPathDebug?.currentPosition ?? null}
          trackedPathIndex={trackingPathDebug?.pathIndex ?? null}
          trackedDestination={trackingPathDebug?.targetPosition ?? null}
          showTrackingGuide={showTrackingGuide}
          showPathGuide={showPathGuide}
          showInspector={showInspector}
          onInspectorOverlay={handleInspectorOverlayUpdate}
          onStats={setStats}
          onAgentClick={handleAgentClick}
          trackingAgentId={trackingAgentId}
          cameraLocked={cameraLocked}
          centerOnAgentId={centerOnAgentId}
          onCenterComplete={() => setCenterOnAgentId(null)}
        />
      )}
      {(showDebugPanel || fullscreenMode) && (
        <DebugPanel
          ref={debugPanelRef}
          stats={stats}
          showInspector={showInspector}
          onToggleInspector={toggleInspector}
          hoverInfo={null}
          mousePos={null}
          canvasWidth={undefined}
          canvasHeight={undefined}
          topOffset={debugPanelTopOffset}
          dayCycle={dayCycle}
          hideStatsPanel={!showDebugPanel || fullscreenMode}
        />
      )}
      {!fullscreenMode && (
        <TopActionBar
          top={overlayButtonBarTop}
          buttonSize={overlayButtonSize}
          buttonGap={overlayButtonGap}
          onOpenSettings={openSettingsWindow}
          onOpenAgents={handleOpenAgentsWindow}
          onOpenRelationship={handleOpenRelationshipWeb}
          onOpenConversations={handleOpenConversationsWindow}
          onOpenSaveLoad={() => setShowSaveLoadWindow(true)}
          pauseUpdating={pauseUpdating}
        />
      )}
      <SettingsWindow
        open={settingsWindowOpen}
        onClose={closeSettingsWindow}
        showDebugPanel={showDebugPanel}
        onToggleDebugPanel={toggleDebugPanel}
        showNotifications={showNotifications}
        onToggleNotifications={toggleNotifications}
        showTrackingGuide={showTrackingGuide}
        onToggleTrackingGuide={toggleTrackingGuide}
        showPathGuide={showPathGuide}
        onTogglePathGuide={togglePathGuide}
      />
      {/* World Time floating panel (separate) */}
      {!fullscreenMode && (
        <div
          style={{
            position: "absolute",
            top: 12,
            right: 12,
            width: 260,
            background: "#0b5d33",
            borderRadius: 10,
            padding: "10px 10px 8px",
            boxShadow: "0 2px 6px rgba(0,0,0,0.35)",
            color: "#eafff1",
            fontFamily: "monospace",
            fontSize: 13,
          }}
        >
          <div
            style={{
              background: "#063d22",
              padding: "6px 10px 8px",
              borderRadius: 6,
              fontWeight: 600,
              letterSpacing: 0.5,
              display: "flex",
              alignItems: "center",
              gap: 10,
            }}
          >
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                flex: 1,
                minWidth: 0,
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                }}
              >
                <span>World Time</span>
                <span style={{ fontWeight: 400, fontSize: 12 }}>
                  {worldTime || "-"}
                </span>
              </div>
            </div>
            <div
              style={{
                width: 1,
                alignSelf: "stretch",
                background: "rgba(255,255,255,0.45)",
              }}
            />
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                justifyContent: "center",
                width: 70,
              }}
            >
              <span
                style={{
                  fontSize: 10,
                  fontWeight: 500,
                  letterSpacing: 0.5,
                  opacity: 0.8,
                  marginBottom: 2,
                }}
              >
                Weather
              </span>
              <WeatherSlot weather={weather} />
              <span
                style={{
                  marginTop: 4,
                  fontSize: 10,
                  textTransform: "capitalize",
                  opacity: 0.85,
                }}
              >
                {weather ? weather.replace(/_/g, " ") : "--"}
              </span>
            </div>
          </div>
          <div
            style={{
              marginTop: 2,
              padding: "0 5px",
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
            }}
          >
            <span
              style={{
                fontSize: 11,
                letterSpacing: 0.6,
                textTransform: "uppercase",
                opacity: 0.8,
              }}
            >
              Simulation
            </span>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <span style={{ fontSize: 11, fontWeight: 500, opacity: 0.85 }}>
                {worldPaused ? "Paused" : "Running"}
              </span>
              <button
                type="button"
                onClick={handleToggleWorldPause}
                disabled={pauseUpdating}
                aria-label={
                  worldPaused
                    ? "Resume world simulation"
                    : "Pause world simulation"
                }
                aria-pressed={worldPaused}
                aria-disabled={pauseUpdating}
                style={{
                  width: 28,
                  height: 28,
                  borderRadius: 6,
                  border: "1.5px solid #fff",
                  background: "transparent",
                  cursor: pauseUpdating ? "not-allowed" : "pointer",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  opacity: pauseUpdating ? 0.5 : 1,
                  padding: 0,
                }}
              >
                {worldPaused ? (
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="#fff">
                    <polygon points="6,3 20,12 6,21" />
                  </svg>
                ) : (
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="#fff">
                    <rect x="5" y="3" width="5" height="18" rx="1" />
                    <rect x="14" y="3" width="5" height="18" rx="1" />
                  </svg>
                )}
              </button>
            </div>
          </div>
        </div>
      )}

      <AgentsListWindow
        apiBase={API_BASE}
        open={showAgentsWindow}
        onClose={() => setShowAgentsWindow(false)}
        onSelectAgent={handleSelectAgent}
        recencyMap={recencyMap}
      />
      {backendError && (
        <div
          style={{
            position: "absolute",
            top: "50%",
            left: "50%",
            transform: "translate(-50%, -50%)",
            background: "rgba(120,0,0,0.85)",
            color: "#fff",
            padding: "18px 28px",
            borderRadius: 12,
            fontFamily: "system-ui, sans-serif",
            fontSize: 18,
            fontWeight: 600,
            boxShadow: "0 4px 10px rgba(0,0,0,0.4)",
            // Keep below modal windows like AgentInfoWindow (zIndex ~231)
            zIndex: 150,
          }}
        >
          {backendError}
          <div
            style={{
              marginTop: 8,
              fontSize: 13,
              fontWeight: 400,
              opacity: 0.85,
            }}
          >
            Trying to reconnect... refresh page if persists.
          </div>
        </div>
      )}

      <ErrorBoundary>
        <AgentInfoWindow
          agent={
            selectedAgent
              ? {
                  id: selectedAgent.user_id,
                  name: selectedAgent.name,
                  age: selectedAgent.age,
                  action_state: selectedAgent.action_state,
                }
              : null
          }
          open={showAgentInfoWindow}
          onClose={() => {
            setShowAgentInfoWindow(false); /* 不清除 tracking 以維持鎖定 */
          }}
          onReturn={() => {
            setShowAgentInfoWindow(false);
            setShowAgentsWindow(true); /* 保留 tracking */
          }}
          onCenter={(ag) => {
            // Center on agent without locking camera
            setCenterOnAgentId(ag.id);
          }}
          onToggleTrack={(ag) => {
            setTrackingAgentId((prev) => {
              const next = prev === ag.id ? null : ag.id;
              setCameraLocked(next != null);
              return next;
            });
          }}
          trackingId={trackingAgentId}
          onPrevAgent={(currentId) => gotoRelativeAgent(currentId, -1)}
          onNextAgent={(currentId) => gotoRelativeAgent(currentId, +1)}
          apiBase={API_BASE}
          onOpenRelationshipWeb={(agentId) => {
            setShowRelationshipWeb(true);
            setRelationshipWebFocusId(agentId);
            setTimeout(() => {
              const evt = new CustomEvent("relationship-web-focus-agent", {
                detail: { user_id: agentId },
              });
              window.dispatchEvent(evt);
            }, 300);
          }}
        />
      </ErrorBoundary>

      {/* Hidden Grid Data Provider */}
      <div style={{ display: "none" }}>
        <GridDataProvider
          apiBase={API_BASE}
          cellSize={DEFAULT_CELL_SIZE}
          onGridReady={handleGridReady}
          onSnapshot={handleWorldSnapshot}
          onLoadStatus={handleWorldLoadStatus}
          onFacilitiesReady={setFacilities}
        />
      </div>
      {cameraLocked &&
        trackingAgentId != null &&
        (() => {
          const tracked =
            agentsList.find((a) => a.user_id === trackingAgentId) ||
            selectedAgent;
          return (
            <div
              style={{
                position: "absolute",
                left: 12,
                bottom: 12,
                background: "rgba(10,20,35,0.78)",
                border: "1px solid rgba(255,255,255,0.28)",
                color: "#d9edff",
                padding: "10px 14px",
                borderRadius: 12,
                fontSize: 12,
                fontFamily: "system-ui, sans-serif",
                letterSpacing: 0.4,
                display: "flex",
                flexDirection: "column",
                gap: 6,
                maxWidth: 320,
              }}
            >
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: 14,
                }}
              >
                <span style={{ fontWeight: 600, fontSize: 13 }}>
                  Tracking: {tracked?.name || `Agent ${trackingAgentId}`}
                </span>
                <button
                  onClick={() => {
                    setCameraLocked(false);
                    setTrackingAgentId(null);
                  }}
                  style={{
                    background: "rgba(255,255,255,0.15)",
                    border: "1px solid rgba(255,255,255,0.35)",
                    color: "#fff",
                    fontSize: 11,
                    padding: "4px 8px",
                    borderRadius: 6,
                    cursor: "pointer",
                  }}
                >
                  Stop
                </button>
              </div>
              <div style={{ fontSize: 11, opacity: 0.65, lineHeight: 1.4 }}>
                Camera fully locked (no move / zoom). Long press direction
                (≥900ms) or Shift + direction to unlock.
              </div>
            </div>
          );
        })()}
      {/* Design Mode System - Removed */}

      {/* Relationship Web overlay window */}
      {showRelationshipWeb && (
        <React.Suspense fallback={null}>
          {/* direct import to avoid code split complexity */}
          {/** We import lazily at top-level could be future optimization. */}
          <RelationshipWebWindow
            open={showRelationshipWeb}
            apiBase={API_BASE}
            onClose={() => setShowRelationshipWeb(false)}
            focusAgentId={relationshipWebFocusId}
          />
        </React.Suspense>
      )}

      {/* Save / Load overlay window */}
      {showSaveLoadWindow && (
        <SaveLoadWindow
          open={showSaveLoadWindow}
          apiBase={API_BASE}
          onClose={() => setShowSaveLoadWindow(false)}
          onLoaded={() => setShowSaveLoadWindow(false)}
        />
      )}

      {/* Conversations overlay window */}
      {showConversationsWindow && (
        <ConversationsWindow
          open={showConversationsWindow}
          apiBase={API_BASE}
          onClose={handleCloseConversationsWindow}
          initialConversationId={initialConversationId}
        />
      )}

      {/* Relationship update toast notification (above conversation toast) */}
      <RelationshipUpdateToast
        event={latestRelationshipEvent}
        duration={7000}
        enabled={showNotifications}
      />

      {/* Conversation toast notification */}
      <ConversationToast
        event={conversationEvent}
        duration={7000}
        onClick={handleConversationToastClick}
        enabled={showNotifications}
      />
    </div>
  );
}
