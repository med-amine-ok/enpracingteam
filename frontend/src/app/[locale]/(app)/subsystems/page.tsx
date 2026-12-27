import { Suspense } from "react";
import { SubsystemsExplorer } from "@/features/subsystems/subsystems-explorer";

export default function SubsystemsPage() {
  return (
    <Suspense>
      <SubsystemsExplorer />
    </Suspense>
  );
}
