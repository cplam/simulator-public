import React, { useState, useEffect, useRef } from "react";
import { AgentInfoData } from "./types.ts";

interface Message {
  id: string;
  sender: "user" | "agent";
  text: string;
  timestamp: string;
}

// Use relative path to leverage vite proxy configuration (dev) or direct connection (prod)
const API_BASE = import.meta.env.VITE_API_BASE || "/api";

// Set to true to use mock endpoint that doesn't require LLM calls
const USE_MOCK_API = false;

// Global cache for messages per agent
const messageCache = new Map<number, Message[]>();

// Debug logging
const DEBUG = true;
const log = (msg: string, data?: any) => {
  if (DEBUG) {
    console.log(`[InterviewTab] ${msg}`, data || "");
  }
};

export const InterviewTab: React.FC<{ agent: AgentInfoData }> = ({ agent }) => {
  // Key to force re-render when agent changes
  const cacheKey = `agent-${agent.id}`;
  
  // Initialize messages from cache for this specific agent
  const [messages, setMessages] = useState<Message[]>(() => {
    const cached = messageCache.get(agent.id) || [];
    log(`Initializing messages for agent ${agent.id}`, { count: cached.length });
    return [...cached]; // Create new array to avoid reference issues
  });
  
  const [inputText, setInputText] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const previousAgentIdRef = useRef<number>(agent.id);
  const currentAgentIdRef = useRef<number>(agent.id);

  // Update cache whenever messages change, but only for the current agent
  useEffect(() => {
    log(`Saving ${messages.length} messages to cache for agent ${currentAgentIdRef.current}`);
    messageCache.set(currentAgentIdRef.current, messages);
  }, [messages]);

  // When agent changes, save old agent's messages then load new agent's messages
  useEffect(() => {
    if (previousAgentIdRef.current !== agent.id) {
      // First, save current messages to the OLD agent's cache
      log(`Saving ${messages.length} messages for old agent ${previousAgentIdRef.current} before switching`);
      messageCache.set(previousAgentIdRef.current, messages);
      
      log(`Agent changed from ${previousAgentIdRef.current} to ${agent.id}`);
      
      // Then load the NEW agent's cached messages
      const cachedMessages = messageCache.get(agent.id) || [];
      log(`Loading ${cachedMessages.length} messages for agent ${agent.id}`);
      setMessages([...cachedMessages]); // Create new array to force state update
      setInputText(""); // Clear input when switching agents
      setIsLoading(false); // Reset loading state
      
      // Update refs
      previousAgentIdRef.current = agent.id;
      currentAgentIdRef.current = agent.id;
      
      // Scroll to bottom after messages are loaded
      setTimeout(() => scrollToBottom(), 0);
    }
  }, [agent.id]);

  // Auto-scroll to bottom when new messages arrive
  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  const handleSendMessage = async () => {
    if (!inputText.trim() || isLoading) return;

    const userMessage: Message = {
      id: `user-${Date.now()}`,
      sender: "user",
      text: inputText.trim(),
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    log(`User message for agent ${agent.id}:`, userMessage.text);
    setMessages((prev) => [...prev, userMessage]);
    setInputText("");
    setIsLoading(true);

    try {
      const requestBody = { message: userMessage.text };
      // Use mock API endpoint if USE_MOCK_API is true, otherwise use real interview endpoint
      const endpointPath = USE_MOCK_API ? 'interview-mock' : 'interview';
      const url = `${API_BASE}/agent/${agent.id}/${endpointPath}`;
      
      log(`Sending request to ${url}`);
      
      const response = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(requestBody),
      });

      if (!response.ok) {
        const errorText = await response.text();
        log(`API error response:`, { status: response.status, text: errorText });
        throw new Error(`HTTP error! status: ${response.status}, body: ${errorText}`);
      }

      const data = await response.json();
      log(`API response for agent ${agent.id}:`, data);
      
      const agentResponse = data.data?.response || "Sorry, I couldn't process that.";

      const agentMessage: Message = {
        id: `agent-${Date.now()}`,
        sender: "agent",
        text: agentResponse,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };

      setMessages((prev) => [...prev, agentMessage]);
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error);
      log(`Interview error for agent ${agent.id}:`, errorMsg);
      console.error("Failed to send message:", error);
      
      const errorMessage: Message = {
        id: `error-${Date.now()}`,
        sender: "agent",
        text: `Sorry, there was an error processing your message: ${errorMsg}. Please try again.`,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyPress = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  return (
    <div style={{
      display: "flex",
      flexDirection: "column",
      height: "100%",
      backgroundColor: "#1e1e1e",
      fontFamily: "system-ui, -apple-system, sans-serif",
    }}
    key={cacheKey}
    >
      {/* Chat Header */}
      <div style={{
        padding: "12px 16px",
        backgroundColor: "#252526",
        borderBottom: "1px solid #3e3e42",
        display: "flex",
        alignItems: "center",
        gap: "12px",
      }}>
        <div style={{
          width: "40px",
          height: "40px",
          borderRadius: "50%",
          backgroundColor: "#007acc",
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          color: "#fff",
          fontWeight: "600",
          fontSize: "16px",
        }}>
          {agent.name?.charAt(0).toUpperCase() || "A"}
        </div>
        <div>
          <div style={{ fontWeight: "600", fontSize: "16px", color: "#cccccc" }}>
            {agent.name}
          </div>
          <div style={{ fontSize: "13px", color: "#858585" }}>
            {agent.identity || "Agent"}
          </div>
        </div>
      </div>

      {/* Messages Container */}
      <div style={{
        flex: 1,
        overflowY: "auto",
        padding: "20px",
        display: "flex",
        flexDirection: "column",
        gap: "8px",
      }}>
        {messages.length === 0 && (
          <div style={{
            textAlign: "center",
            color: "#858585",
            padding: "40px 20px",
            fontSize: "14px",
          }}>
            Start a conversation with {agent.name}
          </div>
        )}

        {messages.map((msg) => (
          <div
            key={msg.id}
            style={{
              display: "flex",
              justifyContent: msg.sender === "user" ? "flex-end" : "flex-start",
              marginBottom: "4px",
            }}
          >
            <div style={{
              maxWidth: "65%",
              padding: "8px 12px",
              borderRadius: "8px",
              backgroundColor: msg.sender === "user" ? "#0e639c" : "#2d2d30",
              boxShadow: "0 1px 2px rgba(0,0,0,0.3)",
              position: "relative",
            }}>
              <div style={{
                fontSize: "14px",
                color: "#cccccc",
                wordWrap: "break-word",
                whiteSpace: "pre-wrap",
              }}>
                {msg.text}
              </div>
              <div style={{
                fontSize: "11px",
                color: "#858585",
                marginTop: "4px",
                textAlign: "right",
              }}>
                {msg.timestamp}
              </div>
            </div>
          </div>
        ))}

        {isLoading && (
          <div style={{
            display: "flex",
            justifyContent: "flex-start",
            marginBottom: "4px",
          }}>
            <div style={{
              padding: "8px 12px",
              borderRadius: "8px",
              backgroundColor: "#2d2d30",
              boxShadow: "0 1px 2px rgba(0,0,0,0.3)",
            }}>
              <div style={{ fontSize: "14px", color: "#858585" }}>
                Typing...
              </div>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input Area */}
      <div style={{
        padding: "10px",
        backgroundColor: "#1e1e1e",
        borderTop: "1px solid #3e3e42",
      }}>
        <div style={{
          display: "flex",
          gap: "8px",
          backgroundColor: "#2d2d30",
          borderRadius: "8px",
          padding: "8px 12px",
          alignItems: "center",
          border: "1px solid #3e3e42",
        }}>
          <input
            type="text"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            onKeyPress={handleKeyPress}
            placeholder="Type a message..."
            disabled={isLoading}
            style={{
              flex: 1,
              border: "none",
              outline: "none",
              fontSize: "15px",
              backgroundColor: "transparent",
              color: "#cccccc",
            }}
          />
          <button
            onClick={handleSendMessage}
            disabled={!inputText.trim() || isLoading}
            style={{
              padding: "8px 16px",
              backgroundColor: inputText.trim() && !isLoading ? "#007acc" : "#3e3e42",
              color: inputText.trim() && !isLoading ? "#fff" : "#858585",
              border: "none",
              borderRadius: "6px",
              cursor: inputText.trim() && !isLoading ? "pointer" : "not-allowed",
              fontSize: "14px",
              fontWeight: "500",
              transition: "background-color 0.2s",
            }}
            onMouseEnter={(e) => {
              if (inputText.trim() && !isLoading) {
                e.currentTarget.style.backgroundColor = "#005a9e";
              }
            }}
            onMouseLeave={(e) => {
              if (inputText.trim() && !isLoading) {
                e.currentTarget.style.backgroundColor = "#007acc";
              }
            }}
          >
            Send
          </button>
        </div>
      </div>
    </div>
  );
};
