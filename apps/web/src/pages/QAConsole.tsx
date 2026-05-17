import { ChatPanel } from "../components/ChatPanel";
import { Live2DStage } from "../components/Live2DStage";

export function QAConsole() {
  return (
    <section className="workspace-grid qa-grid">
      <Live2DStage expression="thinking" />
      <ChatPanel />
    </section>
  );
}

