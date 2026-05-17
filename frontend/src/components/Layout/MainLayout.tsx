import { useEffect } from "react";

import { useAppStore } from "../../stores/useAppStore";
import { BottomBar } from "./BottomBar";
import { ContentArea } from "./ContentArea";
import { TopBar } from "./TopBar";

export function MainLayout() {
  const { setNetworkStatus } = useAppStore();

  useEffect(() => {
    const handleOnline = () => setNetworkStatus("online");
    const handleOffline = () => setNetworkStatus("offline");
    window.addEventListener("online", handleOnline);
    window.addEventListener("offline", handleOffline);
    return () => {
      window.removeEventListener("online", handleOnline);
      window.removeEventListener("offline", handleOffline);
    };
  }, [setNetworkStatus]);

  return (
    <main className="grid h-screen min-h-[560px] grid-rows-[60px_minmax(0,1fr)_80px] overflow-hidden bg-[#0D1B2A] text-slate-100">
      <TopBar />
      <ContentArea />
      <BottomBar />
    </main>
  );
}
