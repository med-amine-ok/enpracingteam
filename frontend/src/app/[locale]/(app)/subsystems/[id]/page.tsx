import { Suspense } from "react";
import { SubsystemDetailView } from "@/features/subsystems/subsystem-detail";

export default function SubsystemDetailPage() {
  return (
    <Suspense>
      <SubsystemDetailView />
    </Suspense>
  );
}
