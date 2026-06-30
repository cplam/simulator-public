import React from "react";

export type WeatherType =
  | "sunny"
  | "rainy"
  | "cloudy"
  | "windy"
  | "clear_night"
  | undefined
  | null;

/*
  Pure CSS white geometric icons:
  - sunny: circle + 8 triangles (rays)
  - rainy: cloud (two circles + base) with 3 raindrop rectangles
  - cloudy: larger cloud (three circles + base)
  - windy: 3 horizontal swirl lines made from rounded divs with right-side gaps
*/

export const WeatherIcon: React.FC<{ weather: WeatherType; size?: number }> = ({
  weather,
  size = 34,
}) => {
  if (!weather) return null;
  return <WeatherIconFactory weather={weather} size={size} />;
};

/* Inline styles inserted via a style tag once. */
let injected = false;
if (!injected && typeof document !== "undefined") {
  const style = document.createElement("style");
  style.innerHTML = `
  .weather-icon {
    position: relative;
    width: var(--wsize, 36px);
    height: var(--wsize, 36px);
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    color: #fff;
  }
  .weather-icon * {
    box-sizing: border-box;
  }
  .weather-icon .layer {
    position: absolute;
    display: block;
  }

  /* Sunny */
  .weather-sunny {
    animation: sun-spin 18s linear infinite;
    filter: drop-shadow(0 0 calc(var(--wsize)*0.2) rgba(255, 210, 96, 0.55));
  }
  .weather-sunny .sun-core {
    width: calc(var(--wsize)*0.42);
    height: calc(var(--wsize)*0.42);
    left: calc(50% - var(--wsize)*0.21);
    top: calc(50% - var(--wsize)*0.21);
    border-radius: 50%;
    background: radial-gradient(circle at 32% 32%, #fff7d3 0%, #ffd661 55%, #f7a500 100%);
    box-shadow: 0 0 calc(var(--wsize)*0.24) rgba(255, 205, 86, 0.55);
    animation: sun-core-pulse 5.6s ease-in-out infinite;
  }
  .weather-sunny .sun-ray {
    width: calc(var(--wsize)*0.12);
    height: calc(var(--wsize)*0.4);
    left: calc(50% - var(--wsize)*0.06);
    top: 50%;
    border-radius: calc(var(--wsize)*0.08);
    background: linear-gradient(180deg, rgba(255,255,255,0.98) 0%, rgba(255,179,28,0.68) 100%);
    transform-origin: 50% 0;
    transform: rotate(var(--angle));
    opacity: 0.8;
    animation: sun-ray-pulse 4.4s ease-in-out infinite;
    animation-delay: var(--delay, 0s);
  }
  .weather-sunny .sun-ray.is-short {
    height: calc(var(--wsize)*0.32);
    opacity: 0.65;
  }
  @keyframes sun-spin {
    from { transform: rotate(0deg); }
    to { transform: rotate(360deg); }
  }
  @keyframes sun-core-pulse {
    0%, 100% { transform: scale(1); }
    50% { transform: scale(1.06); }
  }
  @keyframes sun-ray-pulse {
    0%, 100% { opacity: 0.55; }
    50% { opacity: 1; }
  }

  /* Cloudy */
  .weather-cloudy {
    filter: drop-shadow(0 6px calc(var(--wsize)*0.18) rgba(0, 0, 0, 0.35));
  }
  .weather-cloudy .cloud {
    border-radius: 50%;
    background: linear-gradient(180deg, rgba(255,255,255,0.96) 0%, rgba(210,226,240,0.95) 100%);
  }
  .weather-cloudy .cloud-base {
    width: calc(var(--wsize)*0.86);
    height: calc(var(--wsize)*0.32);
    background: linear-gradient(180deg, rgba(230,240,255,0.92), rgba(199,219,238,0.9));
    border-radius: calc(var(--wsize)*0.26);
    bottom: calc(var(--wsize)*0.14);
    left: calc(var(--wsize)*0.07);
  }
  .weather-cloudy .cloud-large {
    width: calc(var(--wsize)*0.62);
    height: calc(var(--wsize)*0.46);
    top: calc(var(--wsize)*0.18);
    left: calc(var(--wsize)*0.05);
  }
  .weather-cloudy .cloud-mid {
    width: calc(var(--wsize)*0.54);
    height: calc(var(--wsize)*0.42);
    top: calc(var(--wsize)*0.1);
    left: calc(var(--wsize)*0.28);
  }
  .weather-cloudy .cloud-small {
    width: calc(var(--wsize)*0.38);
    height: calc(var(--wsize)*0.3);
    top: calc(var(--wsize)*0.28);
    left: calc(var(--wsize)*0.5);
  }
  .weather-cloudy .cloud,
  .weather-cloudy .cloud-base {
    animation: cloud-drift 9.5s ease-in-out infinite;
  }
  .weather-cloudy .cloud-mid { animation-delay: 0.6s; }
  .weather-cloudy .cloud-small { animation-delay: 1.2s; }
  @keyframes cloud-drift {
    0%, 100% { transform: translateX(0); }
    50% { transform: translateX(calc(var(--wsize)*0.06)); }
  }

  /* Rainy – SVG cloud + drops */
  .weather-rainy {
    filter: drop-shadow(0 4px calc(var(--wsize)*0.12) rgba(0, 0, 0, 0.25));
  }
  .weather-rainy svg {
    width: 100%;
    height: 100%;
    overflow: visible;
  }
  .weather-rainy .rain-cloud {
    fill: url(#rain-cloud-grad);
  }

  /* Wind */
  .weather-windy {
    filter: drop-shadow(0 2px calc(var(--wsize)*0.1) rgba(180, 220, 255, 0.3));
  }
  .weather-windy svg {
    width: 100%;
    height: 100%;
    overflow: visible;
  }
  .weather-windy .wind-line {
    fill: none;
    stroke-linecap: round;
  }
  .weather-windy .wl1 {
    stroke: rgba(255,255,255,0.95);
    stroke-width: 4.2;
    animation: wind-flow1 2.6s ease-in-out infinite;
  }
  .weather-windy .wl2 {
    stroke: rgba(255,255,255,0.85);
    stroke-width: 4.8;
    animation: wind-flow2 3s ease-in-out infinite;
  }
  .weather-windy .wl3 {
    stroke: rgba(255,255,255,0.72);
    stroke-width: 3.6;
    animation: wind-flow3 2.8s ease-in-out infinite;
  }
  @keyframes wind-flow1 {
    0%, 100% { transform: translateX(-3%); opacity: 0.75; }
    50% { transform: translateX(5%); opacity: 1; }
  }
  @keyframes wind-flow2 {
    0%, 100% { transform: translateX(-2%); opacity: 0.7; }
    50% { transform: translateX(4%); opacity: 1; }
  }
  @keyframes wind-flow3 {
    0%, 100% { transform: translateX(-4%); opacity: 0.65; }
    50% { transform: translateX(3%); opacity: 1; }
  }

  /* Clear night retains previous styling */
  .weather-clear_night { position: relative; }
  .weather-clear_night .moon {
    position:absolute;
    width:62%;
    height:62%;
    top:19%;
    left:21%;
    border-radius:50%;
    background:radial-gradient(circle at 32% 32%, rgba(255,255,255,0.98) 0%, rgba(255,255,255,0.98) 58%, rgba(255,255,255,0.78) 70%, rgba(255,255,255,0.1) 88%, rgba(255,255,255,0) 100%);
    box-shadow:0 0 10px rgba(255,255,255,0.55);
    overflow:hidden;
  }
  .weather-clear_night .moon::after {
    content:'';
    position:absolute;
    width:78%;
    height:78%;
    top:10%;
    left:32%;
    border-radius:50%;
    background:rgba(8,16,34,0.95);
    box-shadow:-2px 0 6px rgba(8,16,34,0.75);
  }
  .weather-clear_night .star {
    position:absolute;
    width:12%;
    height:12%;
    background:#fff;
    top:18%;
    left:68%;
    transform:rotate(45deg);
    border-radius:2px;
    box-shadow:0 0 4px rgba(255,255,255,0.4);
  }
  .weather-clear_night .star::after {
    content:'';
    position:absolute;
    width:100%;
    height:100%;
    top:0;
    left:0;
    transform:rotate(45deg);
    background:#fff;
    border-radius:2px;
  }
  .weather-clear_night .star.s2 { top:48%; left:76%; width:9%; height:9%; opacity:0.9; }
  .weather-clear_night .star.s3 { top:34%; left:58%; width:8%; height:8%; opacity:0.75; }
  .weather-clear_night { animation: twinkle 6s ease-in-out infinite; }
  @keyframes twinkle { 0%,100% { filter:brightness(1);} 50% { filter:brightness(1.2);} }
  `;
  document.head.appendChild(style);
  injected = true;
}

