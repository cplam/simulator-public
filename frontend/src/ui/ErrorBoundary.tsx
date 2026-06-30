import React from "react";

interface ErrorBoundaryState {
  hasError: boolean;
  error?: Error | null;
}

export class ErrorBoundary extends React.Component<React.PropsWithChildren, ErrorBoundaryState> {
  constructor(props: React.PropsWithChildren) {
    super(props);
    this.state = { hasError: false, error: null };
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: React.ErrorInfo): void {
    // Best-effort logging
    // eslint-disable-next-line no-console
    console.error("[ErrorBoundary] Caught error in child tree", error, info);
  }

  render(): React.ReactNode {
    if (this.state.hasError) {
      return (
        <div
          style={{
            position: "absolute",
            left: "50%",
            top: "50%",
            transform: "translate(-50%, -50%)",
            width: 560,
            maxWidth: "90vw",
            background: "rgba(120,0,0,0.85)",
            color: "#fff",
            border: "1px solid rgba(255,255,255,0.35)",
            borderRadius: 12,
            padding: "14px 16px",
            boxShadow: "0 8px 20px rgba(0,0,0,0.45)",
            zIndex: 9999,
            fontFamily: "system-ui, sans-serif",
          }}
        >
          <div style={{ fontWeight: 700, marginBottom: 8 }}>Something went wrong rendering the window.</div>
          <div style={{ fontSize: 12, opacity: 0.9 }}>{String(this.state.error?.message || this.state.error)}</div>
          <div style={{ fontSize: 11, opacity: 0.75, marginTop: 8 }}>
            Please try another tab, or close and re-open the window.
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
