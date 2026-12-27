// No page title of its own: the tab shows the app's name, so that the scoring is never named to
// someone who may not see it (front guide §2.1).
import { Suspense } from "react";
import { TimeInputsPage } from "@/features/scoring/time-inputs";

export default function ScoringTimeInputsRoute() {
  return (
    <Suspense>
      <TimeInputsPage />
    </Suspense>
  );
}
