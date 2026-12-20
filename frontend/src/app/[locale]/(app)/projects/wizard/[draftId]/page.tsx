import { Suspense } from "react";
import { ProjectWizardEditor } from "@/features/projects/project-wizard";

export default function ProjectWizardDraftPage() {
  return (
    <Suspense>
      <ProjectWizardEditor />
    </Suspense>
  );
}
