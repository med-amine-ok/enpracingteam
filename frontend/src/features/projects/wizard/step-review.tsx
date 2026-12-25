"use client";

import { AlertTriangle, CheckCircle2, RefreshCw, Rocket } from "lucide-react";
import { useTranslations } from "next-intl";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { ApiError } from "@/lib/api/errors";
import { errorText } from "@/lib/error-text";
import type { WizardValidationResponse } from "../wizard-api";
import { WizardReviewTree } from "./wizard-review-tree";
import { asWizardStepKey } from "./wizard-state";
import type { WizardPreviewTree, WizardStepKey } from "./wizard-types";

type StepReviewProps = {
  validation: WizardValidationResponse | null;
  validating: boolean;
  targetStatus: "active" | "planned";
  /** False for someone who cannot name the project manager, which an active project needs. */
  canLaunch: boolean;
  sendInvites: boolean;
  committing: boolean;
  commitError: unknown;
  onValidate: () => void;
  onChangeTargetStatus: (next: "active" | "planned") => void;
  onChangeSendInvites: (next: boolean) => void;
  onCommit: () => void;
  onJumpToStep: (stepKey: WizardStepKey) => void;
};

export function StepReview({
  validation,
  validating,
  targetStatus,
  canLaunch,
  sendInvites,
  committing,
  commitError,
  onValidate,
  onChangeTargetStatus,
  onChangeSendInvites,
  onCommit,
  onJumpToStep,
}: StepReviewProps) {
  const tWork = useTranslations("Work");
  const tW = useTranslations("Projects.wizard");
  const tErrors = useTranslations("Errors");

  const previewTree =
    validation &&
    validation.preview_tree &&
    typeof validation.preview_tree === "object" &&
    "project" in validation.preview_tree
      ? (validation.preview_tree as unknown as WizardPreviewTree)
      : null;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted">{tW("reviewIntro")}</p>
        <Button type="button" variant="secondary" size="sm" loading={validating} onClick={onValidate}>
          <RefreshCw className="size-3.5" aria-hidden="true" />
          {tW("validateDraft")}
        </Button>
      </div>

      {validation ? (
        <div className="space-y-4">
          {validation.is_valid ? (
            <Alert tone="success">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="size-4" aria-hidden="true" />
                <span>{tW("validationPassed")}</span>
              </div>
            </Alert>
          ) : (
            <Alert tone="error">
              <div className="space-y-2">
                <p className="font-semibold">{tW("validationFailed")}</p>
                <ul className="space-y-1.5 text-xs">
                  {validation.errors.map((e, i) => {
                    const normalizedStep = asWizardStepKey(e.step_key);
                    return (
                      <li key={i} className="flex flex-wrap items-center justify-between gap-2">
                        <span>
                          <strong>{tW(`steps.${normalizedStep}`)}:</strong> {e.message}
                        </span>
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          onClick={() => onJumpToStep(normalizedStep)}
                        >
                          {tW("goFixStep")}
                        </Button>
                      </li>
                    );
                  })}
                </ul>
              </div>
            </Alert>
          )}

          {validation.warnings.length > 0 ? (
            <Alert tone="info">
              <div className="space-y-1">
                <p className="flex items-center gap-1 font-semibold">
                  <AlertTriangle className="size-4" aria-hidden="true" />
                  {tW("warningsTitle")}
                </p>
                <ul className="list-disc ps-5 text-xs">
                  {validation.warnings.map((w, i) => (
                    <li key={i}>{w.message}</li>
                  ))}
                </ul>
              </div>
            </Alert>
          ) : null}

          {previewTree ? <WizardReviewTree tree={previewTree} /> : null}
        </div>
      ) : null}

      <div className="grid gap-3 border-t border-line pt-4 sm:grid-cols-2">
        <SelectField
          label={tW("targetStatus")}
          value={targetStatus}
          onChange={(e) => onChangeTargetStatus(e.target.value as "active" | "planned")}
        >
          {canLaunch ? <option value="active">{tWork("projectStatus.active")}</option> : null}
          <option value="planned">{tWork("projectStatus.planned")}</option>
        </SelectField>
        <label className="flex items-center gap-2 self-end pb-2 text-sm text-ink">
          <input type="checkbox" checked={sendInvites} onChange={(e) => onChangeSendInvites(e.target.checked)} />
          <span>{tW("sendInvites")}</span>
        </label>
      </div>

      {commitError && !(commitError instanceof ApiError && commitError.status === 400) ? (
        <Alert tone="error">{errorText(commitError, tErrors)}</Alert>
      ) : null}

      <Button type="button" loading={committing} onClick={onCommit}>
        <Rocket className="size-4" aria-hidden="true" />
        {targetStatus === "active" ? tW("commitAction") : tW("commitPlannedAction")}
      </Button>
    </div>
  );
}
