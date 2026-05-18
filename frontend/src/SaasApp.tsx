import {
  AlertTriangle,
  BarChart3,
  Building2,
  CalendarClock,
  Check,
  ChevronRight,
  CircleUserRound,
  CreditCard,
  Headphones,
  LayoutDashboard,
  LogOut,
  Maximize2,
  Mic,
  MonitorPlay,
  Pause,
  PenLine,
  PhoneCall,
  Play,
  Plus,
  RefreshCw,
  Save,
  Search,
  SendHorizontal,
  ShieldCheck,
  Sparkles,
  Upload,
  Users,
  Video
} from "lucide-react";
import { FormEvent, ReactNode, useEffect, useRef, useState } from "react";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";
const WS_BASE_URL = (import.meta.env.VITE_WS_BASE_URL || API_BASE_URL.replace(/^http/, "ws")).replace(/\/$/, "");
const AUTH_KEY = "zhishoutong.auth.v1";

type AppView = "customers" | "terminal" | "mobile" | "billing" | "support" | "review";
type AuthMode = "login" | "register";
type UserRole = "owner" | "admin" | "sales" | "expert";
type SubscriptionStatus = "trial" | "active" | "past_due" | "expired" | string;

const APP_VIEWS: AppView[] = ["customers", "terminal", "mobile", "billing", "support", "review"];

