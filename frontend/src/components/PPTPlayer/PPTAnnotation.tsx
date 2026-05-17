import { useRef, useState } from "react";
import type { PointerEvent } from "react";

export type AnnotationTool = "none" | "laser" | "pen" | "highlight";

export interface AnnotationPoint {
  x: number;
  y: number;
  pressure?: number;
}

export interface AnnotationStroke {
  id: string;
  slideId: string;
  tool: Exclude<AnnotationTool, "none" | "laser">;
  color: string;
  width: number;
  points: AnnotationPoint[];
}

export interface LaserPoint extends AnnotationPoint {
  visible: boolean;
}

interface PPTAnnotationProps {
  slideId: string;
  tool: AnnotationTool;
  enabled: boolean;
  strokes: AnnotationStroke[];
  laserPoint?: LaserPoint;
  onStrokeComplete: (stroke: AnnotationStroke) => void;
  onLaserMove: (point: LaserPoint) => void;
}

const toolStyle = {
  pen: { color: "#00D4AA", width: 5 },
  highlight: { color: "#F59E0B", width: 18 }
} satisfies Record<Exclude<AnnotationTool, "none" | "laser">, { color: string; width: number }>;

export function PPTAnnotation({
  enabled,
  laserPoint,
  onLaserMove,
  onStrokeComplete,
  slideId,
  strokes,
  tool
}: PPTAnnotationProps) {
  const [draft, setDraft] = useState<AnnotationStroke | null>(null);
  const draftRef = useRef<AnnotationStroke | null>(null);

  const toPoint = (event: PointerEvent<SVGSVGElement>): AnnotationPoint => {
    const rect = event.currentTarget.getBoundingClientRect();
    return {
      x: ((event.clientX - rect.left) / rect.width) * 100,
      y: ((event.clientY - rect.top) / rect.height) * 100,
      pressure: event.pressure || 0.5
    };
  };

  const handlePointerDown = (event: PointerEvent<SVGSVGElement>) => {
    if (!enabled || tool === "none") return;
    event.currentTarget.setPointerCapture(event.pointerId);
    const point = toPoint(event);
    if (tool === "laser") {
      onLaserMove({ ...point, visible: true });
      return;
    }

    const nextDraft = {
      id: `stroke-${Date.now()}`,
      slideId,
      tool,
      color: toolStyle[tool].color,
      width: toolStyle[tool].width,
      points: [point]
    };
    draftRef.current = nextDraft;
    setDraft(nextDraft);
  };

  const handlePointerMove = (event: PointerEvent<SVGSVGElement>) => {
    if (!enabled || tool === "none") return;
    const point = toPoint(event);
    if (tool === "laser") {
      onLaserMove({ ...point, visible: true });
      return;
    }

    if (draftRef.current) {
      const nextDraft = {
        ...draftRef.current,
        points: [...draftRef.current.points, point]
      };
      draftRef.current = nextDraft;
      setDraft(nextDraft);
    }
  };

  const handlePointerUp = (event: PointerEvent<SVGSVGElement>) => {
    if (tool === "laser") {
      onLaserMove({ x: 0, y: 0, visible: false });
      return;
    }
    if (draftRef.current && draftRef.current.points.length > 1) {
      onStrokeComplete(draftRef.current);
    }
    draftRef.current = null;
    setDraft(null);
    if (event.currentTarget.hasPointerCapture(event.pointerId)) {
      event.currentTarget.releasePointerCapture(event.pointerId);
    }
  };

  const visibleStrokes = strokes.filter((stroke) => stroke.slideId === slideId);
  return (
    <svg
      className={`absolute inset-0 h-full w-full ${enabled ? "pointer-events-auto" : "pointer-events-none"}`}
      onPointerCancel={handlePointerUp}
      onPointerDown={handlePointerDown}
      onPointerLeave={tool === "laser" ? () => onLaserMove({ x: 0, y: 0, visible: false }) : undefined}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      viewBox="0 0 100 100"
    >
      {[...visibleStrokes, ...(draft ? [draft] : [])].map((stroke) => (
        <polyline
          fill="none"
          key={stroke.id}
          opacity={stroke.tool === "highlight" ? 0.42 : 0.95}
          points={stroke.points.map((point) => `${point.x},${point.y}`).join(" ")}
          stroke={stroke.color}
          strokeLinecap="round"
          strokeLinejoin="round"
          strokeWidth={stroke.width / 10}
        />
      ))}

      {laserPoint?.visible && (
        <g>
          <circle cx={laserPoint.x} cy={laserPoint.y} fill="#EF4444" opacity="0.22" r="4.8" />
          <circle cx={laserPoint.x} cy={laserPoint.y} fill="#FEE2E2" r="1.1" />
          <circle cx={laserPoint.x} cy={laserPoint.y} fill="none" opacity="0.8" r="2.4" stroke="#EF4444" strokeWidth="0.5">
            <animate attributeName="r" dur="0.9s" repeatCount="indefinite" values="1.4;4.8;1.4" />
            <animate attributeName="opacity" dur="0.9s" repeatCount="indefinite" values="0.8;0.2;0.8" />
          </circle>
        </g>
      )}
    </svg>
  );
}
