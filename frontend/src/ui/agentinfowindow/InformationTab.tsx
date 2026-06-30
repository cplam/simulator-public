import React from "react";
import { AgentInfoData } from "./types.ts";

interface InformationTabProps {
  agent: AgentInfoData;
  fullProfile: any;
  loadingProfile: boolean;
}

export const InformationTab: React.FC<InformationTabProps> = ({
  agent,
  fullProfile,
  loadingProfile,
}) => {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        <div style={{ fontSize: 14, fontWeight: 600, letterSpacing: 0.5 }}>
          Roles
        </div>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "110px 1fr",
            rowGap: 4,
            columnGap: 12,
            fontSize: 12,
            lineHeight: 1.4,
          }}
        >
          <div style={{ opacity: 0.6 }}>User ID</div>
          <div>{agent.id}</div>
          <div style={{ opacity: 0.6 }}>Name</div>
          <div>{agent.name}</div>
          {agent.age !== undefined && (
            <>
              <div style={{ opacity: 0.6 }}>Age</div>
              <div>{agent.age}</div>
            </>
          )}
          <div style={{ opacity: 0.6 }}>Personality</div>
          <div>
            {loadingProfile && !fullProfile ? (
              "Loading…"
            ) : Array.isArray(fullProfile?.personality) && fullProfile.personality.length ? (
              <ul style={{ margin: 0, paddingLeft: 16 }}>
                {fullProfile.personality.map((p: string, i: number) => (
                  <li key={i}>{p}</li>
                ))}
              </ul>
            ) : typeof fullProfile?.personality === 'string' && fullProfile.personality.trim() ? (
              fullProfile.personality
            ) : (
              "—"
            )}
          </div>
          <div style={{ opacity: 0.6 }}>Identity</div>
          <div>
            {loadingProfile && !fullProfile
              ? "Loading…"
              : fullProfile?.identity || "—"}
          </div>
        </div>
      </div>
      <div style={{ height: 1, background: "rgba(255,255,255,0.12)" }} />
      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        <div style={{ fontSize: 14, fontWeight: 600, letterSpacing: 0.5 }}>
          Current State
        </div>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "110px 1fr",
            rowGap: 4,
            columnGap: 12,
            fontSize: 12,
            lineHeight: 1.4,
          }}
        >
          <div style={{ opacity: 0.6 }}>Venue</div>
          <div>
            {typeof fullProfile?.current_venue === 'object' && fullProfile.current_venue ? (
              `${fullProfile.current_venue.area} - ${fullProfile.current_venue.facility}`
            ) : typeof fullProfile?.current_venue === 'string' ? (
              fullProfile.current_venue
            ) : (
              "—"
            )}
          </div>
          <div style={{ opacity: 0.6 }}>Action State</div>
          <div>{agent.action_state || "—"}</div>
          <div style={{ opacity: 0.6 }}>Position</div>
          <div>
            {fullProfile?.current_position
              ? `${fullProfile.current_position[0]}, ${fullProfile.current_position[1]}`
              : agent.x !== undefined
                ? `${agent.x}, ${agent.y}`
                : "—"}
          </div>
        </div>
      </div>
      <div style={{ height: 1, background: "rgba(255,255,255,0.12)" }} />
      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        <div style={{ fontSize: 14, fontWeight: 600, letterSpacing: 0.5 }}>
          Profile
        </div>
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "110px 1fr",
            rowGap: 4,
            columnGap: 12,
            fontSize: 12,
            lineHeight: 1.4,
          }}
        >
          <div style={{ opacity: 0.6 }}>Hobbies</div>
          <div>
            {Array.isArray(fullProfile?.hobbies) && fullProfile.hobbies.length ? (
              <ul style={{ margin: 0, paddingLeft: 16 }}>
                {fullProfile.hobbies.map((h: string, i: number) => (
                  <li key={i}>{h}</li>
                ))}
              </ul>
            ) : (
              "—"
            )}
          </div>
          <div style={{ opacity: 0.6 }}>Habits</div>
          <div>
            {Array.isArray(fullProfile?.habits) && fullProfile.habits.length ? (
              <ul style={{ margin: 0, paddingLeft: 16 }}>
                {fullProfile.habits.map((h: string, i: number) => (
                  <li key={i}>{h}</li>
                ))}
              </ul>
            ) : (
              "—"
            )}
          </div>
          <div style={{ opacity: 0.6 }}>Goals</div>
          <div>
            {Array.isArray(fullProfile?.goals) && fullProfile.goals.length ? (
              <ul style={{ margin: 0, paddingLeft: 16 }}>
                {fullProfile.goals.map((g: string, i: number) => (
                  <li key={i} style={{ marginBottom: 2 }}>
                    {g}
                  </li>
                ))}
              </ul>
            ) : (
              "—"
            )}
          </div>
        </div>
      </div>
      {loadingProfile && !fullProfile && (
        <div style={{ fontSize: 11, opacity: 0.45 }}>
          Loading full profile...
        </div>
      )}
    </div>
  );
};
