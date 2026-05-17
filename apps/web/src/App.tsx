import { BarChart3, Bot, Database, Mic2, Presentation } from "lucide-react";
import { useState } from "react";

import { DemoConsole } from "./pages/DemoConsole";
import { InsightPage } from "./pages/InsightPage";
import { KnowledgePage } from "./pages/KnowledgePage";
import { MeetingPage } from "./pages/MeetingPage";
import { QAConsole } from "./pages/QAConsole";

const tabs = [
  { id: "demo", label: "宣讲", icon: Presentation, component: DemoConsole },
  { id: "qa", label: "问答", icon: Bot, component: QAConsole },
  { id: "knowledge", label: "知识库", icon: Database, component: KnowledgePage },
  { id: "meeting", label: "会议", icon: Mic2, component: MeetingPage },
  { id: "insight", label: "洞察", icon: BarChart3, component: InsightPage }
] as const;

export default function App() {
  const [active, setActive] = useState<(typeof tabs)[number]["id"]>("demo");
  const ActivePage = tabs.find((tab) => tab.id === active)?.component ?? DemoConsole;

  return (
    <main className="app-shell">
      <header className="topbar">
        <div>
          <p className="eyebrow">AI数字人售前终端</p>
          <h1>智售通</h1>
        </div>
        <div className="status-cluster" aria-label="系统状态">
          <span className="status-pill online">在线增强</span>
          <span className="status-pill">本地优先</span>
          <span className="status-pill">预算受控</span>
        </div>
      </header>

      <nav className="touch-tabs" aria-label="主功能导航">
        {tabs.map((tab) => {
          const Icon = tab.icon;
          return (
            <button
              className={active === tab.id ? "active" : ""}
              key={tab.id}
              onClick={() => setActive(tab.id)}
              type="button"
            >
              <Icon aria-hidden="true" size={22} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </nav>

      <ActivePage />
    </main>
  );
}

