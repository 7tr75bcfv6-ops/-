import { ChevronLeft, ChevronRight, Presentation } from "lucide-react";
import { useEffect, useState } from "react";

import { apiClient, PresentationState } from "../services/apiClient";

export function PPTViewer() {
  const [state, setState] = useState<PresentationState | null>(null);
  const [page, setPage] = useState(1);

  useEffect(() => {
    apiClient.defaultPresentation().then(setState).catch(() => undefined);
  }, []);

  const changePage = async (nextPage: number) => {
    const safePage = Math.max(1, Math.min(3, nextPage));
    setPage(safePage);
    const nextState = await apiClient.setPresentationPage(state?.deck_id ?? "demo-deck", safePage);
    setState(nextState);
  };

  return (
    <section className="ppt-panel">
      <div className="ppt-canvas">
        <Presentation size={42} aria-hidden="true" />
        <p>Page {page}</p>
        <h2>{state?.title ?? "智售通 AI数字人售前终端"}</h2>
      </div>
      <div className="script-panel">
        <p>{state?.script ?? "正在载入宣讲脚本..."}</p>
      </div>
      <div className="control-row">
        <button type="button" onClick={() => changePage(page - 1)} aria-label="上一页">
          <ChevronLeft size={22} />
        </button>
        <span>{page} / 3</span>
        <button type="button" onClick={() => changePage(page + 1)} aria-label="下一页">
          <ChevronRight size={22} />
        </button>
      </div>
    </section>
  );
}

