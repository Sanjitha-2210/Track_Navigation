import { Card } from "../common/Card";

const WORKFLOW_STEPS = [
  {
    step: 1,
    text: "Loads exact truck height, width, length, GVW, axles & Loaded/Unloaded state.",
  },
  {
    step: 2,
    text: "Generates multiple alternative routes using OSRM (alternatives=true).",
  },
  {
    step: 3,
    text: "Samples evenly spaced checkpoints along each candidate route & estimates arrival hours.",
  },
  {
    step: 4,
    text: "Fetches & caches checkpoint weather forecasts via Open-Meteo (marks failed checks UNAVAILABLE).",
  },
  {
    step: 5,
    text: "Evaluates hard truck restrictions, low clearances, weight limits & known road hazards.",
  },
  {
    step: 6,
    text: "Ranks routes (Restrictions → Safety risk → Distance → ETA) & persists trip history.",
  },
];

export function IntelligentWorkflowCard() {
  return (
    <Card padding="lg" className="space-y-4">
      <h2 className="text-xs font-bold uppercase tracking-wider text-[#101B2D]">
        Intelligent Evaluation Workflow
      </h2>
      <ol className="space-y-3">
        {WORKFLOW_STEPS.map((item) => (
          <li key={item.step} className="flex items-start gap-3">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-[#16A36A]/15 text-xs font-bold text-[#117A4F]">
              {item.step}
            </span>
            <p className="text-xs leading-relaxed text-[#475569]">{item.text}</p>
          </li>
        ))}
      </ol>
    </Card>
  );
}
