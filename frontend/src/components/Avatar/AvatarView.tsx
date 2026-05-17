import { useMemo, useRef } from "react";
import type { PointerEvent } from "react";

import { useAvatar } from "../../hooks/useAvatar";
import {
  AVATAR_MOTION_LABELS,
  type AvatarMotionState,
  type AvatarRenderStatus
} from "./AvatarState";

export interface AvatarViewProps {
  motion?: AvatarMotionState;
  modelUrl?: string;
  audioElement?: HTMLMediaElement | null;
  audioAnalyzer?: AnalyserNode | null;
  className?: string;
  fixed?: boolean;
}

export function AvatarView({
  audioAnalyzer,
  audioElement,
  className = "",
  fixed = true,
  modelUrl = "/avatar/model.json",
  motion = "idle"
}: AvatarViewProps) {
  const boundsRef = useRef<DOMRect | null>(null);
  const { hostRef, lookAt, snapshot } = useAvatar({
    audioAnalyzer,
    audioElement,
    enabled: true,
    modelUrl,
    motion,
    width: 200,
    height: 200
  });

  const accent = useMemo(() => {
    if (motion === "speaking") return "#00D4AA";
    if (motion === "listening") return "#38BDF8";
    if (motion === "thinking") return "#F59E0B";
    return "#94A3B8";
  }, [motion]);

  const handlePointerMove = (event: PointerEvent<HTMLDivElement>) => {
    boundsRef.current = event.currentTarget.getBoundingClientRect();
    lookAt(event.clientX, event.clientY, boundsRef.current);
  };

  const rootClass = fixed
    ? "fixed bottom-24 right-5 z-30 h-[200px] w-[200px]"
    : "relative h-[200px] w-[200px]";
  const showFallback = snapshot.renderStatus !== "ready";

  return (
    <aside
      aria-label={`智售通数字人-${AVATAR_MOTION_LABELS[motion]}`}
      className={`${rootClass} ${className}`}
      onPointerMove={handlePointerMove}
    >
      <div className="absolute inset-0 rounded-md border border-white/10 bg-[#081523]/80 shadow-2xl shadow-black/45 backdrop-blur-md" />
      <div
        className="absolute -inset-1 rounded-md opacity-45 blur-xl"
        style={{ background: `radial-gradient(circle, ${accent} 0%, transparent 62%)` }}
      />

      <div ref={hostRef} className={`relative h-full w-full ${showFallback ? "opacity-0" : "opacity-100"}`} />

      {showFallback && (
        <FallbackBusinessAvatar
          accent={accent}
          mouthOpen={snapshot.mouthOpen}
          motion={motion}
          renderStatus={snapshot.renderStatus}
        />
      )}

      <div className="absolute bottom-3 left-3 right-3 flex items-center justify-between rounded bg-black/30 px-3 py-2 text-xs text-slate-100">
        <span>{AVATAR_MOTION_LABELS[motion]}</span>
        <span className="flex items-center gap-2">
          <span className="hidden max-w-[82px] truncate text-slate-400 sm:inline">{statusText(snapshot.renderStatus)}</span>
          <span className="h-2 w-2 rounded-full" style={{ backgroundColor: accent }} />
        </span>
      </div>
    </aside>
  );
}

function statusText(status: AvatarRenderStatus) {
  if (status === "ready") return "Live2D";
  if (status === "loading") return "加载中";
  if (status === "fallback") return "卡通";
  if (status === "error") return "异常";
  return "待机";
}

interface FallbackBusinessAvatarProps {
  accent: string;
  motion: AvatarMotionState;
  mouthOpen: number;
  renderStatus: AvatarRenderStatus;
}

