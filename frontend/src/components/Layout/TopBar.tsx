import { Building2, CloudOff, Settings, ShieldCheck, Signal, Wifi } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { type AppStatus, useAppStore } from "../../stores/useAppStore";

const statusText: Record<AppStatus, string> = {
  idle: "待机",
  presenting: "宣讲中",
  qa: "问答中",
  demo: "演示中",
  summary: "总结中",
  takeover: "人工接管"
};

const statusClass: Record<AppStatus, string> = {
  idle: "border-slate-600/70 bg-slate-800/70 text-slate-200",
  presenting: "border-[#00D4AA]/50 bg-[#00D4AA]/15 text-[#7FFFE4]",
  qa: "border-sky-400/50 bg-sky-400/15 text-sky-100",
  demo: "border-amber-400/50 bg-amber-400/15 text-amber-100",
  summary: "border-violet-400/50 bg-violet-400/15 text-violet-100",
  takeover: "border-rose-400/60 bg-rose-500/20 text-rose-100"
};

export function TopBar() {
  const { companyName, currentStatus, networkStatus, projectName, takeoverActive } = useAppStore();
  const [now, setNow] = useState(() => new Date());

  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const timeText = useMemo(
    () =>
      now.toLocaleTimeString("zh-CN", {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: false
      }),
    [now]
  );

  const NetworkIcon = networkStatus === "offline" ? CloudOff : networkStatus === "degraded" ? Signal : Wifi;
  const networkText = networkStatus === "online" ? "在线" : networkStatus === "degraded" ? "弱网" : "离线";

  return (
    <header className="grid h-[60px] grid-cols-[minmax(150px,1fr)_auto_minmax(150px,1fr)] items-center border-b border-white/10 bg-[#10243A]/95 px-4 shadow-[0_1px_0_rgba(255,255,255,0.04)] backdrop-blur md:px-6">
      <div className="flex min-w-0 items-center gap-3">
        <div className="grid h-10 w-10 shrink-0 place-items-center rounded-md bg-[#1E3A5F] ring-1 ring-[#00D4AA]/35">
          <Building2 size={22} className="text-[#00D4AA]" />
        </div>
        <div className="min-w-0">
          <p className="truncate text-[11px] font-medium text-slate-400">{companyName}</p>
          <h1 className="truncate text-lg font-semibold leading-tight text-white">{projectName}</h1>
        </div>
      </div>

      <div
        className={`inline-flex h-10 min-w-[128px] items-center justify-center gap-2 rounded-md border px-4 text-sm font-semibold ${statusClass[currentStatus]}`}
      >
        <span className={`h-2 w-2 rounded-full ${takeoverActive ? "bg-rose-300" : "bg-current"}`} />
        {statusText[currentStatus]}
      </div>

      <div className="flex min-w-0 items-center justify-end gap-2 sm:gap-3">
        <div className="hidden h-9 items-center gap-2 rounded-md border border-white/10 bg-white/[0.04] px-3 text-xs text-slate-300 md:inline-flex">
          <ShieldCheck size={15} className="text-[#00D4AA]" />
          <span>专线</span>
        </div>
        <div className="inline-flex h-9 items-center gap-2 rounded-md border border-white/10 bg-white/[0.04] px-3 text-xs text-slate-300">
          <NetworkIcon size={15} className={networkStatus === "online" ? "text-[#00D4AA]" : "text-amber-300"} />
          <span>{networkText}</span>
        </div>
        <time className="hidden min-w-[76px] text-right text-sm tabular-nums text-slate-200 sm:block">{timeText}</time>
        <button
          aria-label="设置"
          className="grid h-10 w-10 place-items-center rounded-md border border-white/10 bg-white/[0.04] text-slate-200 transition hover:border-[#00D4AA]/50 hover:text-[#00D4AA] active:scale-95"
          title="设置"
          type="button"
        >
          <Settings size={18} />
        </button>
      </div>
    </header>
  );
}