export const WeatherIconFactory: React.FC<{
  weather: WeatherType;
  size?: number;
}> = ({ weather, size }) => {
  if (!weather) return null;
  if (weather === "sunny") {
    const rays = Array.from({ length: 12 });
    return (
      <div
        className="weather-icon weather-sunny"
        style={{ ["--wsize" as any]: (size || 34) + "px" }}
      >
        <span className="layer sun-core" />
        {rays.map((_, i) => (
          <span
            key={i}
            className={`layer sun-ray${i % 2 === 1 ? " is-short" : ""}`}
            style={{
              ["--angle" as any]: `${i * 30}deg`,
              ["--delay" as any]: `${(i % 3) * 0.25}s`,
            }}
          />
        ))}
      </div>
    );
  }
  if (weather === "rainy") {
    const drops = [
      { x: 22, cy: 72 },
      { x: 38, cy: 80 },
      { x: 54, cy: 74 },
      { x: 70, cy: 82 },
      { x: 30, cy: 78 },
      { x: 62, cy: 70 },
      { x: 26, cy: 88 },
      { x: 42, cy: 92 },
      { x: 58, cy: 86 },
      { x: 74, cy: 94 },
      { x: 34, cy: 90 },
      { x: 66, cy: 84 },
    ];
    return (
      <div
        className="weather-icon weather-rainy"
        style={{ ["--wsize" as any]: (size || 34) + "px" }}
      >
        <svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
          <defs>
            <linearGradient id="rain-cloud-grad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#b0bec5" stopOpacity="0.95" />
              <stop offset="100%" stopColor="#78909c" stopOpacity="0.92" />
            </linearGradient>
            <linearGradient id="rain-drop-grad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#90caf9" stopOpacity="0.95" />
              <stop offset="60%" stopColor="#42a5f5" stopOpacity="0.9" />
              <stop offset="100%" stopColor="#1e88e5" stopOpacity="0" />
            </linearGradient>
          </defs>
          {/* Cloud body */}
          <path
            className="rain-cloud"
            d="M 15 52 Q 15 34, 32 31 Q 35 16, 52 16 Q 70 16, 73 34 Q 88 34, 88 50 Q 88 62, 76 62 L 22 62 Q 10 62, 10 50 Z"
          />
          {/* Static rain drops below the cloud */}
          {drops.map((d, i) => (
            <ellipse
              key={i}
              cx={d.x}
              cy={d.cy}
              rx={2.2}
              ry={6}
              fill="url(#rain-drop-grad)"
              opacity="0.9"
            />
          ))}
        </svg>
      </div>
    );
  }
  if (weather === "cloudy")
    return (
      <div
        className="weather-icon weather-cloudy"
        style={{ ["--wsize" as any]: (size || 34) + "px" }}
      >
        <span className="layer cloud cloud-large" />
        <span className="layer cloud cloud-mid" />
        <span className="layer cloud cloud-small" />
        <span className="layer cloud-base" />
      </div>
    );
  if (weather === "windy") {
    return (
      <div
        className="weather-icon weather-windy"
        style={{ ["--wsize" as any]: (size || 34) + "px" }}
      >
        <svg viewBox="0 0 100 100" xmlns="http://www.w3.org/2000/svg">
          {/* Top line – curves right then curls up */}
          <path
            className="wind-line wl1"
            d="M 8 30 L 52 30 C 60 30, 66 24, 63 18 C 60 13, 54 15, 55 19"
          />
          {/* Middle line – longest, curls up */}
          <path
            className="wind-line wl2"
            d="M 5 52 L 68 52 C 77 52, 85 45, 82 38 C 79 33, 72 35, 73 40"
          />
          {/* Bottom line – curls down for variety */}
          <path
            className="wind-line wl3"
            d="M 14 74 L 50 74 C 57 74, 62 80, 59 85 C 56 89, 50 87, 51 83"
          />
        </svg>
      </div>
    );
  }
  if (weather === "clear_night")
    return (
      <div
        className="weather-icon weather-clear_night"
        style={{ ["--wsize" as any]: (size || 34) + "px" }}
      >
        <div className="moon" />
        <div className="star s1" />
        <div className="star s2" />
        <div className="star s3" />
      </div>
    );
  return null;
};