function readHashView(): AppView {
  const raw = window.location.hash.replace(/^#\/?/, "");
  return APP_VIEWS.includes(raw as AppView) ? raw as AppView : "customers";
}

interface Tenant {
  id: string;
  name: string;
  slug: string;
  status: string;
  trial_ends_at?: string | null;
}

interface User {
  id: string;
  tenant_id: string;
  name: string;
  email: string;
  phone?: string | null;
  role: UserRole;
  status: string;
}

interface AuthState {
  access_token: string;
  token_type: string;
  tenant: Tenant;
  user: User;
}

interface SubscriptionPlan {
  id: string;
  name: string;
  code: string;
  monthly_price_cents: number;
  yearly_price_cents: number;
  currency: string;
  max_users: number;
  max_customers: number;
  features_json: string;
  active: boolean;
}

interface Subscription {
  id: string;
  tenant_id: string;
  plan_id: string;
  status: SubscriptionStatus;
  billing_cycle: "monthly" | "yearly" | string;
  trial_ends_at?: string | null;
  current_period_ends_at?: string | null;
}

interface PaymentOrder {
  id: string;
  tenant_id: string;
  plan_id: string;
  subscription_id?: string | null;
  provider: string;
  status: string;
  billing_cycle: string;
  amount_cents: number;
  currency: string;
  checkout_url: string;
  paid_at?: string | null;
}

interface Customer {
  id: string;
  tenant_id: string;
  owner_id?: string | null;
  name: string;
  company: string;
  industry?: string | null;
  contact_name?: string | null;
  contact_title?: string | null;
  phone?: string | null;
  email?: string | null;
  region?: string | null;
  stage: string;
  demand_summary?: string | null;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

interface VisitSession {
  id: string;
  tenant_id: string;
  customer_id: string;
  owner_id?: string | null;
  title: string;
  status: string;
  visit_type: string;
  start_time: string;
  end_time?: string | null;
  location?: string | null;
  summary?: string | null;
}

interface SlideScript {
  id: string;
  tenant_id: string;
  session_id: string;
  deck_id: string;
  slide_index: number;
  title: string;
  script: string;
}

interface SupportRoom {
  id: string;
  tenant_id: string;
  session_id: string;
  customer_id: string;
  requester_id: string;
  expert_id?: string | null;
  topic: string;
  question: string;
  status: string;
  priority: string;
  ice_servers_json: string;
  created_at: string;
}

interface ChatMessage {
  role: "user" | "assistant";
  content: string;
  confidence?: number;
  redirect?: string | null;
}

interface ChatResponse {
  answer: string;
  references: string[];
  session_id?: string;
  mode: string;
  question_type?: string;
  confidence?: number;
  confidence_threshold?: number;
  strategy?: string;
  redirect?: string | null;
  suggested_actions?: string[];
}

interface PresentationUploadResponse {
  deck_id: string;
  title: string;
  original_url: string;
  pdf_url: string;
  slides: TerminalDeck["slides"];
  total_slides: number;
  status: string;
}

interface PresentationDeckResponse {
  id: string;
  tenant_id: string;
  session_id: string;
  customer_id: string;
  title: string;
  original_url: string;
  pdf_url: string;
  total_slides: number;
  status: string;
  slides: TerminalDeck["slides"];
}

interface TerminalDeck {
  id: string;
  title: string;
  slides: Array<{
    id: string;
    index: number;
    image_url?: string;
    imageUrl?: string;
    notes: string;
    duration: number;
    keywords: string[];
  }>;
}

interface VoiceStyleProfile {
  id: string;
  name: string;
  description: string;
  voice: string;
  rate: number;
  speed: number;
  pitch: number;
  volume: number;
}

interface NarrationCue {
  type: string;
  offset_seconds: number;
  text: string;
  intensity: string;
}

interface NarrationSegment {
  id: string;
  index: number;
  slide_index: number;
  title: string;
  script: string;
  transition: string;
  emphasis: string[];
  interaction_question: string;
  duration_seconds: number;
  avatar_action: string;
  cues: NarrationCue[];
}

interface NarrationPlanDocument {
  opening: string;
  closing: string;
  segments: NarrationSegment[];
  generated_by: string;
}

interface NarrationPlanResponse {
  id: string;
  tenant_id: string;
  session_id: string;
  customer_id: string;
  deck_id: string;
  title: string;
  status: string;
  voice_style_id: string;
  current_segment_index: number;
  plan: NarrationPlanDocument;
  approved_at?: string | null;
}

interface AvatarRenderJobResponse {
  id: string;
  tenant_id: string;
  session_id: string;
  plan_id: string;
  provider: string;
  status: string;
  voice_style_id: string;
  assets: Array<{
    segment_id: string;
    slide_index?: number;
    duration_seconds?: number;
    video_url: string;
    audio_url?: string;
    tts_mode?: string;
    voice?: string;
    voice_style_id?: string;
    subtitle: string;
    status: string;
    avatar_action: string;
  }>;
  error_message?: string | null;
}

interface NarrationApprovalResponse {
  plan: NarrationPlanResponse;
  render_job: AvatarRenderJobResponse;
}

interface PlaybackState {
  id: string;
  tenant_id: string;
  session_id: string;
  plan_id?: string | null;
  status: string;
  slide_index: number;
  segment_index: number;
  interrupted_question?: string | null;
  last_event: string;
}

interface Insight {
  summary: unknown;
  lead_score: number;
  pain_points?: string[];
  opportunities?: string[];
  risks?: string[];
  action_items?: string[];
}

function AppShell() {
  const [auth, setAuth] = useState<AuthState | null>(() => loadAuth());
  const [view, setView] = useState<AppView>(() => readHashView());
  const [plans, setPlans] = useState<SubscriptionPlan[]>([]);
  const [subscription, setSubscription] = useState<Subscription | null>(null);
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [sessions, setSessions] = useState<VisitSession[]>([]);
  const [supportRooms, setSupportRooms] = useState<SupportRoom[]>([]);
  const [activeCustomerId, setActiveCustomerId] = useState("");
  const [activeSessionId, setActiveSessionId] = useState("");
  const [notice, setNotice] = useState("");
  const token = auth?.access_token ?? "";

  const navigate = (nextView: AppView) => {
    window.location.hash = `/${nextView}`;
    setView(nextView);
  };

  useEffect(() => {
    const sync = () => setView(readHashView());
    window.addEventListener("hashchange", sync);
    return () => window.removeEventListener("hashchange", sync);
  }, []);

  useEffect(() => {
    const raw = window.location.hash.replace(/^#\/?/, "");
    if (auth && !APP_VIEWS.includes(raw as AppView)) navigate("customers");
  }, [auth?.access_token]);

  useEffect(() => {
    void fetchPublicPlans().then(setPlans).catch(() => setPlans(defaultPlans));
  }, []);

  useEffect(() => {
    if (!auth) return;
    saveAuth(auth);
    void refreshWorkspace();
  }, [auth?.access_token]);

  const refreshWorkspace = async () => {
    if (!token) return;
    const [nextCustomers, nextSessions, nextRooms] = await Promise.all([
      api<Customer[]>("/api/v1/customers", { token }).catch(() => []),
      api<VisitSession[]>("/api/v1/sessions", { token }).catch(() => []),
      api<SupportRoom[]>("/api/v1/support/rooms", { token }).catch(() => [])
    ]);
    setCustomers(nextCustomers);
    setSessions(nextSessions);
    setSupportRooms(nextRooms);
    if (!activeCustomerId && nextCustomers[0]) setActiveCustomerId(nextCustomers[0].id);
    if (!activeSessionId && nextSessions[0]) setActiveSessionId(nextSessions[0].id);
    void api<Subscription>("/api/v1/billing/subscription", { token }).then(setSubscription).catch(() => setSubscription(null));
  };

  const activeCustomer = customers.find((item) => item.id === activeCustomerId) ?? customers[0];
  const activeSession = sessions.find((item) => item.id === activeSessionId) ?? sessions.find((item) => item.customer_id === activeCustomer?.id);

  if (!auth) {
    return <AuthScreen plans={plans} onAuthed={(nextAuth) => {
      setAuth(nextAuth);
      navigate("customers");
    }} />;
  }

  return (
    <main className="zst-app">
      <header className="zst-topbar">
        <div className="zst-brand">
          <span className="zst-logo"><Sparkles size={22} /></span>
          <div>
            <strong>智售通</strong>
            <span>{auth.tenant.name} · {roleText(auth.user.role)}</span>
          </div>
        </div>
        <nav className="zst-mainnav" aria-label="主导航">
          <NavButton active={view === "customers"} icon={<LayoutDashboard size={18} />} label="客户池" onClick={() => navigate("customers")} />
          <NavButton active={view === "terminal"} icon={<MonitorPlay size={18} />} label="AI终端" onClick={() => navigate("terminal")} />
          <NavButton active={view === "mobile"} icon={<PhoneCall size={18} />} label="移动助手" onClick={() => navigate("mobile")} />
          <NavButton active={view === "support"} icon={<Video size={18} />} label="专家支援" onClick={() => navigate("support")} />
          <NavButton active={view === "billing"} icon={<CreditCard size={18} />} label="订阅" onClick={() => navigate("billing")} />
        </nav>
        <div className="zst-userbar">
          <span className={`zst-subscription zst-subscription--${subscription?.status ?? auth.tenant.status}`}>
            {subscriptionText(subscription, auth.tenant)}
          </span>
          <button className="zst-icon-btn" type="button" onClick={() => { localStorage.removeItem(AUTH_KEY); setAuth(null); }}>
            <LogOut size={18} />
          </button>
        </div>
      </header>

      {notice && <button className="zst-toast" type="button" onClick={() => setNotice("")}>{notice}</button>}

      {view === "customers" && (
        <CustomerWorkspace
          activeCustomerId={activeCustomer?.id ?? ""}
          customers={customers}
          onCreate={async (payload) => {
            const created = await api<Customer>("/api/v1/customers", { method: "POST", token, body: payload });
            setNotice("客户已创建");
            setCustomers((items) => [created, ...items]);
            setActiveCustomerId(created.id);
          }}
          onCreateSession={async (customer) => {
            const visit = await api<VisitSession>("/api/v1/sessions", {
              method: "POST",
              token,
              body: { customer_id: customer.id, title: `${customer.company}售前拜访`, visit_type: "onsite" }
            });
            setSessions((items) => [visit, ...items]);
            setActiveCustomerId(customer.id);
            setActiveSessionId(visit.id);
            navigate("terminal");
          }}
          onRefresh={refreshWorkspace}
          onSelect={setActiveCustomerId}
          sessions={sessions}
        />
      )}

      {view === "terminal" && (
        <TerminalWorkspace
          customer={activeCustomer}
          onCreateSession={async () => {
            if (!activeCustomer) return;
            const visit = await api<VisitSession>("/api/v1/sessions", {
              method: "POST",
              token,
              body: { customer_id: activeCustomer.id, title: `${activeCustomer.company}售前拜访`, visit_type: "onsite" }
            });
            setSessions((items) => [visit, ...items]);
            setActiveSessionId(visit.id);
          }}
          onSessionEnded={(visit) => setSessions((items) => items.map((item) => item.id === visit.id ? visit : item))}
          onSupportCreated={(room) => {
            setSupportRooms((items) => [room, ...items.filter((item) => item.id !== room.id)]);
            navigate("support");
          }}
          session={activeSession}
          token={token}
        />
      )}

      {view === "mobile" && (
        <MobileAssistant
          customer={activeCustomer}
          session={activeSession}
          supportRooms={supportRooms}
          token={token}
        />
      )}

      {view === "support" && (
        <SupportCenter rooms={supportRooms} token={token} onRefresh={refreshWorkspace} />
      )}

      {view === "billing" && (
        <BillingCenter plans={plans} subscription={subscription} token={token} onPaid={(order) => {
          setNotice(`支付宝沙箱订单已支付：${formatMoney(order.amount_cents)}`);
          void api<Subscription>("/api/v1/billing/subscription", { token }).then(setSubscription);
        }} />
      )}

      {view === "review" && <PrototypeReview />}
    </main>
  );
}

function AuthScreen({ onAuthed, plans }: { onAuthed: (auth: AuthState) => void; plans: SubscriptionPlan[] }) {
  const [mode, setMode] = useState<AuthMode>("login");
  const [form, setForm] = useState({
    tenant_name: "慧深智能",
    name: "销售负责人",
    email: "demo@zhishoutong.local",
    phone: "13800000000",
    password: "demo123456"
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setError("");
    setLoading(true);
    try {
      const path = mode === "login" ? "/api/v1/auth/login" : "/api/v1/auth/register";
      const body = mode === "login" ? { email: form.email, password: form.password } : form;
      onAuthed(await api<AuthState>(path, { method: "POST", body }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "登录失败");
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="zst-auth-page">
      <section className="zst-auth-hero">
        <div className="zst-auth-copy">
          <span className="zst-kicker"><ShieldCheck size={18} /> SaaS售前作战平台</span>
          <h1>智售通 AI数字人售前终端</h1>
          <p>开放注册团队，7天试用；客户池、PPT宣讲、知识库问答、音视频专家支援和会后纪要在同一个拜访会话里沉淀。</p>
          <div className="zst-auth-metrics">
            <span><strong>7天</strong>专业版试用</span>
            <span><strong>多租户</strong>团队隔离</span>
            <span><strong>WebRTC</strong>音视频支援</span>
          </div>
        </div>
        <form className="zst-auth-card" onSubmit={submit}>
          <div className="zst-segmented">
            <button className={mode === "login" ? "active" : ""} type="button" onClick={() => setMode("login")}>登录</button>
            <button className={mode === "register" ? "active" : ""} type="button" onClick={() => setMode("register")}>注册团队</button>
          </div>
          {mode === "register" && (
            <>
              <label>团队名称<input value={form.tenant_name} onChange={(event) => setForm({ ...form, tenant_name: event.target.value })} /></label>
              <label>姓名<input value={form.name} onChange={(event) => setForm({ ...form, name: event.target.value })} /></label>
              <label>手机号<input value={form.phone} onChange={(event) => setForm({ ...form, phone: event.target.value })} /></label>
            </>
          )}
          <label>邮箱<input value={form.email} onChange={(event) => setForm({ ...form, email: event.target.value })} /></label>
          <label>密码<input type="password" value={form.password} onChange={(event) => setForm({ ...form, password: event.target.value })} /></label>
          {error && <p className="zst-error">{error}</p>}
          <button className="zst-primary" disabled={loading} type="submit">{loading ? "处理中..." : mode === "login" ? "进入客户池" : "创建团队并试用"}</button>
          <p className="zst-auth-hint">演示账号：demo@zhishoutong.local / demo123456</p>
        </form>
      </section>
      <section className="zst-plan-strip">
        {(plans.length ? plans : defaultPlans).map((plan) => (
          <article key={plan.code}>
            <strong>{plan.name}</strong>
            <span>{formatMoney(plan.monthly_price_cents)}/月 · {formatMoney(plan.yearly_price_cents)}/年</span>
            <small>{plan.max_users}个账号 · {plan.max_customers}个客户</small>
          </article>
        ))}
      </section>
    </main>
  );
}

function CustomerWorkspace({
  activeCustomerId,
  customers,
  onCreate,
  onCreateSession,
  onRefresh,
  onSelect,
  sessions
}: {
  activeCustomerId: string;
  customers: Customer[];
  onCreate: (payload: Partial<Customer>) => Promise<void>;
  onCreateSession: (customer: Customer) => Promise<void>;
  onRefresh: () => Promise<void>;
  onSelect: (id: string) => void;
  sessions: VisitSession[];
}) {
  const [query, setQuery] = useState("");
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({
    name: "张总",
    company: "华东制造集团",
    industry: "高端制造",
    contact_name: "张总",
    contact_title: "信息化负责人",
    phone: "13800000000",
    stage: "qualified",
    demand_summary: "关注私有化部署、实施周期和总体拥有成本。"
  });
  const visible = customers.filter((item) => `${item.company}${item.name}${item.contact_name}${item.stage}`.includes(query.trim()));

  return (
    <section className="zst-workspace">
      <header className="zst-section-head">
        <div>
          <span className="zst-kicker"><Users size={18} /> 登录后客户池</span>
          <h2>客户池</h2>
          <p>从客户档案进入拜访会话，所有 PPT、问答、支援和纪要都绑定到客户。</p>
        </div>
        <div className="zst-actions">
          <button className="zst-ghost" type="button" onClick={() => void onRefresh()}><RefreshCw size={18} />刷新</button>
          <button className="zst-primary" type="button" onClick={() => setShowForm((value) => !value)}><Plus size={18} />新建客户</button>
        </div>
      </header>

      <div className="zst-toolbar">
        <Search size={18} />
        <input placeholder="搜索公司、联系人、阶段" value={query} onChange={(event) => setQuery(event.target.value)} />
        <span>{visible.length} 个客户</span>
      </div>

      {showForm && (
        <form className="zst-inline-form" onSubmit={(event) => {
          event.preventDefault();
          void onCreate(form).then(() => setShowForm(false));
        }}>
          {(["name", "company", "industry", "contact_name", "contact_title", "phone", "stage"] as const).map((key) => (
            <label key={key}>{fieldLabel(key)}<input value={form[key]} onChange={(event) => setForm({ ...form, [key]: event.target.value })} /></label>
          ))}
          <label className="wide">需求摘要<input value={form.demand_summary} onChange={(event) => setForm({ ...form, demand_summary: event.target.value })} /></label>
          <button className="zst-primary" type="submit"><Save size={18} />保存客户</button>
        </form>
      )}

      <div className="zst-customer-grid">
        {visible.map((customer) => {
          const lastSession = sessions.find((item) => item.customer_id === customer.id);
          return (
            <article className={customer.id === activeCustomerId ? "active" : ""} key={customer.id} onClick={() => onSelect(customer.id)}>
              <div className="zst-card-head">
                <span className="zst-avatar">{customer.company.slice(0, 1)}</span>
                <div>
                  <h3>{customer.company}</h3>
                  <p>{customer.contact_name || customer.name} · {customer.contact_title || "客户联系人"}</p>
                </div>
              </div>
              <p>{customer.demand_summary || customer.notes || "暂无需求摘要"}</p>
              <div className="zst-tags">
                <span>{customer.industry || "未填写行业"}</span>
                <span>{stageText(customer.stage)}</span>
                <span>{lastSession ? `最近：${sessionStatusText(lastSession.status)}` : "未拜访"}</span>
              </div>
              <button className="zst-card-action" type="button" onClick={(event) => { event.stopPropagation(); void onCreateSession(customer); }}>
                创建拜访 <ChevronRight size={18} />
              </button>
            </article>
          );
        })}
        {visible.length === 0 && <EmptyState title="还没有客户" description="新建第一个客户后即可进入 AI 售前终端。" />}
      </div>
    </section>
  );
}

function TerminalWorkspace({
  customer,
  onCreateSession,
  onSessionEnded,
  onSupportCreated,
  session,
  token
}: {
  customer?: Customer;
  onCreateSession: () => Promise<void>;
  onSessionEnded: (session: VisitSession) => void;
  onSupportCreated: (room: SupportRoom) => void;
  session?: VisitSession;
  token: string;
}) {
  const [deck, setDeck] = useState<TerminalDeck | null>(null);
  const [narration, setNarration] = useState<NarrationPlanResponse | null>(null);
  const [reviewPlan, setReviewPlan] = useState<NarrationPlanDocument | null>(null);
  const [renderJob, setRenderJob] = useState<AvatarRenderJobResponse | null>(null);
  const [playback, setPlayback] = useState<PlaybackState | null>(null);
  const [voiceStyles, setVoiceStyles] = useState<VoiceStyleProfile[]>(defaultVoiceStyles);
  const [voiceStyleId, setVoiceStyleId] = useState("professional_consultant");
  const [activeSegmentIndex, setActiveSegmentIndex] = useState(0);
  const [script, setScript] = useState("");
  const [messages, setMessages] = useState<ChatMessage[]>([
    { role: "assistant", content: "您好，我是智售通真人数字人。请先上传PPT，我会生成结构化宣讲方案，审稿批准后再正式开讲。" }
  ]);
  const [question, setQuestion] = useState("这个方案的实施周期和私有化部署成本怎么评估？");
  const [insight, setInsight] = useState<Insight | null>(null);
  const [loading, setLoading] = useState("");
  const [error, setError] = useState("");
  const currentSegment = reviewPlan?.segments?.[activeSegmentIndex];
  const currentSlide = currentSegment
    ? deck?.slides.find((slide) => slide.index === currentSegment.slide_index) || deck?.slides[activeSegmentIndex]
    : deck?.slides[activeSegmentIndex];
  const activeAvatarAsset = renderJob?.assets.find((asset) => asset.segment_id === currentSegment?.id) || renderJob?.assets[activeSegmentIndex];
  const canReview = Boolean(narration && reviewPlan);
  const canApprove = Boolean(canReview && narration?.status !== "ready" && narration?.status !== "presenting");
  const canStart = Boolean(narration?.status === "ready" || playback?.status === "completed");
  const canResume = playback?.status === "paused" || playback?.status === "interrupted";
  const canPause = playback?.status === "presenting";

  useEffect(() => {
    void api<VoiceStyleProfile[]>("/api/v1/voice/styles")
      .then((items) => {
        if (items.length) setVoiceStyles(items);
      })
      .catch(() => setVoiceStyles(defaultVoiceStyles));
  }, []);

  useEffect(() => {
    const run = { cancelled: false };
    void restoreSessionState(run);
    return () => {
      run.cancelled = true;
    };
  }, [session?.id, customer?.id, token]);

  useEffect(() => {
    setScript(currentSegment?.script || "");
  }, [currentSegment?.id]);

  if (!customer) {
    return (
      <section className="zst-workspace">
        <EmptyState title="请先选择客户" description="从客户池选择客户并创建拜访会话，再进入 AI 售前终端。" />
      </section>
    );
  }

  return (
    <section className="zst-terminal">
      <header className="zst-terminal-top">
        <div>
          <span className="zst-kicker"><MonitorPlay size={18} /> AI售前终端</span>
          <h2>{customer.company}</h2>
          <p>{session ? `${session.title} · ${sessionStatusText(session.status)}` : "尚未创建拜访会话"} · {playbackStatusText(playback?.status || narration?.status || "idle")}</p>
        </div>
        <div className="zst-actions">
          {!session && <button className="zst-primary" type="button" onClick={() => void onCreateSession()}><Plus size={18} />创建拜访</button>}
          {session && <select className="zst-select" value={voiceStyleId} onChange={(event) => setVoiceStyleId(event.target.value)}>
            {voiceStyles.map((style) => <option key={style.id} value={style.id}>{style.name}</option>)}
          </select>}
          {session && <button className="zst-ghost" type="button" onClick={() => void endVisit()}><Check size={18} />结束并生成纪要</button>}
        </div>
      </header>

      {error && <button className="zst-toast error" type="button" onClick={() => setError("")}>{error}</button>}

      <div className="zst-terminal-grid">
        <aside className="zst-slide-rail">
          <label className={`zst-upload ${!session ? "disabled" : ""}`}>
            <Upload size={20} />
            <span>{uploadLabel(loading)}</span>
            <input type="file" accept=".ppt,.pptx,.pdf" onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) void uploadDeck(file);
              event.target.value = "";
            }} disabled={!session || Boolean(loading)} />
          </label>
          {(reviewPlan?.segments ?? []).map((segment, index) => (
            <button className={index === activeSegmentIndex ? "active" : ""} key={segment.id} type="button" onClick={() => goSegment(index)}>
              <span>{segment.slide_index}</span>
              <strong>{segment.title || `第${segment.slide_index}页`}</strong>
              <small>{segment.duration_seconds}s · {segment.avatar_action}</small>
            </button>
          ))}
          {!reviewPlan && (deck?.slides ?? []).map((slide, index) => (
            <button className={index === activeSegmentIndex ? "active" : ""} key={slide.id} type="button" onClick={() => setActiveSegmentIndex(index)}>
              <span>{slide.index}</span>
              <strong>{slide.notes.slice(0, 32) || `第${slide.index}页`}</strong>
            </button>
          ))}
        </aside>

        <main className="zst-stage">
          <div className="zst-commercial-stage">
            <div className="zst-ppt-frame">
              {currentSlide ? (
                <img alt={`第${currentSlide.index}页`} src={resolveAssetUrl(currentSlide.image_url || currentSlide.imageUrl)} />
              ) : (
                <div className="zst-ppt-empty">
                  <Sparkles size={54} />
                  <h3>上传PPT生成正式宣讲</h3>
                  <p>上传后会自动生成开场、转场、重点、互动问题和收尾引导。</p>
                </div>
              )}
              <div className="zst-ppt-controls">
                <button type="button" onClick={() => void playbackAction("previous")} disabled={!reviewPlan}>上一段</button>
                {canPause ? (
                  <button className="round" type="button" onClick={() => void playbackAction("pause")}><Pause size={20} /></button>
                ) : (
                  <button className="round" type="button" onClick={() => void playbackAction(canResume ? "resume" : "start")} disabled={!canStart && !canResume}><Play size={20} /></button>
                )}
                <button type="button" onClick={() => void playbackAction("next")} disabled={!reviewPlan}>下一段</button>
                <span>{reviewPlan ? `${activeSegmentIndex + 1}/${reviewPlan.segments.length}` : "0/0"}</span>
                <button type="button" disabled={!currentSegment}><PenLine size={18} />标注</button>
                <button type="button" disabled={!currentSlide}><Maximize2 size={18} />全屏</button>
              </div>
            </div>
            <div className={`zst-avatar-video ${playback?.status === "presenting" ? "speaking" : playback?.status === "interrupted" ? "listening" : ""}`}>
              <div className="zst-avatar-screen">
                <span className="zst-live-badge">{renderJob?.provider === "mock" ? "模拟真人数字人" : "真人数字人"}</span>
                <div className="zst-video-person">
                  <span className="head" />
                  <span className="body" />
                  <span className="mouth" />
                </div>
              </div>
              <div className="zst-avatar-caption">
                <strong>{voiceStyles.find((style) => style.id === voiceStyleId)?.name || "专业顾问"}</strong>
                <span>{playbackStatusText(playback?.status || narration?.status || "idle")}</span>
                {activeAvatarAsset && (
                  <small>{activeAvatarAsset.tts_mode === "xunfei_tts" ? "讯飞TTS已生成" : "语音降级模拟"} · {activeAvatarAsset.voice || "默认音色"}</small>
                )}
              </div>
            </div>
          </div>

          <section className="zst-script-card">
            <header>
              <div>
                <h3>结构化宣讲审稿</h3>
                <span>{narration ? narrationStatusText(narration.status) : "上传PPT后自动生成"}</span>
              </div>
              <div className="zst-actions">
                <button type="button" disabled={!canReview || Boolean(loading)} onClick={() => void saveReview()}><Save size={18} />保存审稿</button>
                <button className="zst-primary" type="button" disabled={!canApprove || Boolean(loading)} onClick={() => void approveNarration()}><Check size={18} />批准并渲染</button>
              </div>
            </header>
            {reviewPlan && (
              <div className="zst-narration-meta">
                <p><strong>开场：</strong>{reviewPlan.opening}</p>
                <p><strong>收尾：</strong>{reviewPlan.closing}</p>
              </div>
            )}
            <textarea value={script} onChange={(event) => updateSegmentScript(event.target.value)} placeholder="这里会显示当前段落的正式宣讲话术，可审稿后批准播放..." />
            {currentSegment && (
              <div className="zst-cue-row">
                {currentSegment.emphasis.map((item) => <span key={item}>{item}</span>)}
                {currentSegment.interaction_question && <span>互动：{currentSegment.interaction_question}</span>}
              </div>
            )}
          </section>
        </main>

        <aside className="zst-qa-panel">
          <header><h3>实时问答</h3><span>敏感问题参考口径 + 转人工</span></header>
          <div className="zst-chat-log">
            {messages.map((message, index) => (
              <article className={`zst-chat-msg ${message.role}`} key={`${message.role}-${index}`}>
                <CircleUserRound size={22} />
                <p>{message.content}</p>
              </article>
            ))}
          </div>
          <form className="zst-chat-input" onSubmit={(event) => { event.preventDefault(); void ask(); }}>
            <input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="输入客户问题" />
            <button type="submit"><SendHorizontal size={18} /></button>
          </form>
          {playback?.status === "interrupted" && (
            <button className="zst-primary full" type="button" onClick={() => void playbackAction("resume")}>
              从断点继续宣讲
            </button>
          )}
          <button className="zst-danger" type="button" onClick={() => void createSupport()}><Headphones size={18} />紧急接管 / 远程支援</button>
        </aside>
      </div>

      {insight && (
        <section className="zst-insight-row">
          <Metric label="成交意向" value={`${insight.lead_score}%`} />
          <ListBlock title="关注点" items={insight.pain_points || insight.opportunities || []} />
          <ListBlock title="风险" items={insight.risks || []} />
          <ListBlock title="下一步" items={insight.action_items || []} />
        </section>
      )}
    </section>
  );

  async function uploadDeck(file: File) {
    if (!session || !customer) {
      setError("请先创建拜访会话，再上传PPT。");
      return;
    }
    setLoading("uploading");
    setError("");
    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("session_id", session.id);
      formData.append("customer_id", customer.id);
      const uploaded = await apiForm<PresentationDeckResponse>("/api/v1/presentation/decks", formData, token);
      setDeck({ id: uploaded.id, title: uploaded.title, slides: uploaded.slides });
      setActiveSegmentIndex(0);
      setLoading("generating");
      await generateNarration(uploaded.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "PPT上传或宣讲生成失败");
    } finally {
      setLoading("");
    }
  }

  async function generateNarration(deckId: string) {
    if (!session || !customer) return;
    const generated = await api<NarrationPlanResponse>(`/api/v1/presentation/decks/${deckId}/narration/generate`, {
      method: "POST",
      token,
      body: { session_id: session.id, customer_id: customer.id, voice_style_id: voiceStyleId }
    });
    setNarration(generated);
    setReviewPlan(generated.plan);
    setScript(generated.plan.segments[0]?.script || "");
    setMessages((items) => [...items, { role: "assistant", content: "已生成结构化宣讲方案，请先审稿。批准后我会进入真人数字人模拟渲染并开始正式宣讲。" }]);
  }

  async function saveScript() {
    if (!session || !deck || !currentSlide) return;
    await api<SlideScript>("/api/v1/presentation/scripts", {
      method: "POST",
      token,
      body: { session_id: session.id, deck_id: deck.id, slide_index: currentSlide.index, title: deck.title, script }
    });
  }

  async function saveReview() {
    if (!narration || !reviewPlan) return;
    setLoading("reviewing");
    setError("");
    try {
      const saved = await api<NarrationPlanResponse>(`/api/v1/presentation/narration/${narration.id}`, {
        method: "PATCH",
        token,
        body: { plan: reviewPlan, voice_style_id: voiceStyleId }
      });
      setNarration(saved);
      setReviewPlan(saved.plan);
    } catch (err) {
      setError(err instanceof Error ? err.message : "保存审稿失败");
    } finally {
      setLoading("");
    }
  }

  async function approveNarration() {
    if (!narration || !reviewPlan) return;
    setLoading("rendering");
    setError("");
    try {
      await api<NarrationPlanResponse>(`/api/v1/presentation/narration/${narration.id}`, {
        method: "PATCH",
        token,
        body: { plan: reviewPlan, voice_style_id: voiceStyleId }
      });
      const approved = await api<NarrationApprovalResponse>(`/api/v1/presentation/narration/${narration.id}/approve`, {
        method: "POST",
        token,
        body: { voice_style_id: voiceStyleId }
      });
      setNarration(approved.plan);
      setReviewPlan(approved.plan.plan);
      setRenderJob(approved.render_job);
      setMessages((items) => [...items, { role: "assistant", content: "宣讲方案已批准，真人数字人模拟渲染完成。现在可以点击播放开始正式宣讲。" }]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "批准或渲染失败");
    } finally {
      setLoading("");
    }
  }

  async function playbackAction(action: "start" | "pause" | "resume" | "stop" | "interrupt" | "next" | "previous" | "jump", extra: Partial<PlaybackState> & { question?: string } = {}) {
    if (!session || !narration) return;
    const next = await api<PlaybackState>(`/api/v1/presentation/playback/${session.id}/${action}`, {
      method: "POST",
      token,
      body: { plan_id: narration.id, question: extra.question, segment_index: extra.segment_index ?? activeSegmentIndex }
    });
    setPlayback(next);
    setActiveSegmentIndex(next.segment_index);
    if (action === "start" || action === "resume") {
      setMessages((items) => [...items, { role: "assistant", content: `正在宣讲：${reviewPlan?.segments[next.segment_index]?.title || "当前段落"}` }]);
    }
  }

  function goSegment(index: number) {
    setActiveSegmentIndex(index);
    if (playback?.status === "presenting") void playbackAction("jump", { segment_index: index });
  }

  function updateSegmentScript(value: string) {
    setScript(value);
    setReviewPlan((plan) => {
      if (!plan) return plan;
      return {
        ...plan,
        segments: plan.segments.map((segment, index) => index === activeSegmentIndex ? { ...segment, script: value } : segment)
      };
    });
  }

  async function ask() {
    if (!session || !customer || !question.trim()) return;
    const text = question.trim();
    if (playback?.status === "presenting") {
      await playbackAction("interrupt", { question: text });
    }
    setMessages((items) => [...items, { role: "user", content: text }]);
    setQuestion("");
    const response = await api<ChatResponse>("/api/v1/chat", {
      method: "POST",
      token,
      body: { question: text, session_id: session.id, customer_id: customer.id }
    });
    setMessages((items) => [...items, { role: "assistant", content: response.answer, confidence: response.confidence, redirect: response.redirect }]);
  }

  async function createSupport() {
    if (!session) return;
    const room = await api<SupportRoom>("/api/v1/support/rooms", {
      method: "POST",
      token,
      body: { session_id: session.id, topic: "客户现场紧急支援", question: question || "客户需要专家协助确认方案。" }
    });
    onSupportCreated(room);
  }

  async function endVisit() {
    if (!session) return;
    const ended = await api<VisitSession>(`/api/v1/sessions/${session.id}/end`, {
      method: "POST",
      token,
      body: { extra_notes: script }
    });
    onSessionEnded(ended);
    const nextInsight = await api<Insight>(`/api/v1/sessions/${session.id}/insight`, { token });
    setInsight(nextInsight);
  }

  async function restoreSessionState(run: { cancelled: boolean }) {
    if (!session || !customer) {
      setDeck(null);
      setNarration(null);
      setReviewPlan(null);
      setRenderJob(null);
      setPlayback(null);
      setActiveSegmentIndex(0);
      setScript("");
      return;
    }

    setLoading((value) => value || "restoring");
    try {
      const deckParams = new URLSearchParams({ session_id: session.id, customer_id: customer.id });
      const decks = await api<PresentationDeckResponse[]>(`/api/v1/presentation/decks?${deckParams.toString()}`, { token });
      if (run.cancelled) return;

      const latestDeck = decks[0];
      if (!latestDeck) {
        setDeck(null);
        setNarration(null);
        setReviewPlan(null);
        setRenderJob(null);
        setPlayback(null);
        setActiveSegmentIndex(0);
        setScript("");
        return;
      }

      setDeck({ id: latestDeck.id, title: latestDeck.title, slides: latestDeck.slides });
      const narrationParams = new URLSearchParams({ session_id: session.id, customer_id: customer.id, deck_id: latestDeck.id });
      const plans = await api<NarrationPlanResponse[]>(`/api/v1/presentation/narration?${narrationParams.toString()}`, { token });
      if (run.cancelled) return;

      const latestPlan = plans[0];
      if (!latestPlan) {
        setNarration(null);
        setReviewPlan(null);
        setRenderJob(null);
        setPlayback(null);
        setActiveSegmentIndex(0);
        setScript("");
        return;
      }

      setNarration(latestPlan);
      setReviewPlan(latestPlan.plan);
      setVoiceStyleId(latestPlan.voice_style_id || "professional_consultant");

      let nextSegmentIndex = latestPlan.current_segment_index || 0;
      try {
        const nextPlayback = await api<PlaybackState>(`/api/v1/presentation/playback/${session.id}`, { token });
        if (!run.cancelled && nextPlayback.plan_id === latestPlan.id) {
          setPlayback(nextPlayback);
          nextSegmentIndex = nextPlayback.segment_index;
        }
      } catch {
        if (!run.cancelled) setPlayback(null);
      }

      const maxIndex = Math.max(0, latestPlan.plan.segments.length - 1);
      const clampedIndex = Math.min(Math.max(0, nextSegmentIndex), maxIndex);
      setActiveSegmentIndex(clampedIndex);
      setScript(latestPlan.plan.segments[clampedIndex]?.script || "");

      if (["ready", "presenting", "interrupted", "completed"].includes(latestPlan.status)) {
        const job = await api<AvatarRenderJobResponse>(`/api/v1/avatar/render-jobs/${latestPlan.id}`, { token }).catch(() => null);
        if (!run.cancelled) setRenderJob(job);
      } else {
        setRenderJob(null);
      }
    } catch (err) {
      if (!run.cancelled) setError(err instanceof Error ? err.message : "恢复宣讲会话失败");
    } finally {
      if (!run.cancelled) setLoading((value) => value === "restoring" ? "" : value);
    }
  }
}

function MobileAssistant({ customer, session, supportRooms, token }: { customer?: Customer; session?: VisitSession; supportRooms: SupportRoom[]; token: string }) {
  const [insight, setInsight] = useState<Insight | null>(null);
  useEffect(() => {
    if (session) void api<Insight>(`/api/v1/sessions/${session.id}/insight`, { token }).then(setInsight).catch(() => undefined);
  }, [session?.id, token]);

  return (
    <section className="zst-mobile-page">
      <div className="zst-phone">
        <header>
          <span>9:41</span>
          <strong>智售通</strong>
          <Mic size={18} />
        </header>
        <section className="zst-mobile-card hero">
          <p>当前客户</p>
          <h3>{customer?.company || "未选择客户"}</h3>
          <span>{session ? sessionStatusText(session.status) : "暂无拜访"}</span>
        </section>
        <section className="zst-mobile-card">
          <h4>客户洞察</h4>
          <Metric label="成交意向" value={`${insight?.lead_score ?? 50}%`} />
          {(insight?.risks?.length ? insight.risks : ["价格和交付周期需销售确认。"]).map((item) => <p key={item}>{item}</p>)}
        </section>
        <section className="zst-mobile-card">
          <h4>远程支援</h4>
          {supportRooms.slice(0, 3).map((room) => <p key={room.id}>{room.topic} · {supportStatusText(room.status)}</p>)}
          {supportRooms.length === 0 && <p>暂无支援房间</p>}
        </section>
        <footer>
          <button type="button"><Pause size={18} />暂停</button>
          <button className="primary" type="button"><Headphones size={18} />支援</button>
          <button type="button"><BarChart3 size={18} />洞察</button>
        </footer>
      </div>
    </section>
  );
}

function SupportCenter({ onRefresh, rooms, token }: { onRefresh: () => Promise<void>; rooms: SupportRoom[]; token: string }) {
  const [activeRoomId, setActiveRoomId] = useState(rooms[0]?.id || "");
  const activeRoom = rooms.find((room) => room.id === activeRoomId) || rooms[0];
  useEffect(() => {
    if (!activeRoomId && rooms[0]) setActiveRoomId(rooms[0].id);
  }, [rooms, activeRoomId]);

  return (
    <section className="zst-workspace support-layout">
      <header className="zst-section-head">
        <div>
          <span className="zst-kicker"><Video size={18} /> WebRTC音视频支援</span>
          <h2>专家支援中心</h2>
          <p>销售端和专家端进入同一房间，通过后端信令交换 offer、answer 和 ICE candidate。</p>
        </div>
        <button className="zst-ghost" type="button" onClick={() => void onRefresh()}><RefreshCw size={18} />刷新房间</button>
      </header>
      <div className="zst-support-grid">
        <aside className="zst-room-list">
          {rooms.map((room) => (
            <button className={room.id === activeRoom?.id ? "active" : ""} key={room.id} type="button" onClick={() => setActiveRoomId(room.id)}>
              <strong>{room.topic}</strong>
              <span>{supportStatusText(room.status)} · {room.question.slice(0, 24)}</span>
            </button>
          ))}
          {rooms.length === 0 && <EmptyState title="暂无支援房间" description="在 AI 终端点击紧急支援后会生成房间。" />}
        </aside>
        {activeRoom ? <VideoSupportPanel room={activeRoom} token={token} /> : <div className="zst-video-panel"><EmptyState title="请选择房间" description="选择一个支援房间后开始音视频连接。" /></div>}
      </div>
    </section>
  );
}

function VideoSupportPanel({ room, token }: { room: SupportRoom; token: string }) {
  const localRef = useRef<HTMLVideoElement | null>(null);
  const remoteRef = useRef<HTMLVideoElement | null>(null);
  const socketRef = useRef<WebSocket | null>(null);
  const peerRef = useRef<RTCPeerConnection | null>(null);
  const [status, setStatus] = useState("未连接");
  const [error, setError] = useState("");

  const connect = async () => {
    setError("");
    try {
      const ice = await api<{ ice_servers: RTCIceServer[] }>("/api/v1/support/ice", { token });
      const stream = await navigator.mediaDevices.getUserMedia({ video: true, audio: true });
      if (localRef.current) localRef.current.srcObject = stream;
      const peer = new RTCPeerConnection({ iceServers: ice.ice_servers });
      peerRef.current = peer;
      stream.getTracks().forEach((track) => peer.addTrack(track, stream));
      peer.ontrack = (event) => {
        if (remoteRef.current) remoteRef.current.srcObject = event.streams[0];
      };
      const socket = new WebSocket(`${WS_BASE_URL}/ws/support/${room.id}?token=${encodeURIComponent(token)}`);
      socketRef.current = socket;
      socket.onopen = async () => {
        setStatus("等待专家接入");
        const offer = await peer.createOffer();
        await peer.setLocalDescription(offer);
        socket.send(JSON.stringify({ type: "offer", sdp: offer }));
        await api<SupportRoom>(`/api/v1/support/rooms/${room.id}`, { method: "PATCH", token, body: { status: "in_call" } }).catch(() => undefined);
      };
      socket.onmessage = async (event) => {
        const payload = JSON.parse(event.data);
        if (payload.type === "offer") {
          await peer.setRemoteDescription(payload.sdp);
          const answer = await peer.createAnswer();
          await peer.setLocalDescription(answer);
          socket.send(JSON.stringify({ type: "answer", sdp: answer }));
          setStatus("已接入");
        }
        if (payload.type === "answer") {
          await peer.setRemoteDescription(payload.sdp);
          setStatus("已接入");
        }
        if (payload.type === "candidate" && payload.candidate) {
          await peer.addIceCandidate(payload.candidate);
        }
      };
      peer.onicecandidate = (event) => {
        if (event.candidate && socket.readyState === WebSocket.OPEN) {
          socket.send(JSON.stringify({ type: "candidate", candidate: event.candidate }));
        }
      };
    } catch (err) {
      setError(err instanceof Error ? err.message : "音视频连接失败");
      setStatus("连接失败");
    }
  };

  const disconnect = () => {
    socketRef.current?.close();
    peerRef.current?.close();
    [localRef.current, remoteRef.current].forEach((video) => {
      const stream = video?.srcObject as MediaStream | null;
      stream?.getTracks().forEach((track) => track.stop());
      if (video) video.srcObject = null;
    });
    setStatus("已结束");
  };

  return (
    <section className="zst-video-panel">
      <header><h3>{room.topic}</h3><span>{status}</span></header>
      <div className="zst-video-grid">
        <video ref={localRef} autoPlay muted playsInline />
        <video ref={remoteRef} autoPlay playsInline />
      </div>
      {error && <p className="zst-error">{error}</p>}
      <div className="zst-actions">
        <button className="zst-primary" type="button" onClick={() => void connect()}><Video size={18} />开始通话</button>
        <button className="zst-ghost" type="button" onClick={disconnect}>结束</button>
      </div>
      <p className="zst-support-note"><AlertTriangle size={16} />公网环境需要有效 STUN/TURN；未配置 TURN 时，部分企业网络可能无法建立直连。</p>
    </section>
  );
}

function BillingCenter({ onPaid, plans, subscription, token }: { onPaid: (order: PaymentOrder) => void; plans: SubscriptionPlan[]; subscription: Subscription | null; token: string }) {
  const [cycle, setCycle] = useState<"monthly" | "yearly">("yearly");
  const [loading, setLoading] = useState("");

  const pay = async (plan: SubscriptionPlan) => {
    setLoading(plan.id);
    try {
      const order = await api<PaymentOrder>("/api/v1/billing/orders", { method: "POST", token, body: { plan_id: plan.id, billing_cycle: cycle } });
      const paid = await api<PaymentOrder>(order.checkout_url, { method: "POST", token });
      onPaid(paid);
    } finally {
      setLoading("");
    }
  };

  return (
    <section className="zst-workspace">
      <header className="zst-section-head">
        <div>
          <span className="zst-kicker"><CreditCard size={18} /> 支付宝沙箱/模拟支付</span>
          <h2>套餐与订阅</h2>
          <p>首版完成订单、支付回调模拟和订阅状态闭环，生产密钥后续放入 `.env`。</p>
        </div>
        <div className="zst-segmented compact">
          <button className={cycle === "monthly" ? "active" : ""} type="button" onClick={() => setCycle("monthly")}>月付</button>
          <button className={cycle === "yearly" ? "active" : ""} type="button" onClick={() => setCycle("yearly")}>年付</button>
        </div>
      </header>
      <div className="zst-billing-status">
        当前订阅：<strong>{subscription?.status || "trial"}</strong>
        <span>{subscription?.trial_ends_at ? `试用到 ${formatDate(subscription.trial_ends_at)}` : "订阅状态会随支付更新"}</span>
      </div>
      <div className="zst-plan-grid">
        {(plans.length ? plans : defaultPlans).map((plan) => (
          <article key={plan.id}>
            <h3>{plan.name}</h3>
            <strong>{formatMoney(cycle === "yearly" ? plan.yearly_price_cents : plan.monthly_price_cents)}</strong>
            <p>{plan.max_users}个账号 · {plan.max_customers}个客户</p>
            {parseFeatures(plan.features_json).map((feature) => <span key={feature}><Check size={16} />{feature}</span>)}
            <button className="zst-primary" disabled={loading === plan.id} type="button" onClick={() => void pay(plan)}>
              {loading === plan.id ? "支付中..." : "支付宝沙箱支付"}
            </button>
          </article>
        ))}
      </div>
    </section>
  );
}

function PrototypeReview() {
  return (
    <section className="zst-workspace">
      <EmptyState title="原型评审入口已隐藏" description="正式导航不展示原型合集；可通过 #/review 临时查看验收入口。" />
    </section>
  );
}

function NavButton({ active, icon, label, onClick }: { active: boolean; icon: ReactNode; label: string; onClick: () => void }) {
  return <button className={active ? "active" : ""} type="button" onClick={onClick}>{icon}{label}</button>;
}

function EmptyState({ description, title }: { description: string; title: string }) {
  return <div className="zst-empty"><Sparkles size={42} /><h3>{title}</h3><p>{description}</p></div>;
}

function Metric({ label, value }: { label: string; value: string }) {
  return <div className="zst-metric"><span>{label}</span><strong>{value}</strong></div>;
}

function ListBlock({ items, title }: { items: string[]; title: string }) {
  return <div className="zst-list-block"><strong>{title}</strong>{items.length ? items.slice(0, 3).map((item) => <span key={item}>{item}</span>) : <span>暂无</span>}</div>;
}

async function api<T>(path: string, options: { method?: string; token?: string; body?: unknown } = {}): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: options.method || "GET",
    headers: {
      "Content-Type": "application/json",
      ...(options.token ? { Authorization: `Bearer ${options.token}` } : {})
    },
    body: options.body ? JSON.stringify(options.body) : undefined
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => undefined);
    throw new Error(detail?.detail || `请求失败：${response.status}`);
  }
  return response.json() as Promise<T>;
}