function FallbackBusinessAvatar({ accent, motion, mouthOpen, renderStatus }: FallbackBusinessAvatarProps) {
  const active = motion !== "idle";
  const mouthHeight = motion === "speaking" ? 4 + Math.max(mouthOpen, 0.35) * 10 : 3;
  const eyeY = motion === "thinking" ? -2 : motion === "listening" ? 1 : 0;
  const handVisible = motion === "thinking";
  const nodValues = motion === "listening" ? "0 0;0 3;0 0;0 2;0 0" : "0 0;0 -3;0 0";

  return (
    <svg
      aria-hidden="true"
      className="absolute inset-0 h-full w-full"
      role="img"
      viewBox="0 0 200 200"
    >
      <defs>
        <linearGradient id="fallbackHair" x1="36" x2="154" y1="20" y2="128" gradientUnits="userSpaceOnUse">
          <stop stopColor="#263F66" />
          <stop offset="1" stopColor="#111827" />
        </linearGradient>
        <linearGradient id="fallbackSuit" x1="62" x2="145" y1="126" y2="188" gradientUnits="userSpaceOnUse">
          <stop stopColor="#1E3A5F" />
          <stop offset="1" stopColor="#0D1B2A" />
        </linearGradient>
        <filter id="fallbackShadow" x="-20%" y="-20%" width="140%" height="140%">
          <feDropShadow dx="0" dy="10" stdDeviation="8" floodColor="#000000" floodOpacity="0.34" />
        </filter>
      </defs>

      <g filter="url(#fallbackShadow)">
        {active && (
          <animateTransform
            attributeName="transform"
            dur={motion === "listening" ? "2.4s" : "3s"}
            repeatCount="indefinite"
            type="translate"
            values={nodValues}
          />
        )}
        <ellipse cx="101" cy="184" rx="54" ry="9" fill="#000" opacity="0.24" />
        <path d="M58 174c4-30 21-48 44-48s40 18 44 48z" fill="url(#fallbackSuit)" />
        <path d="M84 131l18 26 18-26" fill="#F8FAFC" />
        <path d="M96 152l6 10 7-10-7-8z" fill={accent} />
        <path d="M62 81c-4-31 12-55 39-58 30-4 54 17 55 49 1 27-20 52-50 55-26 2-41-14-44-46z" fill="url(#fallbackHair)" />
        <path d="M66 77c5-25 22-39 47-37 22 2 36 18 38 42 2 27-16 49-42 51-27 2-48-18-43-56z" fill="#F2C9B8" />
        <path d="M60 84c10-31 31-52 67-47 17 6 27 20 29 40-24-4-43-14-57-31-8 15-20 27-39 38z" fill="url(#fallbackHair)" />
        <path d="M65 94c-8-2-12 4-9 13 3 8 10 10 15 5z" fill="#F2C9B8" />
        <path d="M149 94c8-2 12 4 9 13-3 8-10 10-15 5z" fill="#F2C9B8" />

        <g transform={`translate(0 ${eyeY})`}>
          <rect x="83" y="87" width="13" height="4" rx="2" fill="#172033">
            {active && <animate attributeName="height" dur="4s" repeatCount="indefinite" values="4;4;1;4;4" />}
          </rect>
          <rect x="117" y="87" width="13" height="4" rx="2" fill="#172033">
            {active && <animate attributeName="height" dur="4s" repeatCount="indefinite" values="4;4;1;4;4" />}
          </rect>
        </g>

        <path
          d={`M98 108c4 ${mouthHeight} 10 ${mouthHeight} 14 0`}
          fill="none"
          stroke="#9F564A"
          strokeLinecap="round"
          strokeWidth="3"
        >
          {motion === "speaking" && (
            <animate
              attributeName="d"
              dur="0.32s"
              repeatCount="indefinite"
              values="M98 108c4 3 10 3 14 0;M98 108c4 11 10 11 14 0;M98 108c4 5 10 5 14 0"
            />
          )}
        </path>

        <circle cx="72" cy="107" r="6" fill="#F0A8A0" opacity="0.32" />
        <circle cx="140" cy="107" r="6" fill="#F0A8A0" opacity="0.32" />
        <path d="M72 69c10-2 20-8 27-20" fill="none" stroke="#304A73" strokeLinecap="round" strokeWidth="9" />
        <path d="M114 48c9 15 23 24 42 29" fill="none" stroke="#172033" strokeLinecap="round" strokeWidth="10" />

        {motion === "speaking" && (
          <path d="M142 136c16 8 24 18 29 31" fill="none" stroke="#F2C9B8" strokeLinecap="round" strokeWidth="9">
            <animateTransform
              attributeName="transform"
              dur="1.2s"
              repeatCount="indefinite"
              type="rotate"
              values="-4 142 136;10 142 136;-4 142 136"
            />
          </path>
        )}

        {handVisible && (
          <path d="M72 164c8-18 16-27 27-32" fill="none" stroke="#F2C9B8" strokeLinecap="round" strokeWidth="10" />
        )}
      </g>

      <circle cx="160" cy="38" r="13" fill={accent} opacity="0.2" />
      <circle cx="160" cy="38" r="5" fill={accent}>
        {active && <animate attributeName="opacity" dur="1.4s" repeatCount="indefinite" values="1;0.35;1" />}
      </circle>
      {renderStatus === "loading" && (
        <path d="M151 38a9 9 0 1 0 18 0" fill="none" stroke={accent} strokeLinecap="round" strokeWidth="2">
          <animateTransform attributeName="transform" dur="1s" repeatCount="indefinite" type="rotate" values="0 160 38;360 160 38" />
        </path>
      )}
    </svg>
  );
}
