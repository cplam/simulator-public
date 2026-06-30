import React from "react";

interface EmptyConversationsProps {
  message?: string;
  subtext?: string;
}

export const EmptyConversations: React.FC<EmptyConversationsProps> = ({
  message = "No conversations yet",
  subtext = "Conversations will appear here as agents interact",
}) => {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        height: "100%",
        minHeight: 200,
        padding: 24,
        color: "rgba(255, 255, 255, 0.5)",
        fontFamily: "system-ui, sans-serif",
        textAlign: "center",
      }}
    >
      {/* Chat bubble icon */}
      <svg
        width="64"
        height="64"
        viewBox="0 0 24 24"
        fill="none"
        style={{ marginBottom: 16, opacity: 0.4 }}
      >
        <path
          d="M21 11.5C21 16.75 16.75 21 11.5 21C9.81 21 8.21 20.58 6.8 19.83L3 21L4.17 17.2C3.42 15.79 3 14.19 3 12.5C3 7.25 7.25 3 12.5 3C17.75 3 22 7.25 22 12.5"
          stroke="rgba(255, 255, 255, 0.5)"
          strokeWidth="1.5"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M8 10.5H16"
          stroke="rgba(255, 255, 255, 0.4)"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
        <path
          d="M8 14H12"
          stroke="rgba(255, 255, 255, 0.4)"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
      </svg>
      <div
        style={{
          fontSize: 15,
          fontWeight: 600,
          marginBottom: 6,
          color: "rgba(255, 255, 255, 0.6)",
        }}
      >
        {message}
      </div>
      <div
        style={{
          fontSize: 12,
          lineHeight: 1.5,
          maxWidth: 220,
          color: "rgba(255, 255, 255, 0.4)",
        }}
      >
        {subtext}
      </div>
    </div>
  );
};
