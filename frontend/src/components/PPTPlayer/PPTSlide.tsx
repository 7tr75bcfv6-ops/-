import type { CSSProperties } from "react";

import type { PPTSlide as PPTSlideModel } from "../../services/pptParser";
import { type AnnotationStroke, type AnnotationTool, type LaserPoint, PPTAnnotation } from "./PPTAnnotation";

interface PPTSlideProps {
  slide: PPTSlideModel;
  zoom: number;
  annotationTool: AnnotationTool;
  annotationEnabled: boolean;
  annotations: AnnotationStroke[];
  laserPoint?: LaserPoint;
  onStrokeComplete: (stroke: AnnotationStroke) => void;
  onLaserMove: (point: LaserPoint) => void;
}

export function PPTSlide({
  annotationEnabled,
  annotationTool,
  annotations,
  laserPoint,
  onLaserMove,
  onStrokeComplete,
  slide,
  zoom
}: PPTSlideProps) {
  const transformStyle: CSSProperties = {
    transform: `scale(${zoom})`,
    transformOrigin: "center center"
  };

  return (
    <div className="grid h-full w-full place-items-center overflow-hidden bg-[#050C14]">
      <div
        className="relative aspect-video w-full max-w-[min(100%,calc((100vh-180px)*1.777))] overflow-hidden rounded-md border border-white/10 bg-[#0D1B2A] shadow-2xl shadow-black/40 transition-transform duration-200"
        style={transformStyle}
      >
        <img
          alt={`第${slide.index}页幻灯片`}
          className="h-full w-full select-none object-contain"
          draggable={false}
          src={slide.imageUrl}
        />
        <PPTAnnotation
          enabled={annotationEnabled}
          laserPoint={laserPoint}
          onLaserMove={onLaserMove}
          onStrokeComplete={onStrokeComplete}
          slideId={slide.id}
          strokes={annotations}
          tool={annotationTool}
        />
      </div>
    </div>
  );
}