async function apiForm<T>(path: string, formData: FormData, token: string): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : undefined,
    body: formData
  });
  if (!response.ok) {
    const detail = await response.json().catch(() => undefined);
    throw new Error(detail?.detail || `上传失败：${response.status}`);
  }
  return response.json() as Promise<T>;
}

function loadAuth(): AuthState | null {
  try {
    return JSON.parse(localStorage.getItem(AUTH_KEY) || "null") as AuthState | null;
  } catch {
    return null;
  }
}

function saveAuth(auth: AuthState) {
  localStorage.setItem(AUTH_KEY, JSON.stringify(auth));
}

async function fetchPublicPlans() {
  return api<SubscriptionPlan[]>("/api/v1/plans");
}

function resolveAssetUrl(url?: string) {
  if (!url) return "";
  if (/^(https?:)?\/\//.test(url) || url.startsWith("data:") || url.startsWith("blob:")) return url;
  return `${API_BASE_URL}${url}`;
}

function roleText(role: string) {
  const labels: Record<string, string> = { owner: "企业Owner", admin: "管理员", sales: "销售", expert: "专家" };
  return labels[role] || role;
}

function stageText(stage: string) {
  const labels: Record<string, string> = { new: "新线索", qualified: "已确认需求", proposal: "方案中", negotiation: "商务谈判", won: "已成交" };
  return labels[stage] || stage;
}

function sessionStatusText(status: string) {
  const labels: Record<string, string> = { active: "进行中", completed: "已完成", paused: "已暂停" };
  return labels[status] || status;
}

function narrationStatusText(status: string) {
  const labels: Record<string, string> = {
    draft: "草稿",
    reviewed: "待审稿确认",
    approved: "已批准",
    rendering: "数字人渲染中",
    ready: "可播放",
    presenting: "宣讲中",
    interrupted: "问答打断",
    completed: "已完成"
  };
  return labels[status] || status;
}

function uploadLabel(loading: string) {
  const labels: Record<string, string> = {
    uploading: "转换中...",
    generating: "生成宣讲中...",
    restoring: "恢复会话中...",
  };
  return labels[loading] || "上传PPT/PDF";
}

function playbackStatusText(status: string) {
  const labels: Record<string, string> = {
    idle: "待上传",
    draft: "草稿",
    reviewed: "待审稿",
    ready: "待播放",
    presenting: "正式宣讲中",
    paused: "已暂停",
    interrupted: "问答打断中",
    completed: "已完成"
  };
  return labels[status] || status;
}

function supportStatusText(status: string) {
  const labels: Record<string, string> = { waiting: "等待专家", in_call: "通话中", connected: "已接入", ended: "已结束", failed: "连接失败" };
  return labels[status] || status;
}

function subscriptionText(subscription: Subscription | null, tenant: Tenant) {
  if (subscription?.status === "active") return "订阅有效";
  if (subscription?.trial_ends_at || tenant.trial_ends_at) return `试用至 ${formatDate(subscription?.trial_ends_at || tenant.trial_ends_at || "")}`;
  return tenant.status || "trial";
}

function fieldLabel(key: string) {
  const labels: Record<string, string> = { name: "客户简称", company: "客户公司", industry: "行业", contact_name: "联系人", contact_title: "职位", phone: "电话", stage: "阶段" };
  return labels[key] || key;
}

function formatMoney(cents: number) {
  return `¥${Math.round(cents / 100).toLocaleString("zh-CN")}`;
}

function formatDate(value: string) {
  if (!value) return "";
  return new Date(value).toLocaleDateString("zh-CN");
}

function parseFeatures(value: string) {
  try {
    const data = JSON.parse(value);
    return Array.isArray(data) ? data.map(String) : [];
  } catch {
    return [];
  }
}

const defaultPlans: SubscriptionPlan[] = [
  {
    id: "plan-professional",
    name: "专业版",
    code: "professional",
    monthly_price_cents: 9800,
    yearly_price_cents: 98000,
    currency: "CNY",
    max_users: 20,
    max_customers: 2000,
    features_json: '["客户池","AI宣讲","知识库问答","客户洞察","音视频远程支援"]',
    active: true
  }
];

const defaultVoiceStyles: VoiceStyleProfile[] = [
  {
    id: "professional_consultant",
    name: "专业顾问",
    description: "正式、清晰、可信，适合标准售前宣讲。",
    voice: "xiaoyan",
    rate: 1,
    speed: 52,
    pitch: 50,
    volume: 74
  },
  {
    id: "tech_presenter",
    name: "科技讲解",
    description: "节奏更利落，突出架构、集成和技术价值。",
    voice: "aisjiuxu",
    rate: 1.08,
    speed: 58,
    pitch: 54,
    volume: 72
  },
  {
    id: "warm_service",
    name: "温和服务",
    description: "亲和、耐心，适合接待、引导和客户答疑。",
    voice: "xiaoyan",
    rate: 0.94,
    speed: 46,
    pitch: 48,
    volume: 70
  },
  {
    id: "senior_expert",
    name: "沉稳专家",
    description: "稳重、有判断力，适合高层汇报和关键异议处理。",
    voice: "aisxping",
    rate: 0.9,
    speed: 43,
    pitch: 44,
    volume: 76
  }
];

export default AppShell;
