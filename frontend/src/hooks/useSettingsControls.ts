import { useCallback, useState, useEffect } from "react";
import {
  DEFAULT_SHOW_PATH_GUIDE,
  DEFAULT_SHOW_TRACKING_GUIDE,
  DEFAULT_SHOW_DEBUG_PANEL,
  DEFAULT_SHOW_INSPECTOR,
  DEFAULT_SHOW_NOTIFICATIONS,
} from "../types/config";

type SettingsDefaults = {
  initialInspector?: boolean;
  initialDebugPanel?: boolean;
  initialNotifications?: boolean;
  initialTrackingGuide?: boolean;
  initialPathGuide?: boolean;
};

export const useSettingsControls = (defaults: SettingsDefaults = {}) => {
  const {
    initialInspector = DEFAULT_SHOW_INSPECTOR,
    initialDebugPanel = DEFAULT_SHOW_DEBUG_PANEL,
    initialNotifications = DEFAULT_SHOW_NOTIFICATIONS,
    initialTrackingGuide = DEFAULT_SHOW_TRACKING_GUIDE,
    initialPathGuide = DEFAULT_SHOW_PATH_GUIDE,
  } = defaults;

  const [showInspector, setShowInspector] = useState(initialInspector);
  const [showDebugPanel, setShowDebugPanel] = useState(initialDebugPanel);
  const [settingsWindowOpen, setSettingsWindowOpen] = useState(false);
  const [fullscreenMode, setFullscreenMode] = useState(false);
  const [showNotifications, setShowNotifications] = useState(initialNotifications);
  const [showTrackingGuide, setShowTrackingGuide] = useState(
    initialTrackingGuide,
  );
  const [showPathGuide, setShowPathGuide] = useState(
    initialPathGuide,
  );

  const openSettingsWindow = useCallback(() => {
    setSettingsWindowOpen(true);
  }, []);

  const closeSettingsWindow = useCallback(() => {
    setSettingsWindowOpen(false);
  }, []);

  const toggleInspector = useCallback(() => {
    setShowInspector((value) => !value);
  }, []);

  const toggleDebugPanel = useCallback(() => {
    setShowDebugPanel((value) => !value);
  }, []);

  const toggleFullscreenMode = useCallback(() => {
    setFullscreenMode((value) => !value);
  }, []);

  const toggleNotifications = useCallback(() => {
    setShowNotifications((value) => !value);
  }, []);

  const toggleTrackingGuide = useCallback(() => {
    setShowTrackingGuide((value) => !value);
  }, []);

  const togglePathGuide = useCallback(() => {
    setShowPathGuide((value) => !value);
  }, []);

  // Keyboard shortcut: Shift + F to toggle fullscreen mode
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      // Check if target is an input or textarea to avoid interfering with text input
      const target = e.target as HTMLElement;
      if (
        target.tagName === "INPUT" ||
        target.tagName === "TEXTAREA" ||
        target.isContentEditable
      ) {
        return;
      }

      if (e.shiftKey && (e.key === "f" || e.key === "F")) {
        e.preventDefault();
        toggleFullscreenMode();
      }
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [toggleFullscreenMode]);

  return {
    showInspector,
    setShowInspector,
    showDebugPanel,
    setShowDebugPanel,
    settingsWindowOpen,
    openSettingsWindow,
    closeSettingsWindow,
    toggleInspector,
    toggleDebugPanel,
    fullscreenMode,
    setFullscreenMode,
    toggleFullscreenMode,
    showNotifications,
    setShowNotifications,
    toggleNotifications,
    showTrackingGuide,
    setShowTrackingGuide,
    toggleTrackingGuide,
    showPathGuide,
    setShowPathGuide,
    togglePathGuide,
  } as const;
};
