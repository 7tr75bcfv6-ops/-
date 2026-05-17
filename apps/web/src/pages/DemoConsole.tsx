import { ChatPanel } from "../components/ChatPanel";
import { Live2DStage } from "../components/Live2DStage";
import { PPTViewer } from "../components/PPTViewer";

export function DemoConsole() {
  return (
    <section className="workspace-grid">
      <div className="left-stack">
        <Live2DStage speaking />
        <PPTViewer />
      </div>
      <ChatPanel />
    </section>
  );
}

