import { Suspense } from "react";
import { ProjectWizardHub } from "@/features/projects/project-wizard";

export default function ProjectWizardPage() {
  return (
    <Suspense>
      <ProjectWizardHub />
    </Suspense>
  );
}
