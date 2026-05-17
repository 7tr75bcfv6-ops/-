import { Bot, Sparkles } from "lucide-react";

interface Live2DStageProps {
  expression?: string;
  speaking?: boolean;
}

export function Live2DStage({ expression = "smile", speaking = false }: Live2DStageProps) {
  return (
    <section className="live2d-stage" aria-label="数字人舞台">
      <div className="avatar-orbit" />
      <div className={`avatar-face ${speaking ? "speaking" : ""}`}>
        <Bot size={86} aria-hidden="true" />
        <span className="avatar-eye left" />
        <span className="avatar-eye right" />
        <span className="avatar-mouth" />
      </div>
      <div className="avatar-meta">
        <Sparkles size={18} aria-hidden="true" />
        <span>{expression === "thinking" ? "思考中" : "数字人在线"}</span>
      </div>
    </section>
  );
}

