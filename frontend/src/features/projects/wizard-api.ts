import { api } from "@/lib/api/client";
import { dataOf, ensureOk, send } from "@/lib/api/errors";
import type { components } from "@/lib/api/schema";
import { withSessionRefresh } from "@/lib/api/session";

type Schemas = components["schemas"];

export type WizardBootstrap = Schemas["WizardBootstrapResponse"];
export type WizardTechnicalProgram = Schemas["WizardTechnicalProgram"];
export type WizardTechnicalProjectOption = Schemas["WizardTechnicalProjectOption"];
export type WizardExistingSubsystem = Schemas["WizardExistingSubsystem"];
export type WizardSubsystemLifecycleStepSummary = Schemas["WizardSubsystemLifecycleStepSummary"];
export type WizardDraft = Schemas["WizardDraft"];
export type WizardWorkflowType = Schemas["WorkflowTypeEnum"];
export type WizardDraftStatus = Schemas["WizardDraftStatusEnum"];
export type WizardStepIssue = Schemas["WizardStepIssue"];
export type WizardStepUpdateResponse = Schemas["WizardStepUpdateResponse"];
export type WizardCheckEmailsResponse = Schemas["WizardCheckEmailsResponse"];
export type WizardValidationResponse = Schemas["WizardValidationResponse"];
export type WizardRights = Schemas["WizardRights"];
export type WizardCommitInput = Schemas["WizardCommitInputRequest"];
export type WizardCommitResponse = Schemas["WizardCommitResponse"];

function call<T extends { response: Response }>(request: () => Promise<T>) {
  return send(() => withSessionRefresh(request));
}

export async function fetchWizardBootstrap() {
  return dataOf(await call(() => api.GET("/api/projects/wizard/bootstrap/")));
}

export async function fetchWizardDrafts(status?: string) {
  return dataOf(
    await call(() => api.GET("/api/projects/wizard/drafts/", status ? { params: { query: { status } } } : {})),
  );
}

export async function createWizardDraft(workflowType: WizardWorkflowType, payload: Record<string, unknown> = {}) {
  return dataOf(
    await call(() =>
      api.POST("/api/projects/wizard/drafts/", {
        body: { workflow_type: workflowType, payload },
      }),
    ),
  );
}

export async function fetchWizardDraft(draftId: string) {
  return dataOf(
    await call(() => api.GET("/api/projects/wizard/drafts/{draft_id}/", { params: { path: { draft_id: draftId } } })),
  );
}

export async function discardWizardDraft(draftId: string) {
  ensureOk(
    await call(() =>
      api.DELETE("/api/projects/wizard/drafts/{draft_id}/", { params: { path: { draft_id: draftId } } }),
    ),
  );
}

export async function saveWizardStep(draftId: string, stepKey: string, version: number, data: Record<string, unknown>) {
  return dataOf(
    await call(() =>
      api.PATCH("/api/projects/wizard/drafts/{draft_id}/steps/{step_key}/", {
        params: { path: { draft_id: draftId, step_key: stepKey } },
        body: { version, data },
      }),
    ),
  );
}

export async function checkWizardEmails(draftId: string, emails?: string[]) {
  return dataOf(
    await call(() =>
      api.POST("/api/projects/wizard/drafts/{draft_id}/check-emails/", {
        params: { path: { draft_id: draftId } },
        body: emails ? { emails } : {},
      }),
    ),
  );
}

export async function validateWizardDraft(draftId: string, targetStatus: "active" | "planned" = "active") {
  return dataOf(
    await call(() =>
      api.POST("/api/projects/wizard/drafts/{draft_id}/validate/", {
        params: { path: { draft_id: draftId } },
        body: { target_status: targetStatus },
      }),
    ),
  );
}

export async function commitWizardDraft(
  draftId: string,
  body: WizardCommitInput = { target_status: "active", send_invitation_emails: true },
  idempotencyKey?: string,
) {
  return dataOf(
    await call(() =>
      api.POST("/api/projects/wizard/drafts/{draft_id}/commit/", {
        params: {
          path: { draft_id: draftId },
          header: idempotencyKey ? { "Idempotency-Key": idempotencyKey } : undefined,
        },
        body,
      }),
    ),
  );
}
