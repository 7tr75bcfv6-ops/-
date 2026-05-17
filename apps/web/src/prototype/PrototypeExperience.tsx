import {
  BarChart3,
  Bell,
  CalendarDays,
  Check,
  ChevronLeft,
  ChevronRight,
  CircleUserRound,
  Clock3,
  Cloud,
  Database,
  Eraser,
  Eye,
  FileCheck2,
  FileText,
  Headphones,
  Highlighter,
  LineChart,
  Maximize2,
  Mic,
  MonitorPlay,
  Pause,
  PenLine,
  Phone,
  Play,
  RefreshCw,
  SendHorizontal,
  Settings,
  ShieldCheck,
  Sparkles,
  Star,
  UserRound,
  Volume2,
  Wifi,
  X,
  Zap
} from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import {
  avatarByMode,
  cases,
  chatEntries,
  experts,
  featureItems,
  mobileInsightBars,
  pricingPlans,
  prototypeViews,
  quickQuestions,
  slides,
  type PrototypeView,
  type TerminalMode
} from "./prototypeData";

const validViews = new Set<PrototypeView>(["terminal", "landing", "mobile", "insight", "support"]);

function viewFromHash(): PrototypeView {
  const value = window.location.hash.replace(/^#\/?/, "") as PrototypeView;
  return validViews.has(value) ? value : "terminal";
}

export function PrototypeExperience() {
  const [view, setView] = useState<PrototypeView>(() => viewFromHash());

  useEffect(() => {
    if (!window.location.hash) window.history.replaceState(null, "", "#/terminal");
    const sync = () => setView(viewFromHash());
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  const navigate = (nextView: PrototypeView) => {
    window.location.hash = `/${nextView}`;
    setView(nextView);
  };

  return (
    <main className="prototype-app">
      <nav className="prototype-switcher" aria-label="原型视图切换">
        <div className="prototype-switcher__brand">
          <LogoMark />
          <span>智售通</span>
        </div>
        <div className="prototype-switcher__tabs">
          {prototypeViews.map((item) => (
            <button
              className={view === item.id ? "is-active" : ""}
              key={item.id}
              onClick={() => navigate(item.id)}
              type="button"
            >
              {item.label}
            </button>
          ))}
        </div>
      </nav>

      {view === "terminal" && <TerminalExperience />}
      {view === "landing" && <LandingPage onEnter={() => navigate("terminal")} />}
      {view === "mobile" && <MobileShell screen="home" />}
      {view === "insight" && <MobileShell screen="insight" />}
      {view === "support" && <MobileShell screen="support" />}
    </main>
  );
}

function LogoMark() {
  return (
    <span className="logo-mark" aria-hidden="true">
      <span />
    </span>
  );
}

function TerminalExperience() {
  const [mode, setMode] = useState<TerminalMode>("idle");
  const [slideIndex, setSlideIndex] = useState(2);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [voiceActive, setVoiceActive] = useState(false);
  const currentSlide = slides[slideIndex] ?? slides[0];
  const isPlaying = mode === "presentation" || mode === "annotation" || mode === "fullscreen";
  const statusText = mode === "idle" ? "待机中" : mode === "qa" ? "问答中" : mode === "takeover" ? "人工接管" : "宣讲中";

  const nextSlide = () => setSlideIndex((value) => Math.min(slides.length - 1, value + 1));
  const previousSlide = () => setSlideIndex((value) => Math.max(0, value - 1));

  return (
    <section className={`terminal-shell terminal-shell--${mode}`}>
      <header className="terminal-topbar">
        <div className="terminal-brand">
          <LogoMark />
          <div>
            <strong>智售通</strong>
            <span>AI数字人售前终端</span>
          </div>
        </div>
        <div className="terminal-status">
          <span className="pulse-dot" />
          {statusText}
        </div>
        <div className="terminal-system">
          <span><span className="ok-dot" />设备正常</span>
          <span><Wifi size={18} />网络良好</span>
          <time>14:30</time>
          <button aria-label="打开设置" onClick={() => setSettingsOpen(true)} type="button">
            <Settings size={24} />
          </button>
        </div>
      </header>

      <div className="terminal-workspace">
        {mode !== "idle" && (
          <SlideRail current={slideIndex} onSelect={setSlideIndex} />
        )}

        {mode === "idle" ? (
          <IdlePanel onStart={() => setMode("presentation")} />
        ) : (
          <PptStage
            mode={mode}
            slide={currentSlide}
            slideIndex={slideIndex}
            total={slides.length}
            onMode={setMode}
            onNext={nextSlide}
            onPrevious={previousSlide}
          />
        )}

        {mode === "qa" && (
          <DesktopQaPanel
            onVoice={() => setVoiceActive((value) => !value)}
            voiceActive={voiceActive}
          />
        )}
      </div>

      {mode !== "idle" && (
        <BottomControlBar
          current={slideIndex + 1}
          isPlaying={isPlaying}
          mode={mode}
          onMode={setMode}
          onNext={nextSlide}
          onPrevious={previousSlide}
          total={slides.length}
        />
      )}

      {mode !== "idle" && mode !== "qa" && (
        <AvatarBubble mode={mode} />
      )}

      {mode === "takeover" && <TakeoverOverlay onClose={() => setMode("qa")} />}
      {settingsOpen && <SettingsModal onClose={() => setSettingsOpen(false)} />}
    </section>
  );
}

function SlideRail({ current, onSelect }: { current: number; onSelect: (index: number) => void }) {
  return (
    <aside className="slide-rail" aria-label="幻灯片缩略图">
      <h2>幻灯片</h2>
      <div className="slide-rail__list">
        {slides.map((slide, index) => (
          <button
            className={current === index ? "is-active" : ""}
            key={slide.id}
            onClick={() => onSelect(index)}
            type="button"
          >
            <span>{slide.id}</span>
            <MiniSlide slide={slide} />
            <strong>{slide.title}</strong>
          </button>
        ))}
      </div>
      <ChevronRight size={22} />
    </aside>
  );
}

function MiniSlide({ slide }: { slide: { title: string; subtitle: string } }) {
  return (
    <div className="mini-slide">
      <div />
      <p>{slide.title}</p>
      <span>{slide.subtitle}</span>
    </div>
  );
}

function IdlePanel({ onStart }: { onStart: () => void }) {
  return (
    <section className="idle-panel">
      <div className="orbital-line orbital-line--one" />
      <div className="orbital-line orbital-line--two" />
      <div className="idle-panel__content">
        <h1>智售通 AI数字人售前终端</h1>
        <p>准备好了，随时开始</p>
        <button className="primary-cta" onClick={onStart} type="button">开始宣讲</button>
      </div>
      <div className="idle-panel__footer">
        <span><Clock3 size={24} />14:30</span>
        <span><Wifi size={26} />网络正常 <i /></span>
        <span><Database size={24} />版本 v1.0.0</span>
      </div>
      <div className="idle-avatar">
        <img alt="数字人问候状态" src={avatarByMode.idle} />
      </div>
    </section>
  );
}

function PptStage({
  mode,
  onMode,
  onNext,
  onPrevious,
  slide,
  slideIndex,
  total
}: {
  mode: TerminalMode;
  onMode: (mode: TerminalMode) => void;
  onNext: () => void;
  onPrevious: () => void;
  slide: (typeof slides)[number];
  slideIndex: number;
  total: number;
}) {
  const annotation = mode === "annotation";
  const fullscreen = mode === "fullscreen";

  return (
    <section className={`ppt-stage ${fullscreen ? "ppt-stage--fullscreen" : ""}`}>
      {annotation && <AnnotationTools />}
      <div className="ppt-card">
        <div className="ppt-card__dots" />
        <div className="ppt-title">
          <h1>{slide.title === "系统架构" ? "系统架构设计" : slide.title}</h1>
          <span />
          <p>{slide.body}</p>
        </div>
        <ArchitectureDiagram />
        <div className="ppt-card__pager">
          <button aria-label="上一页" onClick={onPrevious} type="button"><ChevronLeft size={22} /></button>
          <strong>{slideIndex + 1}</strong>
          <span>/</span>
          <strong>{total}</strong>
          <button aria-label="下一页" onClick={onNext} type="button"><ChevronRight size={22} /></button>
        </div>
        <div className="ppt-card__zoom">
          <button aria-label="缩小" type="button">-</button>
          <span>100%</span>
          <button aria-label="放大" type="button">+</button>
          <button aria-label="全屏" onClick={() => onMode(fullscreen ? "presentation" : "fullscreen")} type="button"><Maximize2 size={18} /></button>
        </div>
        {annotation && <span className="laser-line" />}
      </div>
      {fullscreen && <FullscreenTools onMode={onMode} slideIndex={slideIndex} total={total} />}
    </section>
  );
}

function ArchitectureDiagram() {
  const modules = [
    ["知识库", "知识管理", "检索增强"],
    ["PPT宣讲", "智能生成", "内容讲解"],
    ["实时问答", "7x24小时", "专业解答"],
    ["客户洞察", "情绪分析", "成交信号"],
    ["会议纪要", "自动生成", "跟进计划"]
  ];

  return (
    <div className="architecture">
      <div className="source-box">
        <h3>多源数据接入</h3>
        {["企业知识文档", "产品资料", "案例库", "行业数据", "用户反馈"].map((item) => (
          <span key={item}><FileText size={18} />{item}</span>
        ))}
      </div>
      <div className="engine-box">
        <div className="engine-title"><Sparkles size={26} />AI数字人引擎</div>
        <div className="engine-tags">
          {["语音识别", "自然语言理解", "对话管理", "语音合成"].map((item) => <span key={item}>{item}</span>)}
        </div>
      </div>
      <div className="module-grid">
        {modules.map(([title, line1, line2]) => (
          <div className="module-card" key={title}>
            <IconFor title={title} />
            <strong>{title}</strong>
            <span>{line1}</span>
            <span>{line2}</span>
          </div>
        ))}
      </div>
      <div className="output-box">
        <h3>输出与应用</h3>
        {["智能宣讲", "方案建议", "数据洞察", "跟进任务", "效果评估"].map((item) => (
          <span key={item}><Check size={18} />{item}</span>
        ))}
      </div>
      <div className="security-box">
        <ShieldCheck size={32} />
        <strong>数据与安全底座</strong>
        {["数据存储", "权限控制", "隐私保护", "安全审计", "系统监控"].map((item) => <span key={item}>{item}</span>)}
      </div>
    </div>
  );
}

function IconFor({ title }: { title: string }) {
  if (title === "知识库") return <Database size={38} />;
  if (title === "PPT宣讲") return <MonitorPlay size={38} />;
  if (title === "实时问答") return <Headphones size={38} />;
  if (title === "客户洞察") return <Eye size={38} />;
  return <FileCheck2 size={38} />;
}

function AnnotationTools() {
  return (
    <aside className="annotation-tools" aria-label="标注工具">
      <button className="is-active" type="button"><Highlighter size={28} />激光笔</button>
      <button type="button"><PenLine size={28} />画笔</button>
      <button type="button"><Highlighter size={28} />高亮</button>
      <button type="button"><ChevronRight size={28} />箭头</button>
      <button type="button"><Eraser size={28} />清除</button>
    </aside>
  );
}

function FullscreenTools({
  onMode,
  slideIndex,
  total
}: {
  onMode: (mode: TerminalMode) => void;
  slideIndex: number;
  total: number;
}) {
  return (
    <div className="fullscreen-tools">
      <button type="button"><Highlighter size={28} />激光笔</button>
      <button type="button"><PenLine size={28} />画笔</button>
      <button type="button"><Highlighter size={28} />高亮</button>
      <button type="button"><Eraser size={28} />清除</button>
      <span>{slideIndex + 1}/{total}</span>
      <button onClick={() => onMode("presentation")} type="button">退出全屏</button>
    </div>
  );
}

function DesktopQaPanel({ voiceActive, onVoice }: { voiceActive: boolean; onVoice: () => void }) {
  return (
    <aside className="desktop-qa">
      <header>
        <div>
          <h2>对话记录</h2>
          <span>清空记录</span>
        </div>
      </header>
      <div className="desktop-qa__messages">
        {chatEntries.map((entry, index) => (
          <article className={`qa-message qa-message--${entry.role}`} key={`${entry.role}-${index}`}>
            <CircleUserRound size={34} />
            <div>
              <p>{entry.text}</p>
              <time>{entry.time}</time>
            </div>
          </article>
        ))}
      </div>
      <section className="current-question">
        <h3>当前问题</h3>
        <div>
          <CircleUserRound size={42} />
          <strong>这个方案的实施周期大概需要多久？</strong>
          <time>14:30</time>
        </div>
        <div className="question-tags">
          {quickQuestions.slice(0, 3).map((item) => <span key={item}>[{item}]</span>)}
        </div>
      </section>
      <div className="qa-input-row">
        <button className={voiceActive ? "voice-button is-active" : "voice-button"} onClick={onVoice} type="button">
          <Mic size={34} />
        </button>
        <input placeholder="输入问题或点击语音提问" />
        <button className="send-button" type="button"><SendHorizontal size={22} />发送</button>
      </div>
      <AvatarBubble compact mode="qa" />
    </aside>
  );
}

function BottomControlBar({
  current,
  isPlaying,
  mode,
  onMode,
  onNext,
  onPrevious,
  total
}: {
  current: number;
  isPlaying: boolean;
  mode: TerminalMode;
  onMode: (mode: TerminalMode) => void;
  onNext: () => void;
  onPrevious: () => void;
  total: number;
}) {
  const progress = `${(current / total) * 100}%`;

  return (
    <footer className="bottom-control">
      <button aria-label="上一页" onClick={onPrevious} type="button"><ChevronLeft size={30} /><span>上一页</span></button>
      <button
        aria-label={isPlaying ? "暂停" : "播放"}
        className="play-round"
        onClick={() => onMode(isPlaying ? "idle" : "presentation")}
        type="button"
      >
        {isPlaying ? <Pause size={34} /> : <Play size={34} />}
      </button>
      <button aria-label="下一页" onClick={onNext} type="button"><ChevronRight size={30} /><span>下一页</span></button>
      <div className="control-progress">
        <strong>{current}/{total}</strong>
        <span><i style={{ width: progress }} /></span>
      </div>
      <div className="volume-box"><Volume2 size={28} /><span><i /></span></div>
      <div className="speed-box"><button type="button">0.8x</button><button className="is-active" type="button">1.0x</button><button type="button">1.2x</button></div>
      <div className="mode-toggle">
        <button className={mode !== "qa" ? "is-active" : ""} onClick={() => onMode("presentation")} type="button">宣讲</button>
        <button className={mode === "qa" ? "is-active" : ""} onClick={() => onMode("qa")} type="button">问答</button>
      </div>
      <button className="takeover-button" onClick={() => onMode("takeover")} type="button"><Zap size={24} />紧急接管</button>
    </footer>
  );
}

function AvatarBubble({ compact = false, mode }: { compact?: boolean; mode: TerminalMode }) {
  return (
    <div className={compact ? "avatar-bubble avatar-bubble--compact" : "avatar-bubble"}>
      <img alt="智售通数字人" src={avatarByMode[mode]} />
      <span className="sound-wave sound-wave--left" />
      <span className="sound-wave sound-wave--right" />
      {compact && <strong>倾听中...</strong>}
    </div>
  );
}

function SettingsModal({ onClose }: { onClose: () => void }) {
  return (
    <div className="modal-backdrop" role="presentation">
      <section aria-label="设置面板" className="settings-modal" role="dialog">
        <header>
          <h2>系统设置</h2>
          <button aria-label="关闭设置" onClick={onClose} type="button"><X size={30} /></button>
        </header>
        <SettingsGroup title="语音设置">
          <SettingSlider label="音量" value="70%" />
          <SettingSlider label="语速" value="1.0x" />
          <SettingSelect label="音色选择" value="专业女声" />
        </SettingsGroup>
        <SettingsGroup title="数字人设置">
          <div className="avatar-options">
            {["讲话", "形象", "问候"].map((item, index) => (
              <button className={index === 0 ? "is-active" : ""} key={item} type="button">
                <img alt={item} src={["/prototype/一张卡通数字人讲话状态的设计图.png", "/prototype/一张卡通数字人形象设计图.png", "/prototype/一张卡通数字人问候状态的设计图.png"][index]} />
                {index === 0 && <Check size={22} />}
              </button>
            ))}
          </div>
          <Segmented label="位置" options={["左下角", "右下角"]} active={1} />
          <Segmented label="大小" options={["小", "中", "大"]} active={1} />
        </SettingsGroup>
        <SettingsGroup title="知识库设置">
          <SettingSelect label="当前知识库" value="智售通知识库" />
          <div className="setting-row"><span>更新</span><button type="button">更新知识库</button></div>
        </SettingsGroup>
        <SettingsGroup title="网络设置">
          <div className="setting-row"><span>当前网络状态</span><strong><span className="ok-dot" />已连接</strong></div>
          <div className="setting-row"><span>离线模式</span><button className="switch-button is-on" type="button"><i /></button></div>
        </SettingsGroup>
        <SettingsGroup title="关于">
          <div className="setting-row"><span>版本号</span><strong>V1.0.0</strong></div>
          <div className="setting-row"><span>检查更新</span><button className="ghost-button" type="button">检查更新</button></div>
        </SettingsGroup>
      </section>
    </div>
  );
}

function SettingsGroup({ children, title }: { children: React.ReactNode; title: string }) {
  return (
    <section className="settings-group">
      <h3>{title}</h3>
      {children}
    </section>
  );
}

function SettingSlider({ label, value }: { label: string; value: string }) {
  return (
    <div className="setting-row setting-row--slider">
      <span>{label}</span>
      <Volume2 size={24} />
      <div><i /></div>
      <strong>{value}</strong>
    </div>
  );
}

function SettingSelect({ label, value }: { label: string; value: string }) {
  return (
    <div className="setting-row">
      <span>{label}</span>
      <button className="select-button" type="button">{value}<ChevronRight size={20} /></button>
    </div>
  );
}

function Segmented({ active, label, options }: { active: number; label: string; options: string[] }) {
  return (
    <div className="setting-row">
      <span>{label}</span>
      <div className="segmented">
        {options.map((item, index) => <button className={active === index ? "is-active" : ""} key={item} type="button">{item}</button>)}
      </div>
    </div>
  );
}

function TakeoverOverlay({ onClose }: { onClose: () => void }) {
  return (
    <div className="takeover-overlay" role="dialog" aria-label="紧急接管界面">
      <section>
        <div className="takeover-icon"><Zap size={56} /></div>
        <h2>人工已接管</h2>
        <p>AI宣讲已暂停，销售或专家可以立即介入当前客户对话。</p>
        <div className="takeover-actions">
          <button onClick={onClose} type="button">返回问答</button>
          <button className="primary-cta" type="button">呼叫专家</button>
        </div>
      </section>
    </div>
  );
}

function LandingPage({ onEnter }: { onEnter: () => void }) {
  return (
    <section className="landing-page">
      <header className="landing-nav">
        <div className="terminal-brand">
          <LogoMark />
          <div>
            <strong>智售通</strong>
            <span>AI数字人售前终端</span>
          </div>
        </div>
        <nav>
          <a href="#features">产品功能</a>
          <a href="#cases">客户案例</a>
          <a href="#pricing">价格方案</a>
          <button onClick={onEnter} type="button">立即体验</button>
        </nav>
      </header>
      <section className="landing-hero">
        <div>
          <h1>智售通 AI数字人售前终端</h1>
          <p>让每一次客户拜访都是金牌售前</p>
          <div>
            <button className="primary-cta" onClick={onEnter} type="button">立即体验</button>
            <button className="outline-cta" type="button">预约演示</button>
          </div>
          <ul>
            {["AI数字人讲解", "方案智能生成", "知识随身携带", "数据安全可控"].map((item) => <li key={item}><Sparkles size={28} />{item}</li>)}
          </ul>
        </div>
        <div className="hero-device">
          <div className="device-screen">
            <span>AI数字人讲解</span>
            <img alt="数字人宣讲" src="/prototype/一张卡通数字人形象设计图.png" />
            <div className="device-panel">客户价值 <strong>56%</strong></div>
          </div>
          <div className="device-box">智售通</div>
        </div>
      </section>
      <section className="landing-section feature-section" id="features">
        <h2>核心功能</h2>
        <div className="feature-grid">
          {featureItems.map((item) => <FeatureCard key={item.title} {...item} />)}
        </div>
      </section>
      <section className="landing-section case-section" id="cases">
        <h2>客户案例</h2>
        <div className="case-grid">
          {cases.map((item) => (
            <article key={item.company}>
              <span>{item.scene}</span>
              <h3>{item.company}</h3>
              <strong>{item.result}</strong>
              <p>{item.desc}</p>
            </article>
          ))}
        </div>
      </section>
      <section className="landing-section pricing-section" id="pricing">
        <h2>价格方案</h2>
        <div className="pricing-grid">
          {pricingPlans.map((plan) => (
            <article className={plan.highlighted ? "is-highlighted" : ""} key={plan.name}>
              <h3>{plan.name}</h3>
              <p>{plan.desc}</p>
              <strong>{plan.price}</strong>
              {plan.features.map((feature) => <span key={feature}><Check size={18} />{feature}</span>)}
              <button type="button">{plan.highlighted ? "选择专业版" : "了解详情"}</button>
            </article>
          ))}
        </div>
      </section>
    </section>
  );
}

function FeatureCard({ desc, icon, title }: { desc: string; icon: string; title: string }) {
  const Icon = icon === "presentation" ? MonitorPlay : icon === "chat" ? Headphones : icon === "eye" ? Eye : FileCheck2;
  return (
    <article>
      <div><Icon size={54} /></div>
      <h3>{title}</h3>
      <p>{desc}</p>
    </article>
  );
}

function MobileShell({ screen }: { screen: "home" | "insight" | "support" }) {
  const title = screen === "home" ? "智售通" : screen === "insight" ? "客户洞察" : "远程支援";

  return (
    <section className="mobile-preview">
      <div className="phone-frame">
        <div className="phone-status"><span>9:41</span><span>▮▮▮  WiFi  ▰</span></div>
        <header className="mobile-header">
          {screen !== "home" && <ChevronLeft size={32} />}
          <h1>{title}</h1>
          {screen === "home" ? <Bell size={30} /> : screen === "insight" ? <CalendarDays size={30} /> : <Headphones size={30} />}
        </header>
        {screen === "home" && <MobileHome />}
        {screen === "insight" && <MobileInsight />}
        {screen === "support" && <MobileSupport />}
      </div>
    </section>
  );
}

function MobileHome() {
  return (
    <div className="mobile-screen">
      <div className="mobile-client">
        <CircleUserRound size={34} />
        <strong>客户：华东制造集团</strong>
        <button type="button">客户详情 <ChevronRight size={20} /></button>
      </div>
      <section className="mobile-card mobile-status-card">
        <div>
          <MonitorPlay size={42} />
          <strong>宣讲中</strong>
          <button type="button">问答中</button>
        </div>
        <ul>
          <li><FileText size={32} />当前页：<strong>3/15</strong></li>
          <li><Clock3 size={32} />宣讲时长：<strong>12:36</strong></li>
          <li><Headphones size={32} />问答次数：<strong>5次</strong></li>
        </ul>
        <img alt="移动端数字人" src="/prototype/一张卡通数字人讲话状态的设计图.png" />
      </section>
      <section className="mobile-card">
        <header><h2>客户洞察</h2><button type="button">查看详情 <ChevronRight size={18} /></button></header>
        {[
          ["客户情绪", 80],
          ["注意力", 60],
          ["成交意向", 50]
        ].map(([label, value]) => <MobileProgress key={String(label)} label={String(label)} value={Number(value)} />)}
      </section>
      <section className="mobile-card">
        <header><h2>兴趣点TOP3</h2><button type="button">查看全部 <ChevronRight size={18} /></button></header>
        <div className="mobile-tags">
          {["部署方式", "价格方案", "售后服务"].map((item, index) => <span key={item}>{index + 1} {item}</span>)}
        </div>
      </section>
      <footer className="mobile-actions">
        <button type="button"><Pause size={26} />暂停</button>
        <button className="is-primary" type="button"><UserRound size={26} />接管</button>
        <button type="button"><Headphones size={26} />远程支援</button>
      </footer>
    </div>
  );
}

function MobileInsight() {
  return (
    <div className="mobile-screen">
      <div className="insight-live"><span className="ok-dot" />实时洞察中 <span>更新时间：14:30:25</span><RefreshCw size={24} /></div>
      <section className="mobile-card chart-card">
        <header><h2><LineChart size={28} />情绪曲线</h2><span>当前 80%</span></header>
        <div className="line-chart">
          {[48, 68, 52, 55, 62, 58, 69, 80].map((value, index) => <i key={index} style={{ left: `${7 + index * 12}%`, bottom: `${value * 0.72}%` }} />)}
        </div>
      </section>
      <section className="mobile-card">
        <header><h2><Sparkles size={28} />兴趣热力图</h2><span>TOP3 关注点</span></header>
        {mobileInsightBars.map((item) => <MobileProgress key={item.label} label={item.label} value={item.value} />)}
      </section>
      <section className="mobile-card objection-card">
        <header><h2><Zap size={30} />异议提醒</h2><span>1个提醒</span></header>
        <div>
          <strong>价格异议</strong>
          <p>客户关注实施周期与总体成本</p>
          <button type="button">建议：强调分阶段部署、ROI测算与售后保障 <ChevronRight size={18} /></button>
        </div>
      </section>
      <p className="mobile-note"><ShieldCheck size={20} />洞察数据基于AI分析，仅供参考，实际以客户反馈为准</p>
    </div>
  );
}

function MobileSupport() {
  return (
    <div className="mobile-screen">
      <section className="mobile-card support-question">
        <h2><Headphones size={30} />当前问题</h2>
        <p>客户想确认私有化部署的技术架构与实施周期</p>
        <div><span>技术架构</span><span>实施周期</span></div>
      </section>
      <section className="mobile-card expert-list">
        <header><h2><UserRound size={30} />可用专家</h2><button type="button"><RefreshCw size={20} />刷新列表</button></header>
        {experts.map((expert) => (
          <article className={!expert.online ? "is-offline" : ""} key={expert.name}>
            <img alt={expert.name} src={expert.image} />
            <div>
              <h3>{expert.name}</h3>
              <p>{expert.role}</p>
              <div>{expert.tags.map((tag) => <span key={tag}>{tag}</span>)}</div>
              <small><span className="ok-dot" />{expert.online ? "在线" : "离线"}</small>
            </div>
            <button disabled={!expert.online} type="button"><Phone size={20} />{expert.online ? "一键呼叫" : "不可用"}</button>
          </article>
        ))}
        <p><Cloud size={20} />专家将通过语音电话接入，您可在通话中与客户保持沟通</p>
      </section>
      <button className="support-cta" type="button"><Headphones size={28} />请求远程支援</button>
    </div>
  );
}

function MobileProgress({ label, value }: { label: string; value: number }) {
  return (
    <div className="mobile-progress">
      <span>{label}</span>
      <div><i style={{ width: `${value}%` }} /></div>
      <strong>{value}%</strong>
    </div>
  );
}
