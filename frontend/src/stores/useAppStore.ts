import { create } from "zustand";

export type AppStatus = "idle" | "presenting" | "qa" | "demo" | "summary" | "takeover";
export type AppMode = "presentation" | "qa";
export type NetworkStatus = "online" | "degraded" | "offline";
export type AvatarPresetId = "business" | "tech" | "service";

export interface SlideItem {
  id: number;
  title: string;
  subtitle: string;
  bullets: string[];
  accent: string;
}

export interface AvatarPreset {
  id: AvatarPresetId;
  name: string;
  scene: string;
  modelUrl: string;
}

interface AppState {
  companyName: string;
  projectName: string;
  currentStatus: AppStatus;
  networkStatus: NetworkStatus;
  mode: AppMode;
  slides: SlideItem[];
  avatarPresets: AvatarPreset[];
  avatarPresetId: AvatarPresetId;
  slideTotal: number;
  currentSlide: number;
  isPlaying: boolean;
  isMuted: boolean;
  volume: number;
  speechRate: number;
  takeoverActive: boolean;
  lastInteraction: string;
  setStatus: (status: AppStatus) => void;
  setNetworkStatus: (status: NetworkStatus) => void;
  setMode: (mode: AppMode) => void;
  setAvatarPreset: (presetId: AvatarPresetId) => void;
  toggleMode: () => void;
  setSlideTotal: (total: number) => void;
  setCurrentSlide: (slide: number) => void;
  previousSlide: () => void;
  nextSlide: () => void;
  togglePlay: () => void;
  setPlaying: (playing: boolean) => void;
  toggleMute: () => void;
  setVolume: (volume: number) => void;
  setSpeechRate: (rate: number) => void;
  triggerTakeover: () => void;
  releaseTakeover: () => void;
}

const slides: SlideItem[] = [
  {
    id: 1,
    title: "AI数字人售前宣讲",
    subtitle: "统一讲解口径，适配现场拜访和远程演示",
    bullets: ["Live2D数字人引导讲解", "PPT进度与讲稿同步", "触摸屏与键盘双操作"],
    accent: "#00D4AA"
  },
  {
    id: 2,
    title: "知识库增强问答",
    subtitle: "围绕客户问题实时检索、评估置信度并优雅转接",
    bullets: ["产品、价格、竞品、技术问题分类", "RAG知识库检索增强", "低置信度自动转人工"],
    accent: "#38BDF8"
  },
  {
    id: 3,
    title: "协同演示与会后总结",
    subtitle: "销售、专家、AI Agent在同一会话内协同推进",
    bullets: ["宣讲到问答状态切换", "远程专家后台支援", "自动生成会议纪要"],
    accent: "#F59E0B"
  }
];

const avatarPresets: AvatarPreset[] = [
  {
    id: "business",
    name: "商务顾问",
    scene: "金融、B2B销售、标准方案宣讲",
    modelUrl: "/avatar/business/model.json"
  },
  {
    id: "tech",
    name: "科技达人",
    scene: "技术产品、方案架构、展厅演示",
    modelUrl: "/avatar/tech/model.json"
  },
  {
    id: "service",
    name: "服务助手",
    scene: "零售、服务业、前台接待",
    modelUrl: "/avatar/service/model.json"
  }
];

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value));
}

function interaction(label: string) {
  return `${label} · ${new Date().toLocaleTimeString("zh-CN", { hour12: false })}`;
}

export const useAppStore = create<AppState>((set, get) => ({
  companyName: "慧深智能",
  projectName: "智售通",
  currentStatus: "idle",
  networkStatus: navigator.onLine ? "online" : "offline",
  mode: "presentation",
  slides,
  avatarPresets,
  avatarPresetId: "business",
  slideTotal: slides.length,
  currentSlide: 1,
  isPlaying: false,
  isMuted: false,
  volume: 72,
  speechRate: 1,
  takeoverActive: false,
  lastInteraction: "待机",

  setStatus: (status) => set({ currentStatus: status, lastInteraction: interaction("状态更新") }),
  setNetworkStatus: (status) => set({ networkStatus: status, lastInteraction: interaction("网络状态") }),
  setMode: (mode) =>
    set({
      mode,
      currentStatus: mode === "qa" ? "qa" : get().isPlaying ? "presenting" : "idle",
      lastInteraction: interaction(mode === "qa" ? "问答模式" : "宣讲模式")
    }),
  setAvatarPreset: (presetId) =>
    set({
      avatarPresetId: avatarPresets.some((preset) => preset.id === presetId) ? presetId : "business",
      lastInteraction: interaction("数字人形象")
    }),
  toggleMode: () => {
    const nextMode = get().mode === "presentation" ? "qa" : "presentation";
    get().setMode(nextMode);
  },
  setSlideTotal: (total) =>
    set((state) => {
      const slideTotal = clamp(Math.round(total), 1, 999);
      if (state.slideTotal === slideTotal && state.currentSlide <= slideTotal) return state;
      return {
        slideTotal,
        currentSlide: clamp(state.currentSlide, 1, slideTotal),
        lastInteraction: interaction("更新页数")
      };
    }),
  setCurrentSlide: (slide) =>
    set({
      currentSlide: clamp(slide, 1, get().slideTotal),
      lastInteraction: interaction("切换页面")
    }),
  previousSlide: () => {
    const current = get().currentSlide;
    get().setCurrentSlide(current - 1);
  },
  nextSlide: () => {
    const current = get().currentSlide;
    get().setCurrentSlide(current + 1);
  },
  togglePlay: () => {
    const nextPlaying = !get().isPlaying;
    set({
      isPlaying: nextPlaying,
      mode: "presentation",
      currentStatus: nextPlaying ? "presenting" : "idle",
      takeoverActive: false,
      lastInteraction: interaction(nextPlaying ? "开始宣讲" : "暂停宣讲")
    });
  },
  setPlaying: (playing) =>
    set({
      isPlaying: playing,
      mode: "presentation",
      currentStatus: playing ? "presenting" : "idle",
      takeoverActive: false,
      lastInteraction: interaction(playing ? "开始宣讲" : "暂停宣讲")
    }),
  toggleMute: () => set((state) => ({ isMuted: !state.isMuted, lastInteraction: interaction("音量") })),
  setVolume: (volume) =>
    set({
      volume: clamp(volume, 0, 100),
      isMuted: volume <= 0,
      lastInteraction: interaction("音量")
    }),
  setSpeechRate: (rate) =>
    set({
      speechRate: clamp(Number(rate.toFixed(1)), 0.6, 1.6),
      lastInteraction: interaction("语速")
    }),
  triggerTakeover: () =>
    set({
      takeoverActive: true,
      isPlaying: false,
      currentStatus: "takeover",
      lastInteraction: interaction("紧急接管")
    }),
  releaseTakeover: () =>
    set({
      takeoverActive: false,
      currentStatus: get().mode === "qa" ? "qa" : "idle",
      lastInteraction: interaction("解除接管")
    })
}));
