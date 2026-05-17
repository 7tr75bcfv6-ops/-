import { TrendingUp } from "lucide-react";
import { useEffect, useState } from "react";

import { apiClient, InsightResponse } from "../services/apiClient";

export function InsightDashboard() {
  const [insight, setInsight] = useState<InsightResponse | null>(null);

  useEffect(() => {
    apiClient.getInsight("demo-customer").then(setInsight).catch(() => undefined);
  }, []);

  return (
    <section className="insight-panel">
      <div className="score-ring">
        <TrendingUp size={32} aria-hidden="true" />
        <strong>{insight?.lead_score ?? "--"}</strong>
        <span>商机评分</span>
      </div>
      <div className="insight-columns">
        <InsightList title="客户痛点" items={insight?.pain_points ?? []} />
        <InsightList title="机会点" items={insight?.opportunities ?? []} />
        <InsightList title="下一步" items={insight?.recommended_actions ?? []} />
      </div>
    </section>
  );
}

function InsightList({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <h3>{title}</h3>
      <ul>
        {(items.length ? items : ["等待会议数据沉淀"]).map((item) => (
          <li key={item}>{item}</li>
        ))}
      </ul>
    </div>
  );
}

